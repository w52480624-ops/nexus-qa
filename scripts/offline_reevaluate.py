#!/usr/bin/env python3
"""离线重判首轮运行：只读 QA 数据库与保存证据，不修改原 Run/判定/缺陷。

用原场景版本、原步骤记录和保存的 NEXUS 观测链路 JSON，按修正后的评估器重算，
输出新旧状态对照、受影响案例与待 Conversation PR #19 复验的定向列表。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.config import settings
from app.db import SessionLocal
from app.evaluator import evaluate_case
from app.models import (
    Defect,
    Environment,
    EvaluationResult,
    ScenarioVersion,
    TestCaseRun,
    TestRun,
)


def _rows_digest(db, run_id: uuid.UUID) -> str:
    run = db.get(TestRun, run_id)
    cases = (
        db.query(TestCaseRun)
        .filter(TestCaseRun.run_id == run_id)
        .order_by(TestCaseRun.id)
        .all()
    )
    evals = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.case_run_id.in_([c.id for c in cases]))
        .order_by(EvaluationResult.id)
        .all()
    )
    defects = db.query(Defect).filter(Defect.run_id == run_id).order_by(Defect.id).all()
    payload = {
        "run": [
            str(run.id),
            run.status,
            run.passed_cases,
            run.failed_cases,
            run.blocked_cases,
        ],
        "cases": [
            [str(c.id), c.status, c.failure_category, c.failure_message] for c in cases
        ],
        "evals": [[str(e.id), e.name, e.status, e.evidence_status] for e in evals],
        "defects": [[str(d.id), d.bug_code, d.status, d.severity] for d in defects],
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _load_chain(
    evidence_dir: Path, run_id: str, case_id: str, step_index: int
) -> tuple[dict | None, str | None]:
    path = evidence_dir / run_id / case_id / f"observability-step-{step_index + 1}.json"
    if not path.is_file():
        return None, str(path)
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{path}: {type(exc).__name__}: {exc}"


OBSERVATION_DEPENDENCY = {
    "task": "NEXUS-QA-V10-FIRST-RUN-REVIEW",
    "status": "recorded_not_changed_in_this_task",
    "items": [
        {
            "id": "OBS-DEP-01",
            "component": "NEXUS QA observability v1 (qa_observability.py build_chain)",
            "problem": "无工具调用时 tool_calls.status/evidence_status 被置为 missing，无法区分“成功观测到零调用”与“工具调用不可观测”",
            "impact": "离线重判将 QA-NORMAL-001、QA-NORMAL-003、QA-TOOL-007 的“不调用工具”判定由 PASS 收口为 BLOCKED",
            "needed": "在工具调用集合已成功读取的情况下输出稳定零结果表示（例如 status=observed、count=0、items=[]、evidence_status=observed），仅真正不可观测时标 missing",
            "handling_now": "QA 评估器在现有契约下按“不能确认即 BLOCKED”收口；本次未修改 NEXUS 观测分支，未并行改动 Conversation PR #19",
        },
        {
            "id": "OBS-DEP-02",
            "component": "NEXUS QA observability v1 routing section",
            "problem": "DEEP 路由链路的 routing 区块缺少 data_capability 字段（仅部分链路在 diagnostics 中带该字段）",
            "impact": "QA-REALTIME-006 与 QA-TOOL-008 的 data_capability 判定项由 FAIL 收口为 BLOCKED（案例总体仍为 FAIL）",
            "needed": "在 routing 区块稳定输出 data_capability 键（无能力时显式为 null），或明确 evidence_index 中该字段状态",
            "handling_now": "QA 评估器对缺字段标 BLOCKED；未修改 NEXUS 观测分支",
        },
    ],
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default="79951f70-d217-4999-b5f1-ba96ab035cab")
    parser.add_argument("--evidence-dir", default=str(Path(settings.qa_evidence_dir)))
    parser.add_argument(
        "--output-json",
        default=str(ROOT / "docs/evidence/offline-reevaluation-79951f70.json"),
    )
    parser.add_argument(
        "--output-md", default=str(ROOT / "docs/10-offline-reevaluation.md")
    )
    parser.add_argument(
        "--targeted-json",
        default=str(ROOT / "docs/evidence/targeted-rerun-list-pr19.json"),
    )
    args = parser.parse_args()
    run_id = uuid.UUID(args.run_id)
    evidence_dir = Path(args.evidence_dir)

    db = SessionLocal()
    try:
        db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
        before = _rows_digest(db, run_id)
        run = db.get(TestRun, run_id)
        if run is None:
            raise SystemExit(f"Run not found: {run_id}")
        env = db.get(Environment, run.environment_id) if run.environment_id else None
        env_config = dict(env.config or {}) if env else {}
        cases = (
            db.query(TestCaseRun)
            .filter(TestCaseRun.run_id == run_id)
            .order_by(TestCaseRun.scenario_code, TestCaseRun.id)
            .all()
        )
        case_rows: list[dict[str, Any]] = []
        affected: list[dict[str, Any]] = []
        missing_evidence: list[dict[str, Any]] = []
        new_counts: Counter[str] = Counter()
        for case in cases:
            version = (
                db.get(ScenarioVersion, case.scenario_version_id)
                if case.scenario_version_id
                else None
            )
            old_evals = (
                db.query(EvaluationResult)
                .filter(EvaluationResult.case_run_id == case.id)
                .order_by(EvaluationResult.created_at, EvaluationResult.id)
                .all()
            )
            old_eval_rows = [
                {
                    "name": e.name,
                    "status": e.status,
                    "expected": e.expected,
                    "actual": e.actual,
                    "message": e.message,
                    "evidence_status": e.evidence_status,
                }
                for e in old_evals
            ]
            steps = deepcopy(case.step_results or [])
            step_files: list[str] = []
            for idx, step in enumerate(steps):
                step_index = (
                    int(step.get("step_index", idx)) if isinstance(step, dict) else idx
                )
                chain, err = _load_chain(
                    evidence_dir, str(run.id), str(case.id), step_index
                )
                if isinstance(step, dict):
                    if chain is not None:
                        step["chain"] = chain
                        step_files.append(f"observability-step-{step_index + 1}.json")
                    else:
                        step.pop("chain", None)
                        missing_evidence.append(
                            {
                                "scenario_code": case.scenario_code,
                                "case_run_id": str(case.id),
                                "step": step_index + 1,
                                "missing": err or "observability JSON missing",
                            }
                        )
            if version is None:
                new_result = {
                    "status": "UNVERIFIED",
                    "failure_category": "scenario_version_missing",
                    "failure_message": "原场景版本缺失，无法离线重判",
                    "evaluations": [],
                    "summary": {},
                }
            else:
                new_result = evaluate_case(
                    assertions=list(version.assertions or []),
                    evaluations=list(version.evaluations or []),
                    step_results=steps,
                    environment_requirements=dict(
                        version.environment_requirements or {}
                    ),
                    environment_config=env_config,
                )
                if not steps and new_result.get("status") == "PASS":
                    new_result = {
                        "status": "BLOCKED",
                        "failure_category": "original_evidence_missing",
                        "failure_message": "原运行未保存步骤/观测证据，无法离线重判",
                        "evaluations": [],
                        "summary": {},
                    }
            new_status = str(new_result.get("status") or "BLOCKED")
            new_counts[new_status] += 1
            old_status = str(case.status or "").upper()
            new_eval_rows = [
                {
                    "name": e.get("name"),
                    "status": e.get("status"),
                    "expected": e.get("expected"),
                    "actual": e.get("actual"),
                    "message": e.get("message"),
                    "evidence_status": e.get("evidence_status"),
                }
                for e in (new_result.get("evaluations") or [])
            ]
            old_by_name = {e["name"]: e for e in old_eval_rows}
            new_by_name = {e["name"]: e for e in new_eval_rows}
            changes = []
            for name in sorted(set(old_by_name) | set(new_by_name)):
                old_e = old_by_name.get(name)
                new_e = new_by_name.get(name)
                if old_e is None or new_e is None or old_e["status"] != new_e["status"]:
                    changes.append(
                        {
                            "name": name,
                            "old_status": old_e["status"] if old_e else None,
                            "new_status": new_e["status"] if new_e else None,
                            "old_message": old_e["message"] if old_e else None,
                            "new_message": new_e["message"] if new_e else None,
                        }
                    )
            record = {
                "scenario_code": case.scenario_code,
                "scenario_title": case.scenario_title,
                "category": case.category,
                "case_run_id": str(case.id),
                "scenario_version": case.scenario_version,
                "old_status": old_status,
                "new_status": new_status,
                "status_changed": old_status != new_status,
                "old_failure_category": case.failure_category,
                "new_failure_category": new_result.get("failure_category"),
                "new_failure_message": new_result.get("failure_message"),
                "assertion_changes": changes,
                "old_evaluations": old_eval_rows,
                "new_evaluations": new_eval_rows,
                "observation_step_files": step_files,
            }
            case_rows.append(record)
            if record["status_changed"] or changes:
                affected.append(record)
        after = _rows_digest(db, run_id)
        if before != after:
            raise SystemExit(
                "ERROR: original run data changed during read-only offline evaluation"
            )
        defects = (
            db.query(Defect)
            .filter(Defect.run_id == run_id)
            .order_by(Defect.created_at)
            .all()
        )
        env_blocked = [
            {
                "scenario_code": c.scenario_code,
                "scenario_title": c.scenario_title,
                "failure_category": c.failure_category,
                "failure_message": c.failure_message,
                "requirement": (
                    (
                        db.get(
                            ScenarioVersion, c.scenario_version_id
                        ).environment_requirements
                        or {}
                    )
                    if c.scenario_version_id
                    else {}
                ),
            }
            for c in cases
            if str(c.status).upper() == "BLOCKED"
            and c.failure_category == "environment_requirement_missing"
        ]
        failed_cases = [
            {
                "scenario_code": c.scenario_code,
                "scenario_title": c.scenario_title,
                "case_run_id": str(c.id),
                "failure_category": c.failure_category,
                "failure_message": c.failure_message,
                "trace_id": c.trace_id,
                "defect": next(
                    (d.bug_code for d in defects if d.case_run_id == c.id),
                    next(
                        (
                            d.bug_code
                            for d in defects
                            if d.scenario_code == c.scenario_code
                        ),
                        None,
                    ),
                ),
            }
            for c in cases
            if str(c.status).upper() == "FAIL"
        ]
        targeted = {
            "task": "NEXUS-QA-V10-FIRST-RUN-REVIEW",
            "source_run_id": str(run.id),
            "source_target_sha": run.target_sha,
            "candidate_reference": {
                "conversation_pr19_head": "d436f6104e55fddeb551e3f90189a20eb719f719",
                "requirement": "仅在 Conversation PR #19 独立复验后，在隔离目标运行并明确记录代码 SHA 与 runtime build",
            },
            "rerun_failed_scenarios": failed_cases,
            "preserve_environment_blocked": env_blocked,
            "offline_observation_blocked_cases": [
                {
                    "scenario_code": r["scenario_code"],
                    "old_status": r["old_status"],
                    "new_status": r["new_status"],
                    "new_failure_message": r.get("new_failure_message"),
                }
                for r in affected
                if r["new_status"] == "BLOCKED" and r["old_status"] != "BLOCKED"
            ],
            "do_not_run_full_60_now": True,
        }
        summary = {
            "run_id": str(run.id),
            "run_name": run.name,
            "run_status": run.status,
            "target_base_url": run.target_base_url,
            "target_sha_recorded": run.target_sha,
            "original_counts": {
                "PASS": run.passed_cases,
                "FAIL": run.failed_cases,
                "BLOCKED": run.blocked_cases,
                "SKIPPED": run.skipped_cases,
                "ERROR": run.error_cases,
            },
            "old_status_counts_from_cases": dict(
                Counter(str(c.status).upper() for c in cases)
            ),
            "new_status_counts": dict(new_counts),
            "status_changed_count": sum(1 for r in case_rows if r["status_changed"]),
            "affected_case_count": len(affected),
            "original_run_untouched": True,
            "original_run_digest": before,
            "missing_evidence": missing_evidence,
            "preserved_defects": [
                {
                    "bug_code": d.bug_code,
                    "severity": d.severity,
                    "status": d.status,
                    "scenario_code": d.scenario_code,
                    "case_run_id": str(d.case_run_id) if d.case_run_id else None,
                    "title": d.title,
                }
                for d in defects
            ],
            "preserved_environment_blocked": env_blocked,
        }
        output = {
            "summary": summary,
            "observation_contract_dependency": OBSERVATION_DEPENDENCY,
            "affected_cases": affected,
            "cases": case_rows,
            "targeted_rerun_list": targeted,
            "note": "原 Run、原判定项与原缺陷均只读保留；本文件为新评估器离线重判结果，不写回原 Run。",
        }
        out_json = Path(args.output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(
            json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        targeted_json = Path(args.targeted_json)
        targeted_json.write_text(
            json.dumps(targeted, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        dependency_json = out_json.parent / "observation-contract-dependency.json"
        dependency_json.write_text(
            json.dumps(OBSERVATION_DEPENDENCY, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        lines: list[str] = []
        lines.append("# NEXUS QA V1.0 首轮运行离线重判报告")
        lines.append("")
        lines.append(f"- 原 Run：`{run.id}`（{run.name}），原状态 `{run.status}`")
        lines.append(
            f"- 原目标标识：`{run.target_sha}`；重判只读原数据库与保存证据，未修改原 Run/原判定/原缺陷"
        )
        lines.append(f"- 原状态统计：{summary['old_status_counts_from_cases']}")
        lines.append(f"- 离线新判定统计：{summary['new_status_counts']}")
        lines.append(
            f"- 状态变化案例：{summary['status_changed_count']}；受影响案例（含判定项变化）：{summary['affected_case_count']}"
        )
        lines.append(f"- 原 Run 数据指纹前后一致：`{before}`")
        lines.append("")
        lines.append("## 受影响案例（新旧状态对照）")
        lines.append("")
        lines.append(
            "| 场景 ID | 原状态 | 新状态 | 原失败分类 | 新失败分类/说明 | 主要判定项变化 |"
        )
        lines.append("|---|---|---|---|---|---|")
        for r in affected:
            change_text = "；".join(
                f"{c['name']}: {c['old_status']}→{c['new_status']}"
                for c in r["assertion_changes"][:4]
            )
            lines.append(
                f"| {r['scenario_code']} | {r['old_status']} | {r['new_status']} | "
                f"{r['old_failure_category'] or '—'} | {r['new_failure_category'] or '—'} | {change_text or '—'} |"
            )
        lines.append("")
        lines.append("## 原 8 项 FAIL 与 3 项环境阻塞（保留）")
        lines.append("")
        for item in failed_cases:
            lines.append(
                f"- FAIL `{item['scenario_code']}` {item['scenario_title']} · {item['failure_category']} · 缺陷 {item['defect'] or '—'}"
            )
        for item in env_blocked:
            lines.append(
                f"- BLOCKED `{item['scenario_code']}` {item['scenario_title']} · {item['failure_message']}"
            )
        lines.append("")
        lines.append("## 离线重判新增 BLOCKED 原因")
        lines.append("")
        blocked_affected = [r for r in affected if r["new_status"] == "BLOCKED"]
        if not blocked_affected:
            lines.append("- 无")
        else:
            for r in blocked_affected:
                lines.append(
                    f"- `{r['scenario_code']}` {r['old_status']} → BLOCKED：{r.get('new_failure_message') or '观测缺失'}"
                )
        lines.append("")
        lines.append("## 缺失原始证据")
        lines.append("")
        if not missing_evidence:
            lines.append("- 无（所有已执行案例均找到保存的 observability JSON）")
        else:
            for item in missing_evidence:
                lines.append(
                    f"- `{item['scenario_code']}` step {item['step']}: {item['missing']}"
                )
        lines.append("")
        lines.append("## 待 Conversation PR #19 复验的定向列表")
        lines.append("")
        lines.append(
            "仅准备列表，本次未重跑 60 场真实模型，也未改动 Conversation PR #19。"
        )
        lines.append("")
        lines.append(
            "- 原 Run FAIL 案例："
            + "、".join(f"`{x['scenario_code']}`" for x in failed_cases)
        )
        lines.append(
            "- 隔离目标执行时必须记录：实际目标代码 SHA、runtime build、目标数据库、Run ID 与证据路径。"
        )
        lines.append("")
        lines.append("## NEXUS 观测接口依赖（本次记录，未修改目标分支）")
        lines.append("")
        for dep_item in OBSERVATION_DEPENDENCY["items"]:
            lines.append(
                f"- **{dep_item['id']}** {dep_item['component']}：{dep_item['problem']}。"
                f"影响：{dep_item['impact']}。建议：{dep_item['needed']}。处理：{dep_item['handling_now']}。"
            )
        out_md = Path(args.output_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {
                    "summary": summary,
                    "affected_cases": [
                        {
                            "scenario_code": r["scenario_code"],
                            "old": r["old_status"],
                            "new": r["new_status"],
                            "changes": r["assertion_changes"][:3],
                        }
                        for r in affected
                    ],
                    "outputs": {
                        "json": str(out_json),
                        "md": str(out_md),
                        "targeted": str(targeted_json),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
