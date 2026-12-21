#!/usr/bin/env python3
"""NEXUS QA 真实接口自检：健康、登录、场景/用户/环境、运行证据、缺陷、版本对比。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.config import settings  # noqa: E402

BASE = os.environ.get("QA_APP_URL", f"http://{settings.qa_host}:{settings.qa_port}")


def main() -> int:
    checks: list[dict[str, object]] = []
    failures: list[str] = []

    def check(name: str, ok: bool, detail: object = None) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)

    client = httpx.Client(base_url=BASE, timeout=30.0)
    health = client.get("/api/v1/health")
    health_data = health.json() if health.status_code == 200 else {}
    check("health ok", health.status_code == 200 and health_data.get("database") == "ok", health_data)

    login = client.post(
        "/api/v1/auth/login",
        json={"email": settings.qa_admin_email, "password": settings.qa_admin_password},
    )
    check("qa admin login", login.status_code == 200, login.status_code)

    scenarios = client.get("/api/v1/scenarios").json()
    check("60 golden scenarios", len(scenarios) == 60, len(scenarios))
    categories = sorted({s["category"] for s in scenarios})
    check("8 scenario categories", len(categories) == 8, categories)

    users = client.get("/api/v1/simulated-users").json()
    check("6 simulated user roles", len(users) >= 6, len(users))

    envs = client.get("/api/v1/environments").json()
    check("environment configured", bool(envs), len(envs))
    env_test = client.post(f"/api/v1/environments/{envs[0]['id']}/test").json()
    check(
        "nexus environment reachable + observability",
        bool(env_test.get("ok")) and bool(env_test.get("observability_available")),
        env_test,
    )

    runs = client.get("/api/v1/runs?limit=100").json()
    completed = [r for r in runs if r["status"] == "completed"]
    check("completed run exists", bool(completed), len(completed))
    if completed:
        latest = client.get(f"/api/v1/runs/{completed[0]['id']}").json()
        check("run has cases", len(latest.get("cases") or []) > 0, len(latest.get("cases") or []))
        case_id = None
        for case in latest.get("cases") or []:
            if case["status"] in {"PASS", "FAIL", "BLOCKED", "SKIPPED", "ERROR"}:
                case_id = case["id"]
                break
        check("case final status vocabulary", case_id is not None, case_id)
        if case_id:
            detail = client.get(f"/api/v1/case-runs/{case_id}").json()
            artifacts = detail.get("artifacts") or []
            check("case evidence artifacts", len(artifacts) > 0, len(artifacts))
            if artifacts:
                evidence = client.get(artifacts[0]["url"])
                check("evidence downloadable", evidence.status_code == 200, evidence.status_code)
            check("case evaluations recorded", len(detail.get("evaluations") or []) > 0, len(detail.get("evaluations") or []))
    defects = client.get("/api/v1/defects").json()
    check("defect center reachable", isinstance(defects, list), len(defects))
    if len(runs) >= 2:
        cmp = client.get(f"/api/v1/quality/compare?run_a={runs[-1]['id']}&run_b={runs[0]['id']}")
        check("quality compare available", cmp.status_code == 200, cmp.status_code)
    client.close()
    summary = {
        "base": BASE,
        "passed": sum(1 for c in checks if c["ok"]),
        "failed": len(failures),
        "checks": checks,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
