#!/usr/bin/env python3
"""导出指定 Run 的测试结果摘要 JSON/Markdown（用于交付报告与归档）。"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.config import settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    base = f"http://{settings.qa_host}:{settings.qa_port}"
    client = httpx.Client(base_url=base, timeout=60.0)
    res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.qa_admin_email, "password": settings.qa_admin_password},
    )
    res.raise_for_status()
    run = client.get(f"/api/v1/runs/{args.run}").json()
    cases = run.get("cases") or []
    status_counts = Counter(c["status"] for c in cases)
    category_stats: dict[str, Counter] = {}
    for c in cases:
        category_stats.setdefault(c["category"], Counter())[c["status"]] += 1
    failures = []
    for c in cases:
        if c["status"] in {"FAIL", "BLOCKED", "ERROR"}:
            detail = client.get(f"/api/v1/case-runs/{c['id']}").json()
            failures.append(
                {
                    "scenario_code": c["scenario_code"],
                    "scenario_title": c["scenario_title"],
                    "category": c["category"],
                    "status": c["status"],
                    "failure_category": c.get("failure_category"),
                    "failure_message": c.get("failure_message"),
                    "trace_id": c.get("trace_id"),
                    "request_id": c.get("request_id"),
                    "conversation_id": c.get("conversation_id"),
                    "case_run_id": c["id"],
                    "evaluations": [
                        {
                            "name": e["name"],
                            "status": e["status"],
                            "message": e.get("message"),
                            "expected": e.get("expected"),
                            "actual": e.get("actual"),
                        }
                        for e in detail.get("evaluations", [])
                        if e["status"] != "PASS"
                    ],
                    "defect": detail.get("defect"),
                    "artifacts": [
                        {"kind": a["kind"], "name": a["name"], "size_bytes": a["size_bytes"]}
                        for a in detail.get("artifacts", [])
                    ],
                }
            )
    summary = {
        "run": {k: run.get(k) for k in (
            "id", "name", "status", "mode", "target_base_url", "target_sha", "started_at",
            "finished_at", "total_cases", "passed_cases", "failed_cases", "blocked_cases",
            "skipped_cases", "error_cases", "total_tokens", "total_duration_ms",
        )},
        "status_counts": dict(status_counts),
        "category_stats": {k: dict(v) for k, v in sorted(category_stats.items())},
        "failures": failures,
        "defects": run.get("defects") or [],
    }
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
