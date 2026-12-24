#!/usr/bin/env python3
"""生成 Conversation 专项全量 100 项报告与只读离线重算。"""

from __future__ import annotations

import json
import sys
import uuid
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.config import settings  # noqa: E402
from app.conversation_metrics import (  # noqa: E402
    _compute_metrics,
    _compute_recovery_metrics,
    _empty_metrics,
    _empty_recovery_metrics,
    _status_counts,
    build_full_conversation_report,
)
from app.conversation_efficiency import compute_efficiency_metrics  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.evaluator import EVALUATOR_VERSION, evaluate_case  # noqa: E402
from app.models import Environment, ScenarioVersion, TestCaseRun, TestRun  # noqa: E402


def _load_chain(evidence_dir: Path, run_id: str, case_id: str, step_index: int) -> dict | None:
    path = evidence_dir / run_id / case_id / f"observability-step-{step_index + 1}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _offline_recompute(db, report: dict, evidence_dir: Path) -> dict:
    contexts = []
    rows = []
    missing_evidence = []
    for item in report["cases"]:
        if item.get("status") == "NOT_RUN":
            continue
        case = db.get(TestCaseRun, uuid.UUID(item["case_run_id"]))
        if case is None:
            continue
        run = db.get(TestRun, case.run_id)
        env = db.get(Environment, run.environment_id) if run and run.environment_id else None
        env_config = dict(env.config or {}) if env else {}
        version = (
            db.get(ScenarioVersion, case.scenario_version_id)
            if case.scenario_version_id
            else None
        )
        steps = deepcopy(list(case.step_results or []))
        chains: dict[int, dict] = {}
        for idx, _step in enumerate(steps):
            chain = _load_chain(evidence_dir, str(case.run_id), str(case.id), idx)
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
            result = evaluate_case(
                assertions=list(version.assertions or []),
                evaluations=list(version.evaluations or []),
                step_results=steps,
                environment_requirements=dict(version.environment_requirements or {}),
                environment_config=env_config,
            )
        else:
            result = {
                "status": "BLOCKED",
                "failure_category": "scenario_version_missing",
                "failure_message": "场景版本缺失",
                "evaluations": [],
            }
        new_status = str(result.get("status") or "BLOCKED").upper()
        old_status = str(case.status or "").upper()
        rows.append(
            {
                "scenario_code": case.scenario_code,
                "run_id": str(case.run_id),
                "case_run_id": str(case.id),
                "old_status": old_status,
                "recomputed_status": new_status,
                "status_changed": old_status != new_status,
                "old_failure_category": case.failure_category,
                "recomputed_failure_category": result.get("failure_category"),
                "recomputed_failure_message": result.get("failure_message"),
            }
        )
        contexts.append(
            {
                "case_id": str(case.id),
                "scenario_code": case.scenario_code,
                "scenario_title": case.scenario_title,
                "category": case.category,
                "status": new_status,
                "steps_meta": list((version.steps if version else None) or []),
                "initial_context": dict((version.initial_context if version else None) or {}),
                "step_results": steps,
                "actual_summary": dict(case.actual_summary or {}),
                "chains": chains,
            }
        )
    metrics = _compute_metrics(contexts) if contexts else _empty_metrics()
    recovery = _compute_recovery_metrics(contexts) if contexts else _empty_recovery_metrics()
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "evaluator_version": EVALUATOR_VERSION,
        "evidence_dir": str(evidence_dir),
        "recomputed_coverage": {
            "cases": len(contexts),
            "status_counts": _status_counts(contexts),
            "policy": "只读离线重算；BLOCKED/ERROR/SKIPPED 不计入通过",
        },
        "status_changes": [row for row in rows if row["status_changed"]],
        "missing_evidence": missing_evidence,
        "metrics": metrics,
        "recovery": {"metrics": recovery},
        "efficiency": compute_efficiency_metrics(db),
        "cases": rows,
    }


