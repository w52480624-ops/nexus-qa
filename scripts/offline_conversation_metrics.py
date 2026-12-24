#!/usr/bin/env python3
"""只读离线重算 Conversation 专项：从已保存观测证据重算判定与 12 项专项指标。

不修改原 TestRun / TestCaseRun / EvaluationResult / Defect。
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.config import settings  # noqa: E402
from app.conversation_metrics import (  # noqa: E402
    _compute_metrics,
    _empty_metrics,
    _status_counts,
    latest_conversation_run,
)
from app.db import SessionLocal  # noqa: E402
from app.evaluator import EVALUATOR_VERSION, evaluate_case  # noqa: E402
from app.models import (  # noqa: E402
    Environment,
    ScenarioVersion,
    TestCaseRun,
    TestRun,
)


def _load_chain(evidence_dir: Path, run_id: str, case_id: str, step_index: int) -> dict | None:
    path = evidence_dir / run_id / case_id / f"observability-step-{step_index + 1}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="")
    parser.add_argument("--evidence-dir", default=str(Path(settings.qa_evidence_dir)))
    parser.add_argument("--output-json", default="")
    parser.add_argument("--output-md", default="")
    args = parser.parse_args()

    evidence_dir = Path(args.evidence_dir)
    db = SessionLocal()
    try:
        db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
        run = db.get(TestRun, uuid.UUID(args.run_id)) if args.run_id else latest_conversation_run(db)
        if run is None:
            print("未找到 Conversation 专项运行记录")
            return 1
        env = db.get(Environment, run.environment_id) if run.environment_id else None
        env_config = dict(env.config or {}) if env else {}
        cases = list(
            (
                db.execute(
                    text(
                        "select id from test_case_runs where run_id=:run_id "
                        "and scenario_code like 'CONV-%' order by scenario_code, created_at"
                    ),
                    {"run_id": run.id},
                )
            )
            .scalars()
            .all()
        )
        contexts: list[dict[str, Any]] = []
        case_rows: list[dict[str, Any]] = []
        missing_evidence: list[dict[str, Any]] = []
        for case_id in cases:
            case = db.get(TestCaseRun, case_id)
            if case is None:
                continue
            version = (
                db.get(ScenarioVersion, case.scenario_version_id)
                if case.scenario_version_id
                else None
            )
            chains: dict[int, dict[str, Any]] = {}
            steps = deepcopy(list(case.step_results or []))
            for idx, _step in enumerate(steps):
                chain = _load_chain(evidence_dir, str(run.id), str(case.id), idx)
                if chain is not None:
                    chains[idx] = chain
                    steps[idx]["chain"] = chain
                else:
                    missing_evidence.append(
                        {
                            "scenario_code": case.scenario_code,
                            "case_run_id": str(case.id),
                            "step": idx + 1,
                        }
                    )
            if version is not None:
                new_result = evaluate_case(
                    assertions=list(version.assertions or []),
                    evaluations=list(version.evaluations or []),
                    step_results=steps,
                    environment_requirements=dict(version.environment_requirements or {}),
                    environment_config=env_config,
                )
            else:
                new_result = {
                    "status": "BLOCKED",
                    "failure_category": "scenario_version_missing",
                    "failure_message": "场景版本缺失",
                    "evaluations": [],
                    "summary": {},
                }
            new_status = str(new_result.get("status") or "BLOCKED").upper()
            old_evals = list(
                (
                    db.execute(
                        text(
                            "select name,status,message from evaluation_results "
                            "where case_run_id=:case_id order by created_at,id"
                        ),
                        {"case_id": case.id},
                    )
                ).all()
            )
            contexts.append(
                {
                    "case": case,
                    "case_id": str(case.id),
                    "scenario_code": case.scenario_code,
                    "scenario_title": case.scenario_title,
                    "category": case.category,
                    "status": new_status,
                    "execution_mode": case.execution_mode,
                    "steps_meta": list((version.steps if version else None) or []),
                    "initial_context": dict((version.initial_context if version else None) or {}),
                    "step_results": steps,
                    "actual_summary": dict(case.actual_summary or {}),
                    "chains": chains,
                }
            )
            case_rows.append(
                {
                    "scenario_code": case.scenario_code,
                    "scenario_title": case.scenario_title,
                    "case_run_id": str(case.id),
                    "old_status": str(case.status or "").upper(),
                    "recomputed_status": new_status,
                    "status_changed": str(case.status or "").upper() != new_status,
                    "old_failure_category": case.failure_category,
                    "recomputed_failure_category": new_result.get("failure_category"),
                    "recomputed_failure_message": new_result.get("failure_message"),
                    "old_evaluation_count": len(old_evals),
                    "recomputed_evaluations": new_result.get("evaluations") or [],
                    "observation_steps": sorted(chains),
                }
            )
        metrics = _compute_metrics(contexts) if contexts else _empty_metrics()
        status_counts = _status_counts(contexts)
        report = {
            "generated_at": datetime.now(UTC).isoformat(),
            "offline_recompute": True,
            "evaluator_version": EVALUATOR_VERSION,
            "source_run": {
                "id": str(run.id),
                "name": run.name,
                "status": run.status,
                "target_base_url": run.target_base_url,
                "target_sha": run.target_sha,
                "original_counts": {
                    "total": run.total_cases,
                    "passed": run.passed_cases,
                    "failed": run.failed_cases,
                    "blocked": run.blocked_cases,
                    "skipped": run.skipped_cases,
                    "error": run.error_cases,
                },
            },
            "evidence_dir": str(evidence_dir),
            "missing_evidence": missing_evidence,
            "recomputed_coverage": {
                "conversation_cases": len(contexts),
                "status_counts": status_counts,
                "pass_rate": round(
                    status_counts.get("PASS", 0) / len(contexts) * 100, 2
                )
                if contexts
                else None,
                "policy": "BLOCKED / ERROR / SKIPPED 均不计入通过",
            },
            "metrics": metrics,
            "cases": case_rows,
        }
        output = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output_json:
            Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output_json).write_text(output + "\n", encoding="utf-8")
        else:
            print(output)
        if args.output_md:
            lines = [
                "# Conversation 专项离线重算报告",
                "",
                f"- 运行 ID：`{run.id}`",
                f"- 离线重算时间：{report['generated_at']}",
                f"- 评估器版本：`{EVALUATOR_VERSION}`",
                f"- 重算状态：{status_counts}",
                "",
                "| 指标 | 分子 | 分母 | 比率 | 规则 |",
                "|---|---:|---:|---:|---|",
            ]
            for metric in metrics:
                rate = f"{metric['rate']}%" if metric["rate"] is not None else "N/A"
                lines.append(
                    f"| {metric['name']} | {metric['numerator']} | {metric['denominator']} | "
                    f"{rate} | {metric['rule']} |"
                )
            Path(args.output_md).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(
            f"Offline recompute run={run.id} cases={len(contexts)} "
            f"status={status_counts} evaluator={EVALUATOR_VERSION}"
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