def _fmt_rate(rate) -> str:
    return "N/A" if rate is None else f"{rate}%"


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
    return lines


def main() -> int:
    out_json = ROOT / "docs/evidence/conversation-batches/full-report.json"
    offline_json = ROOT / "docs/evidence/conversation-batches/full-report-offline-recompute.json"
    out_md = ROOT / "docs/14-conversation-full-report.md"
    evidence_dir = Path(settings.qa_evidence_dir)
    db = SessionLocal()
    try:
        db.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
        report = build_full_conversation_report(db)
        offline = _offline_recompute(db, report, evidence_dir)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        offline_json.write_text(
            json.dumps(offline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        lines = [
            "# NEXUS Conversation 专项全量 100 项执行报告",
            "",
            f"- 生成时间：{report['generated_at']}",
            f"- 评估器版本：`{report['evaluator_version']}`",
            "- 目标环境：前序全量基线 `http://127.0.0.1:18085`（集成目标 `d95afcce39bba456f1938f4a61a74eda551515cf`，构建 `aa732c95f3ff`）；缺陷修复复验 `http://127.0.0.1:18086`（NEXUS fix `203c4d2` + QA 观测 `3083b77`，构建 `202c3f46c7e4`）；受控故障注入 `http://127.0.0.1:18087`。",
            "- 平台验证状态：macOS 实机（Playwright/Chrome headless）已验证；Linux 实机暂缓/未验证。",
            "",
            "## 1. 覆盖与状态汇总",
            "",
            f"- 场景覆盖：{report['coverage']['total_scenarios']} / 100",
            f"- 最新逐场景状态：{report['coverage']['status_counts']}",
            f"- 总体通过率（PASS/100）：{_fmt_rate(report['coverage']['pass_rate'])}",
            f"- 规则：{report['coverage']['policy']}",
            "",
            "### 试点 10 项与新增 90 项",
            "",
            f"- 试点 Run：`{report['pilot_vs_remaining']['pilot_run_id']}`，"
            f"{report['pilot_vs_remaining']['pilot_count']} 项，原始状态 {report['pilot_vs_remaining']['pilot_status_counts']}；"
            f"当前最新逐项状态 {report['pilot_vs_remaining']['pilot_latest_status_counts']}",
            f"- 其余 90 项最新逐项结果：{report['pilot_vs_remaining']['remaining_status_counts']}",
            "",
            "### 分类覆盖",
            "",
        ]
        lines += _md_table(
            ["分类", "总数", "PASS", "FAIL", "BLOCKED", "ERROR", "SKIPPED", "通过率"],
            [
                [
                    row["category"],
                    row["total"],
                    row["PASS"],
                    row["FAIL"],
                    row["BLOCKED"],
                    row["ERROR"],
                    row["SKIPPED"],
                    _fmt_rate(row["pass_rate"]),
                ]
                for row in report["category_coverage"]
            ],
        )
        lines += ["", "## 2. 恢复成功率（重点指标，分项与统一口径）", ""]
        recovery_metrics = report["recovery"]["metrics"]
        lines.append(f"- 口径：{report['recovery']['policy']}")
        lines.append("")
        lines += _md_table(
            ["恢复指标", "分子", "分母", "比率", "排除状态", "计算规则", "证据来源"],
            [
                [
                    item["name"],
                    item["numerator"],
                    item["denominator"],
                    _fmt_rate(item["rate"]),
                    json.dumps(item.get("excluded_status_counts") or {}, ensure_ascii=False),
                    item["rule"],
                    item["evidence_source"],
                ]
                for item in recovery_metrics
            ],
        )
        eff = report.get("efficiency") or {}
        if eff:
            lines += ["", "## 3. 响应效率指标（补充任务书，基于现有证据离线计算）", ""]
            lines.append(f"- 统计范围：{eff.get('scope', {}).get('successful_scenario_definition')}")
            lines.append(f"- 环境上下文：{json.dumps(eff.get('scope', {}).get('environment_context'), ensure_ascii=False)}")
            lines.append("")
            lines.append("### 首个正文增量延迟（毫秒，点击发送 → 首个 message.text.delta）")
            lines.append("")
            lines.append(f"- 定义：{eff['first_text_delta_latency_ms']['definition']}")
            lines.append(f"- 证据：{eff['first_text_delta_latency_ms']['evidence_source']}")
            lines.append("")
            lines += _md_table(
                ["路由", "样本数", "p50", "p95", "最大", "缺失样本"],
                [
                    [route, stats["samples"], stats.get("p50"), stats.get("p95"), stats.get("max"), stats.get("missing")]
                    for route, stats in eff["first_text_delta_latency_ms"]["by_route"].items()
                ],
            )
            lines += ["", "### 模型调用次数（按完成场景，每场景总调用数）", ""]
            lines.append(f"- 定义：{eff['model_calls_per_scenario']['definition']}")
            lines.append(f"- 证据：{eff['model_calls_per_scenario']['evidence_source']}")
            lines.append("")
            lines += _md_table(
                ["路由", "样本数", "均值", "p50", "p95", "缺失"],
                [
                    [route, stats["samples"], stats.get("mean"), stats.get("p50"), stats.get("p95"), stats.get("missing")]
                    for route, stats in eff["model_calls_per_scenario"]["by_route"].items()
                ],
            )
            u = eff["unnecessary_model_calls"]
            lines += ["", "### 不必要模型调用", ""]
            lines.append(f"- {u['definition']}")
            lines.append(f"- 分子 {u['numerator']} / 分母 {u['denominator']} / 比例 {_fmt_rate(u['rate'])}；超限场景：{u['scenarios']}；缺失观测 {len(u['missing_observations'])} 项（不计为符合）。证据：{u['evidence_source']}")
            lines += ["", "### 总回答时长（毫秒，首次提交 → 最终服务端终态）", ""]
            lines.append(f"- 定义：{eff['total_answer_duration_ms']['definition']}")
            lines.append(f"- 证据：{eff['total_answer_duration_ms']['evidence_source']}")
            lines.append("")
            lines += _md_table(
                ["路由", "样本数", "p50", "p95", "最大", "缺失"],
                [
                    [route, stats["samples"], stats.get("p50"), stats.get("p95"), stats.get("max"), stats.get("missing")]
                    for route, stats in eff["total_answer_duration_ms"]["by_route"].items()
                ],
            )
        lines += ["", "## 4. 12 项 Conversation 专项指标", ""]
        lines += _md_table(
            ["指标", "分子", "分母", "比率", "状态分布", "计算规则"],
            [
                [
                    item["name"],
                    item["numerator"],
                    item["denominator"],
                    _fmt_rate(item["rate"]),
                    json.dumps(item.get("status_counts") or {}, ensure_ascii=False),
                    item["rule"],
                ]
                for item in report["metrics"]
            ],
        )
        lines += ["", "## 5. 各运行批次与预算", ""]
        lines += _md_table(
            ["Run ID", "名称", "实际执行场景（状态 / 场景版本）", "结果", "场景数", "Token", "耗时 ms", "目标 SHA/证据目录"],
            [
                [
                    run["run_id"],
                    run["name"],
                    "<br>".join(
                        f"{item['scenario_code']} ({item['status']} v{item['scenario_version']})"
                        for item in run.get("scenario_details", [])
                    ),
                    f"PASS {run['passed_cases']} / FAIL {run['failed_cases']} / BLOCKED {run['blocked_cases']} / ERROR {run['error_cases']} / SKIPPED {run['skipped_cases']}",
                    run["total_cases"],
                    run["total_tokens"],
                    run["total_duration_ms"],
                    f"{run.get('target_sha') or '—'}<br>{run['evidence_dir']}",
                ]
                for run in report["runs"]
            ],
        )
        lines += ["", "## 6. 缺陷关联", ""]
        lines += _md_table(
            ["缺陷", "场景", "等级", "状态", "标题", "关联 Run", "fixed_version"],
            [
                [
                    item["bug_code"],
                    item["scenario_code"] or "—",
                    item["severity"],
                    item["status"],
                    item["title"],
                    item["run_id"] or "—",
                    item["fixed_version"] or "—",
                ]
                for item in report["defects"]
            ],
        )
        lines += ["", "## 7. 100 项最新逐场景状态与证据", ""]
        lines += _md_table(
            ["场景 ID", "分类", "名称", "结果", "执行版本", "Run", "Token", "耗时 ms", "失败分类/缺陷", "证据目录"],
            [
                [
                    item["scenario_code"],
                    item["category"],
                    item["scenario_title"],
                    item["status"],
                    item.get("executed_scenario_version", "—"),
                    (item.get("run_id") or "—")[:8],
                    item.get("total_tokens", "—"),
                    item.get("duration_ms", "—"),
                    f"{item.get('failure_category') or '—'}"
                    + (f" / {item['defect_code']}" if item.get("defect_code") else ""),
                    item.get("evidence_dir", "—"),
                ]
                for item in report["cases"]
            ],
        )
        lines += ["", "## 8. 只读离线重算", ""]
        lines.append(f"- 重算评估器版本：`{offline['evaluator_version']}`")
        lines.append(f"- 重算覆盖：{offline['recomputed_coverage']['cases']} 项，状态 {offline['recomputed_coverage']['status_counts']}")
        lines.append(f"- 状态变化：{len(offline['status_changes'])} 项")
        lines.append(f"- 缺失观测证据：{len(offline['missing_evidence'])} 项")
        if offline["status_changes"]:
            lines.append("")
            lines += _md_table(
                ["场景", "原状态", "重算状态", "原因"],
                [
                    [
                        item["scenario_code"],
                        item["old_status"],
                        item["recomputed_status"],
                        item["recomputed_failure_message"] or item["recomputed_failure_category"] or "—",
                    ]
                    for item in offline["status_changes"]
                ],
            )
        lines += ["", "## 9. 未覆盖风险与边界", ""]
        lines += [
            "- 原 2 项环境阻塞已解除：CONV-ABNORMAL-005 在 `http://127.0.0.1:18087` 受控故障注入目标（真实 NEXUS 低 token 预算）通过；CONV-ABNORMAL-010 通过真实浏览器同键重试钩子验证通过；原始 BLOCKED Run 仍保留。",
            "- 18 项修复缺陷均已关联最终候选新 Run 并关闭；中间重试产生的重复 defect 记录（BUG-20261224-27C7BB）按同场景同根因合并关闭，保留原始 Run 与证据。",
            "- 目标环境预算基线：Batch 01 期间发现 18085 残留 INTELLIGENCE_MAX_TOKENS=1；已暂停并恢复同提交/同构建正常预算后重试，相关记录见 `docs/evidence/conversation-batches/baseline-and-env-note.json`。",
            "- 本轮修复复验评估器为 `1.3-tool-dedupe-20261224`：修复跨来源工具调用重复计数；场景预期修正保留旧版本与历史 Run。",
            "- 响应效率指标已基于现有证据离线计算（不重跑已通过场景）；模型调用数缺失按 missing 单列，未以 0 替代。",
            "- Linux 实机验证暂缓/未验证；未配置模型质量评分器；观测契约仍缺内部上下文检索/权限允许事件等（详见 `docs/15-conversation-recovery-risks.md`）。",
        ]
        out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(
            f"full report written: {out_json} / {offline_json} / {out_md}; "
            f"coverage={report['coverage']['status_counts']} offline_changes={len(offline['status_changes'])}"
        )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
