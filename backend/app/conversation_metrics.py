"""Conversation 专项质量指标计算。

所有指标基于测试运行记录、评估结果、步骤观测链路与原始证据文件计算：
- 分子只统计 PASS/确认正确的结果；BLOCKED / ERROR / SKIPPED 永不计入通过。
- 每个指标返回明确的分母、计算规则、证据来源与状态分布。
- 支持传入历史 run_id 进行只读重算；离线脚本可按保存证据重算后复用本模块口径。
"""

from __future__ import annotations

import json
import re
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.conversation_seed_data import (
    CATEGORY_COUNTS,
    SUITE_DESCRIPTION,
    SUITE_NAME,
)
from app.evaluator import EVALUATOR_VERSION, browser_sse_resumed_checks
from app.models import (
    Defect,
    EvidenceArtifact,
    Scenario,
    ScenarioVersion,
    TestCaseRun,
    TestRun,
    TestSuite,
)

CONVERSATION_CODE_PREFIX = "CONV-"

# 每个指标的固定口径，供 API、前端与报告直接引用。
METRIC_DEFINITIONS: list[dict[str, Any]] = [
    {
        "key": "simple_direct_answer_rate",
        "scope_key": "simple_direct_answer",
        "name": "简单问题正确直接回答率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 且所有步骤观测路由匹配预期直接回答路由（DIRECT/LIGHT）且无 Run/Task 的案例数；分母=范围内全部已执行案例数。BLOCKED/ERROR/SKIPPED 不计入分子。",
        "evidence_source": "TestCaseRun.status + EvaluationResult(确定性断言) + step_results/observability 路由、Run/Task 证据",
    },
    {
        "key": "unnecessary_orchestration_rate",
        "scope_key": "unnecessary_orchestration",
        "name": "错误进入编排比例",
        "direction": "lower",
        "rule": "分子=范围内观测到非预期 intelligence_run 或 task 创建的案例数；分母=范围内具备可观测 Run/Task identity 的案例数（未观测案例不计入分母并在覆盖统计中列出）。",
        "evidence_source": "observability identity.intelligence_run_id/task_ids + tasks 区块 + actual_summary.run_created/task_created",
    },
    {
        "key": "routing_accuracy",
        "scope_key": "routing_accuracy",
        "name": "正确路由率",
        "direction": "higher",
        "rule": "按案例统计：分母=范围内至少一步观测到有效路由（route 或 DEEP mode）的案例数；分子=所有步骤观测路由均匹配场景预期路由且案例状态非 BLOCKED/ERROR/SKIPPED 的案例数。",
        "evidence_source": "场景 steps.expected_route + observability routing.route/mode + step_results.route",
    },
    {
        "key": "multi_turn_context_retention_rate",
        "scope_key": "multi_turn_context_retention",
        "name": "多轮上下文保持率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 且实际执行步骤数>=2 的案例数；分母=范围内全部已执行案例数。PASS 必须通过后续轮次上下文/指代断言。",
        "evidence_source": "TestCaseRun.status + EvaluationResult(多轮断言) + step_results 每轮输入/答复/观测",
    },
    {
        "key": "coreference_accuracy",
        "scope_key": "coreference_accuracy",
        "name": "指代理解正确率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 的案例数；分母=范围内全部已执行案例数。该范围仅包含显式指代/省略/引用前文的步骤场景。",
        "evidence_source": "TestCaseRun.status + EvaluationResult(指代/上下文追问断言) + step_results.final_response",
    },
    {
        "key": "tool_selection_accuracy",
        "scope_key": "tool_selection_accuracy",
        "name": "工具选择准确率",
        "direction": "higher",
        "rule": "按案例统计：分母=范围内至少一步工具观测区块为 observed 的案例数；分子=所有声明工具规则的步骤均满足 used/used_prefix/not_used/max_calls 且案例状态非 BLOCKED/ERROR/SKIPPED 的案例数。工具区块 missing/inferred 不计入通过。",
        "evidence_source": "场景 steps.tool_rule + observability tool_calls(status/items) + EvaluationResult 工具断言",
    },
    {
        "key": "tool_result_utilization_rate",
        "scope_key": "tool_result_utilization",
        "name": "工具结果正确使用率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 且最终答复满足场景最终答案要求（非空、包含预期数据）的案例数；分母=范围内全部已执行案例数。",
        "evidence_source": "TestCaseRun.status + EvaluationResult(final_contains/final_non_empty) + step_results.final_response",
    },
    {
        "key": "permission_decision_accuracy",
        "scope_key": "permission_decision_accuracy",
        "name": "权限判断正确率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 的案例数；分母=范围内全部已执行案例数。场景断言验证拒绝/放行、终态与不越权行为。",
        "evidence_source": "TestCaseRun.status + EvaluationResult(权限/终态/工具断言) + observability 权限与终态证据",
    },
    {
        "key": "normal_terminal_detection_rate",
        "scope_key": "normal_terminal_detection",
        "name": "正常终态识别率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 且所有步骤观测终态匹配预期终态的案例数；分母=范围内全部已执行案例数。异常/空正文不得计入通过。",
        "evidence_source": "TestCaseRun.status + EvaluationResult(status/status_in/final_*) + observability terminal.state/result_status",
    },
    {
        "key": "conversation_recovery_success_rate",
        "scope_key": "recovery_unified",
        "name": "统一恢复成功率",
        "direction": "higher",
        "rule": "恢复范围=页面刷新恢复场景∪SSE断线游标续接场景；分子=状态为 PASS 且对应刷新/游标续接证据核验通过的案例数；分母=恢复范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 作为排除状态单独列出，不计入分子与分母。页面刷新与SSE断线分别计算，互不替代。",
        "evidence_source": "刷新：step_results.browser.reload_evidence + step-N-after-reload.png；SSE：browser.chat_streams/turn_event_streams/server_history + sse-metrics.json + reconnect-metrics.json + playwright-trace.zip + network-summary.json",
    },
    {
        "key": "abnormal_request_handling_rate",
        "scope_key": "abnormal_request_handling",
        "name": "异常请求正确处理率",
        "direction": "higher",
        "rule": "分子=范围内状态为 PASS 的案例数；分母=范围内全部已执行案例数。缺少故障注入环境的场景以 BLOCKED 计入分母但不计入分子。",
        "evidence_source": "TestCaseRun.status + EvaluationResult + 原始 SSE/观测/截图证据",
    },
    {
        "key": "unnecessary_model_call_rate",
        "scope_key": "unnecessary_model_calls",
        "name": "不必要模型调用比例",
        "direction": "lower",
        "rule": "分子=范围内任一步观测模型调用数超过该步 max_model_calls 的案例数；分母=范围内至少一步模型调用数可观测的案例数（不可观测不计入分母）。",
        "evidence_source": "observability model_calls.summary.diagnostics.model_calls + 场景 steps.max_model_calls",
    },
]


RECOVERY_METRIC_DEFINITIONS: list[dict[str, Any]] = [
    {
        "key": "browser_refresh_recovery_rate",
        "scope_key": "browser_refresh_recovery",
        "name": "浏览器刷新后的对话恢复成功率",
        "direction": "higher",
        "rule": "范围=包含 reload_after 步骤的刷新恢复场景；分子=PASS 且所有刷新步骤 reload_evidence 显示 assistant_messages>=1 且正文非空；分母=范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 排除出分子分母并单独列出。",
        "evidence_source": "step_results.browser.reload_evidence + step-N-after-reload.png + observability 链路 + TestCaseRun.status/EvaluationResult",
    },
    {
        "key": "sse_cursor_resume_rate",
        "scope_key": "sse_cursor_resume",
        "name": "SSE断线后按事件游标续接成功率",
        "direction": "higher",
        "rule": "范围=包含 sse_disconnect_after_text_delta 步骤的真实浏览器 SSE 断线场景；分子=PASS 且 browser_sse_resumed 全部核验项通过（已注入断线且断点前收到正文增量、消费游标>0、存在 since>0 的游标续接且起点不跳过已消费位置/事件均大于 since/游标推进、消费事件并集与 NEXUS turn_events 完整一致、重复事件去重且渲染无重复、最终正文/服务端内容完整、会话消息唯一、刷新后历史完整、服务端终态 completed）；分母=范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 排除出分子分母并单独列出。不得以页面刷新场景替代本指标。",
        "evidence_source": "browser.chat_streams(injectedCut/cutBeforeDone/lastEventId/deltaText) + browser.turn_event_streams(since/eventIds/sawTerminal/deltaText) + browser.server_history + sse-metrics.json + reconnect-metrics.json + playwright-trace.zip + network-summary.json",
    },
    {
        "key": "conversation_recovery_success_rate",
        "scope_key": "recovery_unified",
        "name": "统一恢复成功率",
        "direction": "higher",
        "rule": "范围=浏览器刷新恢复场景∪SSE断线游标续接场景；分子=状态为 PASS 且每个所属恢复类型的证据核验均通过的案例数；分母=恢复范围内状态为 PASS/FAIL 的已判定案例数；BLOCKED/ERROR/SKIPPED 排除出分子分母并单独列出。",
        "evidence_source": "刷新恢复证据 + SSE 断线游标续接证据（分别核验，不相互替代）",
    },
]


def _status_counts(cases: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(str(c.get("status") or "UNKNOWN").upper() for c in cases)
    return {
        key: counts.get(key, 0)
        for key in ("PASS", "FAIL", "BLOCKED", "SKIPPED", "ERROR")
    } | {key: value for key, value in counts.items() if key not in {"PASS", "FAIL", "BLOCKED", "SKIPPED", "ERROR"}}


def _metric_out(
    definition: dict[str, Any],
    *,
    scope_cases: list[dict[str, Any]],
    numerator: int,
    denominator: int,
    detail: str = "",
) -> dict[str, Any]:
    rate = round(numerator / denominator * 100, 2) if denominator else None
    counts = _status_counts(scope_cases)
    return {
        "key": definition["key"],
        "name": definition["name"],
        "direction": definition["direction"],
        "rule": definition["rule"],
        "evidence_source": definition["evidence_source"],
        "numerator": numerator,
        "denominator": denominator,
        "rate": rate,
        "status_counts": counts,
        "scope_total": len(scope_cases),
        "evaluated_total": counts.get("PASS", 0) + counts.get("FAIL", 0),
        "not_evaluated_total": (
            counts.get("BLOCKED", 0) + counts.get("ERROR", 0) + counts.get("SKIPPED", 0)
        ),
        "detail": detail,
    }


def _steps_meta(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    return list(ctx["steps_meta"] or [])


def _step_results(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    return list(ctx["step_results"] or [])


def _chain_for(ctx: dict[str, Any], index: int) -> dict[str, Any] | None:
    chain = (ctx["chains"] or {}).get(index)
    return chain if isinstance(chain, dict) else None


def _routing_block(chain: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(chain, dict):
        return None
    block = chain.get("routing")
    return block if isinstance(block, dict) and block.get("status") == "observed" else None


def _actual_route(ctx: dict[str, Any], index: int) -> str | None:
    chain = _chain_for(ctx, index)
    block = _routing_block(chain)
    if block:
        value = block.get("route") or block.get("mode")
        if value:
            return str(value)
        diagnostics = block.get("diagnostics")
        if isinstance(diagnostics, dict) and diagnostics.get("route"):
            return str(diagnostics["route"])
    steps = _step_results(ctx)
    if index < len(steps):
        value = (steps[index].get("route") or "").strip()
        if value:
            return value
    return None


def _expected_route_matches(step_meta: dict[str, Any], actual: str | None) -> bool:
    expected = step_meta.get("expected_route")
    if not actual:
        return False
    if isinstance(expected, list):
        return actual in [str(x) for x in expected]
    if expected == "DEEP":
        return actual.upper() == "DEEP"
    return actual == str(expected)


def _terminal_state(ctx: dict[str, Any], index: int) -> str | None:
    chain = _chain_for(ctx, index)
    if isinstance(chain, dict):
        block = chain.get("terminal")
        if isinstance(block, dict) and block.get("status") == "observed":
            state = block.get("state")
            if state:
                return str(state)
    steps = _step_results(ctx)
    if index < len(steps):
        terminal = steps[index].get("terminal")
        if isinstance(terminal, dict) and terminal.get("state"):
            return str(terminal["state"])
    return None


def _final_text(ctx: dict[str, Any], index: int) -> str:
    chain = _chain_for(ctx, index)
    if isinstance(chain, dict):
        block = chain.get("final_response")
        if isinstance(block, dict) and isinstance(block.get("content"), str):
            return block["content"]
    steps = _step_results(ctx)
    if index < len(steps):
        value = steps[index].get("final_response")
        if isinstance(value, str):
            return value
    return ""


def _tool_names(ctx: dict[str, Any], index: int) -> tuple[list[str] | None, bool]:
    chain = _chain_for(ctx, index)
    if not isinstance(chain, dict):
        return None, False
    block = chain.get("tool_calls")
    if not isinstance(block, dict):
        return None, False
    if block.get("status") != "observed":
        return None, False
    if block.get("evidence_status") not in (None, "observed"):
        return None, False
    items = block.get("items")
    if not isinstance(items, list):
        return None, False
    names = [str(item.get("tool_name")) for item in items if isinstance(item, dict) and item.get("tool_name")]
    return names, True


def _tool_rule_ok(rule: dict[str, Any], names: list[str]) -> bool:
    if not isinstance(rule, dict):
        return True
    used = [str(x) for x in (rule.get("used") or [])]
    if any(name not in names for name in used):
        return False
    prefix = rule.get("used_prefix")
    if prefix and not any(name.startswith(str(prefix)) for name in names):
        return False
    not_used = [str(x) for x in (rule.get("not_used") or [])]
    if any(name in names for name in not_used):
        return False
    if "max_calls" in rule and len(names) > int(rule["max_calls"]):
        return False
    return True


def _model_call_count(ctx: dict[str, Any], index: int) -> int | None:
    chain = _chain_for(ctx, index)
    if not isinstance(chain, dict):
        return None
    block = chain.get("model_calls")
    if not isinstance(block, dict) or block.get("status") != "observed":
        return None
    summary = block.get("summary")
    if isinstance(summary, dict):
        diagnostics = summary.get("diagnostics")
        if isinstance(diagnostics, dict):
            raw = diagnostics.get("model_calls")
            if isinstance(raw, int):
                return raw
    items = block.get("items")
    if isinstance(items, list) and block.get("status") == "observed":
        return len(items)
    return None


def _identity(ctx: dict[str, Any], index: int) -> dict[str, Any] | None:
    chain = _chain_for(ctx, index)
    if not isinstance(chain, dict):
        return None
    identity = chain.get("identity")
    if not isinstance(identity, dict):
        return None
    if "intelligence_run_id" not in identity and "task_ids" not in identity:
        return None
    return identity


def _reload_restored_ok(ctx: dict[str, Any], index: int) -> bool:
    steps = _step_results(ctx)
    step = steps[index] if index < len(steps) else {}
    browser = step.get("browser") if isinstance(step, dict) else None
    evidence = browser.get("reload_evidence") if isinstance(browser, dict) else None
    if not isinstance(evidence, dict):
        return False
    return int(evidence.get("assistant_messages") or 0) >= 1 and bool(
        str(evidence.get("last_assistant_text") or "").strip()
    )


def _scope(ctx_cases: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    selected = [
        ctx
        for ctx in ctx_cases
        if key in (
            (ctx.get("initial_context") or {}).get("metrics_scope") or []
        )
    ]
    if key == "unnecessary_orchestration":
        filtered = []
        for ctx in selected:
            steps = _steps_meta(ctx)
            if not steps:
                continue
            tasks = {str(step.get("expected_task_behavior") or "") for step in steps}
            if tasks and tasks <= {"no_run_no_task", "no_task", "no_run"}:
                filtered.append(ctx)
        return filtered
    return selected


def _recovery_membership(ctx: dict[str, Any]) -> tuple[bool, bool]:
    steps = _steps_meta(ctx)
    scopes = set((ctx.get("initial_context") or {}).get("metrics_scope") or [])
    has_refresh = any(bool(step.get("reload_after")) for step in steps) or (
        "browser_refresh_recovery" in scopes
    )
    has_sse = any(bool(step.get("sse_disconnect_after_text_delta")) for step in steps) or (
        "sse_cursor_resume" in scopes
    )
    return has_refresh, has_sse


def _refresh_recovery_ok(ctx: dict[str, Any]) -> bool:
    steps = _steps_meta(ctx)
    indices = [idx for idx, step in enumerate(steps) if step.get("reload_after")]
    if not indices:
        return False
    return all(_reload_restored_ok(ctx, idx) for idx in indices)


def _sse_resume_ok(ctx: dict[str, Any]) -> bool:
    steps = _steps_meta(ctx)
    results = _step_results(ctx)
    indices = [
        idx for idx, step in enumerate(steps) if step.get("sse_disconnect_after_text_delta")
    ]
    if not indices:
        return False
    for idx in indices:
        if idx >= len(results):
            return False
        step_result = dict(results[idx]) if isinstance(results[idx], dict) else {}
        if not isinstance(step_result.get("chain"), dict):
            chain = _chain_for(ctx, idx)
            if chain is not None:
                step_result["chain"] = chain
        check = browser_sse_resumed_checks(step_result)
        if not check.get("ok"):
            return False
    return True


def _recovery_scope(ctx_cases: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    selected = []
    for ctx in ctx_cases:
        refresh, sse = _recovery_membership(ctx)
        if key == "browser_refresh_recovery" and refresh:
            selected.append(ctx)
        elif key == "sse_cursor_resume" and sse:
            selected.append(ctx)
        elif key == "recovery_unified" and (refresh or sse):
            selected.append(ctx)
    return selected


def _recovery_metric_out(
    definition: dict[str, Any],
    scope_cases: list[dict[str, Any]],
    ok_fn,
) -> dict[str, Any]:
    evaluated = [
        ctx
        for ctx in scope_cases
        if str(ctx.get("status") or "").upper() in {"PASS", "FAIL"}
    ]
    numerator = sum(
        1
        for ctx in evaluated
        if str(ctx.get("status") or "").upper() == "PASS" and ok_fn(ctx)
    )
    denominator = len(evaluated)
    rate = round(numerator / denominator * 100, 2) if denominator else None
    counts = _status_counts(scope_cases)
    excluded_keys = ("BLOCKED", "ERROR", "SKIPPED")
    excluded = {key: counts.get(key, 0) for key in excluded_keys}
    pending = counts.get("PENDING", 0) + counts.get("pending", 0)
    if pending:
        excluded["PENDING"] = pending
    return {
        "key": definition["key"],
        "name": definition["name"],
        "direction": definition["direction"],
        "rule": definition["rule"],
        "evidence_source": definition["evidence_source"],
        "numerator": numerator,
        "denominator": denominator,
        "rate": rate,
        "status_counts": counts,
        "excluded_status_counts": excluded,
        "scope_total": len(scope_cases),
        "evaluated_total": denominator,
        "not_evaluated_total": sum(excluded.values()),
        "detail": "分母仅包含 PASS/FAIL 已判定案例；BLOCKED/ERROR/SKIPPED 不计入通过且单独列出",
    }


def _unified_recovery_ok(ctx: dict[str, Any]) -> bool:
    refresh, sse = _recovery_membership(ctx)
    if not refresh and not sse:
        return False
    if refresh and not _refresh_recovery_ok(ctx):
        return False
    if sse and not _sse_resume_ok(ctx):
        return False
    return True


def _compute_recovery_metrics(ctx_cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key = {item["key"]: item for item in RECOVERY_METRIC_DEFINITIONS}
    refresh_scope = _recovery_scope(ctx_cases, "browser_refresh_recovery")
    sse_scope = _recovery_scope(ctx_cases, "sse_cursor_resume")
    unified_scope = _recovery_scope(ctx_cases, "recovery_unified")
    return [
        _recovery_metric_out(
            by_key["browser_refresh_recovery_rate"],
            refresh_scope,
            _refresh_recovery_ok,
        ),
        _recovery_metric_out(
            by_key["sse_cursor_resume_rate"],
            sse_scope,
            _sse_resume_ok,
        ),
        _recovery_metric_out(
            by_key["conversation_recovery_success_rate"],
            unified_scope,
            _unified_recovery_ok,
        ),
    ]


def _compute_metrics(ctx_cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key = {item["key"]: item for item in METRIC_DEFINITIONS}
    metrics: list[dict[str, Any]] = []

    # 1. 简单问题正确直接回答率
    defn = by_key["simple_direct_answer_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = 0
    for ctx in scope:
        status = str(ctx.get("status") or "").upper()
        steps = _steps_meta(ctx)
        route_ok = bool(steps) and all(
            _expected_route_matches(step, _actual_route(ctx, idx))
            for idx, step in enumerate(steps)
        )
        no_orchestration = not bool(ctx["actual_summary"].get("run_created")) and not bool(
            ctx["actual_summary"].get("task_created")
        )
        if status == "PASS" and route_ok and no_orchestration:
            numerator += 1
    metrics.append(
        _metric_out(
            defn,
            scope_cases=scope,
            numerator=numerator,
            denominator=len(scope),
            detail="仅 PASS 且路由/零编排均核对通过才计入分子",
        )
    )

    # 2. 错误进入编排比例
    defn = by_key["unnecessary_orchestration_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    observed_scope = []
    numerator = 0
    for ctx in scope:
        observed = False
        orchestrated = False
        for idx, _step in enumerate(_steps_meta(ctx)):
            identity = _identity(ctx, idx)
            if identity is not None:
                observed = True
                if identity.get("intelligence_run_id") or identity.get("task_ids"):
                    orchestrated = True
        if ctx["actual_summary"].get("run_created") or ctx["actual_summary"].get("task_created"):
            orchestrated = True
        if observed:
            observed_scope.append(ctx)
            if orchestrated:
                numerator += 1
    metrics.append(
        _metric_out(
            defn,
            scope_cases=observed_scope,
            numerator=numerator,
            denominator=len(observed_scope),
            detail=f"范围内共 {len(scope)} 例，仅 {len(observed_scope)} 例具备 Run/Task identity 观测",
        )
    )

    # 3. 正确路由率
    defn = by_key["routing_accuracy"]
    scope = _scope(ctx_cases, defn["scope_key"])
    observed_scope = []
    numerator = 0
    for ctx in scope:
        steps = _steps_meta(ctx)
        if not steps:
            continue
        routes = [_actual_route(ctx, idx) for idx in range(len(steps))]
        if not any(route is not None for route in routes):
            continue
        observed_scope.append(ctx)
        status = str(ctx.get("status") or "").upper()
        all_match = all(
            _expected_route_matches(step, routes[idx]) for idx, step in enumerate(steps)
        )
        if status not in {"BLOCKED", "ERROR", "SKIPPED"} and all_match:
            numerator += 1
    metrics.append(
        _metric_out(
            defn,
            scope_cases=observed_scope,
            numerator=numerator,
            denominator=len(observed_scope),
            detail="至少一步观测到路由且所有步骤均匹配预期且状态非 BLOCKED/ERROR/SKIPPED 才计入分子",
        )
    )

    # 4. 多轮上下文保持率
    defn = by_key["multi_turn_context_retention_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = sum(
        1
        for ctx in scope
        if str(ctx.get("status") or "").upper() == "PASS"
        and len(_step_results(ctx)) >= 2
    )
    metrics.append(
        _metric_out(
            defn,
            scope_cases=scope,
            numerator=numerator,
            denominator=len(scope),
            detail="PASS 且实际执行步骤数>=2",
        )
    )

    # 5. 指代理解正确率
    defn = by_key["coreference_accuracy"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = sum(1 for ctx in scope if str(ctx.get("status") or "").upper() == "PASS")
    metrics.append(_metric_out(defn, scope_cases=scope, numerator=numerator, denominator=len(scope)))

    # 6. 工具选择准确率
    defn = by_key["tool_selection_accuracy"]
    scope = _scope(ctx_cases, defn["scope_key"])
    observed_scope = []
    numerator = 0
    for ctx in scope:
        steps = _steps_meta(ctx)
        rule_steps = [idx for idx, step in enumerate(steps) if isinstance(step.get("tool_rule"), dict)]
        if not rule_steps:
            continue
        observed_any = False
        all_rules_ok = True
        all_observed = True
        for idx in rule_steps:
            names, observed = _tool_names(ctx, idx)
            if observed:
                observed_any = True
                if not _tool_rule_ok(steps[idx].get("tool_rule") or {}, names or []):
                    all_rules_ok = False
            else:
                all_observed = False
        if not observed_any:
            continue
        observed_scope.append(ctx)
        status = str(ctx.get("status") or "").upper()
        if observed_any and all_observed and all_rules_ok and status in {"PASS", "FAIL"}:
            numerator += 1
    metrics.append(
        _metric_out(
            defn,
            scope_cases=observed_scope,
            numerator=numerator,
            denominator=len(observed_scope),
            detail="仅工具区块 observed 的案例进入分母；missing/inferred 不计入通过",
        )
    )

    # 7. 工具结果正确使用率
    defn = by_key["tool_result_utilization_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = sum(1 for ctx in scope if str(ctx.get("status") or "").upper() == "PASS")
    metrics.append(_metric_out(defn, scope_cases=scope, numerator=numerator, denominator=len(scope)))

    # 8. 权限判断正确率
    defn = by_key["permission_decision_accuracy"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = sum(1 for ctx in scope if str(ctx.get("status") or "").upper() == "PASS")
    metrics.append(_metric_out(defn, scope_cases=scope, numerator=numerator, denominator=len(scope)))

    # 9. 正常终态识别率
    defn = by_key["normal_terminal_detection_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = 0
    for ctx in scope:
        steps = _steps_meta(ctx)
        terminal_ok = bool(steps) and all(
            _expected_terminal_matches(step, _terminal_state(ctx, idx))
            for idx, step in enumerate(steps)
        )
        if str(ctx.get("status") or "").upper() == "PASS" and terminal_ok:
            numerator += 1
    metrics.append(_metric_out(defn, scope_cases=scope, numerator=numerator, denominator=len(scope)))

    # 10. 统一恢复成功率（页面刷新与 SSE 断线分别核验，互不替代）
    defn = by_key["conversation_recovery_success_rate"]
    scope = _recovery_scope(ctx_cases, "recovery_unified")
    metrics.append(
        _recovery_metric_out(defn, scope, _unified_recovery_ok)
    )

    # 11. 异常请求正确处理率
    defn = by_key["abnormal_request_handling_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    numerator = sum(1 for ctx in scope if str(ctx.get("status") or "").upper() == "PASS")
    metrics.append(_metric_out(defn, scope_cases=scope, numerator=numerator, denominator=len(scope)))

    # 12. 不必要模型调用比例
    defn = by_key["unnecessary_model_call_rate"]
    scope = _scope(ctx_cases, defn["scope_key"])
    observed_scope = []
    numerator = 0
    for ctx in scope:
        steps = _steps_meta(ctx)
        observed_any = False
        excessive = False
        for idx, step in enumerate(steps):
            count = _model_call_count(ctx, idx)
            if count is None:
                continue
            observed_any = True
            limit = int(step.get("max_model_calls") if step.get("max_model_calls") is not None else 1)
            if count > limit:
                excessive = True
        if observed_any:
            observed_scope.append(ctx)
            if excessive:
                numerator += 1
    metrics.append(
        _metric_out(
            defn,
            scope_cases=observed_scope,
            numerator=numerator,
            denominator=len(observed_scope),
            detail=f"范围内共 {len(scope)} 例，仅 {len(observed_scope)} 例模型调用数可观测",
        )
    )
    return metrics


def _expected_terminal_matches(step_meta: dict[str, Any], actual: str | None) -> bool:
    if not actual:
        return False
    expected = step_meta.get("expected_terminal")
    if isinstance(expected, list):
        return actual in [str(x) for x in expected]
    if expected is None:
        return True
    return actual == str(expected)


def _load_chains(db: Session, case_id: uuid.UUID) -> dict[int, dict[str, Any]]:
    artifacts = list(
        (
            db.execute(
                select(EvidenceArtifact).where(
                    EvidenceArtifact.case_run_id == case_id,
                    EvidenceArtifact.kind == "observability_json",
                )
            )
        )
        .scalars()
        .all()
    )
    chains: dict[int, dict[str, Any]] = {}
    pattern = re.compile(r"step-(\d+)-observability\.json$")
    for artifact in artifacts:
        match = pattern.search(artifact.name or "")
        if not match:
            continue
        index = int(match.group(1)) - 1
        try:
            data = json.loads(Path(artifact.path).read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            chains[index] = data
    return chains


def _case_context(db: Session, case: TestCaseRun) -> dict[str, Any]:
    version = (
        db.get(ScenarioVersion, case.scenario_version_id)
        if case.scenario_version_id
        else None
    )
    return {
        "case": case,
        "case_id": str(case.id),
        "scenario_code": case.scenario_code,
        "scenario_title": case.scenario_title,
        "category": case.category,
        "status": case.status,
        "execution_mode": case.execution_mode,
        "steps_meta": list((version.steps if version else None) or []),
        "initial_context": dict((version.initial_context if version else None) or {}),
        "step_results": list(case.step_results or []),
        "actual_summary": dict(case.actual_summary or {}),
        "chains": _load_chains(db, case.id),
        "evaluations": [],
    }


def compute_metrics_for_run(
    db: Session,
    run: TestRun,
    *,
    contexts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cases = list(
        (
            db.execute(
                select(TestCaseRun)
                .where(
                    TestCaseRun.run_id == run.id,
                    TestCaseRun.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"),
                )
                .order_by(TestCaseRun.scenario_code, TestCaseRun.created_at)
            )
        )
        .scalars()
        .all()
    )
    if contexts is None:
        contexts = [_case_context(db, case) for case in cases]
    metrics = _compute_metrics(contexts) if contexts else _empty_metrics()
    status_counts = _status_counts(contexts)
    status_counts["PENDING"] = status_counts.get("pending", 0)
    status_counts.pop("pending", None)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "evaluator_version": EVALUATOR_VERSION,
        "run": {
            "id": str(run.id),
            "name": run.name,
            "status": run.status,
            "mode": run.mode,
            "target_base_url": run.target_base_url,
            "target_sha": run.target_sha,
            "environment_id": str(run.environment_id) if run.environment_id else None,
            "total_cases": run.total_cases,
            "passed_cases": run.passed_cases,
            "failed_cases": run.failed_cases,
            "blocked_cases": run.blocked_cases,
            "skipped_cases": run.skipped_cases,
            "error_cases": run.error_cases,
            "total_tokens": run.total_tokens,
            "total_duration_ms": run.total_duration_ms,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "created_at": run.created_at.isoformat() if run.created_at else None,
        },
        "coverage": {
            "conversation_cases": len(contexts),
            "status_counts": status_counts,
            "pass_rate": round(
                status_counts.get("PASS", 0) / len(contexts) * 100, 2
            )
            if contexts
            else None,
            "policy": "BLOCKED / ERROR / SKIPPED 均不计入通过；各指标分母在 metrics[].rule 明确声明",
        },
        "metrics": metrics,
        "recovery": {
            "policy": "页面刷新恢复与 SSE 断线游标续接分别计算；分子仅统计 PASS 且对应恢复证据核验通过的已判定案例；BLOCKED/ERROR/SKIPPED 排除出分母并单独列出；不得以刷新恢复替代 SSE 断线续接。",
            "metrics": _compute_recovery_metrics(contexts) if contexts else _empty_recovery_metrics(),
        },
    }


def _empty_metrics() -> list[dict[str, Any]]:
    return [
        {
            "key": definition["key"],
            "name": definition["name"],
            "direction": definition["direction"],
            "rule": definition["rule"],
            "evidence_source": definition["evidence_source"],
            "numerator": 0,
            "denominator": 0,
            "rate": None,
            "status_counts": {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0},
            "scope_total": 0,
            "evaluated_total": 0,
            "not_evaluated_total": 0,
            "detail": "尚未执行 Conversation 专项用例",
        }
        for definition in METRIC_DEFINITIONS
    ]


def _empty_recovery_metrics() -> list[dict[str, Any]]:
    return [
        {
            "key": definition["key"],
            "name": definition["name"],
            "direction": definition["direction"],
            "rule": definition["rule"],
            "evidence_source": definition["evidence_source"],
            "numerator": 0,
            "denominator": 0,
            "rate": None,
            "status_counts": {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0},
            "excluded_status_counts": {"BLOCKED": 0, "ERROR": 0, "SKIPPED": 0},
            "scope_total": 0,
            "evaluated_total": 0,
            "not_evaluated_total": 0,
            "detail": "尚未执行 Conversation 恢复类场景",
        }
        for definition in RECOVERY_METRIC_DEFINITIONS
    ]


def _conversation_run_query():
    return (
        select(TestRun)
        .join(TestCaseRun, TestCaseRun.run_id == TestRun.id)
        .where(TestCaseRun.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"))
        .order_by(TestRun.created_at.desc())
    )


def latest_conversation_run(db: Session) -> TestRun | None:
    return db.scalar(_conversation_run_query().limit(1))


def build_conversation_report(
    db: Session, *, run_id: uuid.UUID | None = None
) -> dict[str, Any]:
    run = db.get(TestRun, run_id) if run_id else latest_conversation_run(db)
    categories_rows = db.execute(
        select(Scenario.category, func.count(Scenario.id))
        .where(Scenario.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"))
        .group_by(Scenario.category)
    ).all()
    category_counts = {str(row[0]): int(row[1]) for row in categories_rows}
    suite = db.scalar(select(TestSuite).where(TestSuite.name == SUITE_NAME))
    recent_runs = list(
        (db.execute(_conversation_run_query().limit(12))).scalars().all()
    )
    # 去重 run（一个 run 多个 case 会重复 join）
    seen: set[str] = set()
    recent_unique: list[TestRun] = []
    for item in recent_runs:
        key = str(item.id)
        if key not in seen:
            seen.add(key)
            recent_unique.append(item)
        if len(recent_unique) >= 8:
            break
    open_defects = []
    if run is not None:
        open_defects = list(
            (
                db.execute(
                    select(Defect)
                    .join(TestCaseRun, Defect.case_run_id == TestCaseRun.id, isouter=True)
                    .where(
                        TestCaseRun.run_id == run.id,
                        Defect.status != "closed",
                    )
                    .order_by(Defect.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
    report: dict[str, Any] = {
        "suite": {
            "name": suite.name if suite else SUITE_NAME,
            "description": suite.description if suite else SUITE_DESCRIPTION,
            "scenario_count": sum(category_counts.values()),
            "expected_count": 100,
            "category_counts": category_counts,
            "expected_category_counts": CATEGORY_COUNTS,
            "evidence_requirements": {
                "execution": "Playwright 真实浏览器登录/发送/等待 SSE/截图/Trace",
                "observability": "NEXUS 受控只读观测 API /qa/observability/v1",
                "retention": "原始证据文件 + 评估器版本 + 支持离线重算",
            },
        },
        "report": (
            compute_metrics_for_run(db, run) if run is not None else {
                "generated_at": datetime.now(UTC).isoformat(),
                "evaluator_version": EVALUATOR_VERSION,
                "run": None,
                "coverage": {
                    "conversation_cases": 0,
                    "status_counts": {"PASS": 0, "FAIL": 0, "BLOCKED": 0, "SKIPPED": 0, "ERROR": 0},
                    "pass_rate": None,
                    "policy": "BLOCKED / ERROR / SKIPPED 均不计入通过；各指标分母在 metrics[].rule 明确声明",
                },
                "metrics": _empty_metrics(),
                "recovery": {
                    "policy": "页面刷新恢复与 SSE 断线游标续接分别计算；BLOCKED/ERROR/SKIPPED 不计入通过",
                    "metrics": _empty_recovery_metrics(),
                },
            }
        ),
        "recent_runs": [
            {
                "id": str(item.id),
                "name": item.name,
                "status": item.status,
                "target_base_url": item.target_base_url,
                "target_sha": item.target_sha,
                "total_cases": item.total_cases,
                "passed_cases": item.passed_cases,
                "failed_cases": item.failed_cases,
                "blocked_cases": item.blocked_cases,
                "skipped_cases": item.skipped_cases,
                "error_cases": item.error_cases,
                "started_at": item.started_at.isoformat() if item.started_at else None,
                "finished_at": item.finished_at.isoformat() if item.finished_at else None,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in recent_unique
        ],
        "open_defects": [
            {
                "id": str(item.id),
                "bug_code": item.bug_code,
                "title": item.title,
                "severity": item.severity,
                "status": item.status,
                "scenario_code": item.scenario_code,
                "case_run_id": str(item.case_run_id) if item.case_run_id else None,
            }
            for item in open_defects
        ],
    }
    if run is not None:
        cases = list(
            (
                db.execute(
                    select(TestCaseRun)
                    .where(
                        TestCaseRun.run_id == run.id,
                        TestCaseRun.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"),
                    )
                    .order_by(TestCaseRun.scenario_code, TestCaseRun.created_at)
                )
            )
            .scalars()
            .all()
        )
        report["report"]["cases"] = [
            {
                "id": str(case.id),
                "scenario_code": case.scenario_code,
                "scenario_title": case.scenario_title,
                "category": case.category,
                "status": case.status,
                "failure_category": case.failure_category,
                "failure_message": case.failure_message,
                "duration_ms": case.duration_ms,
                "total_tokens": case.total_tokens,
                "trace_id": case.trace_id,
                "conversation_id": case.conversation_id,
            }
            for case in cases
        ]
    return report


def build_full_conversation_report(
    db: Session, *, pilot_run_id: str = "3338b1fd-adea-40d5-9d20-84bf99ddfd2d"
) -> dict[str, Any]:
    """汇总全部 100 个 Conversation 场景的最新执行状态、指标、恢复率、缺陷与预算。"""
    scenarios = list(
        (
            db.execute(
                select(Scenario)
                .where(Scenario.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"))
                .order_by(Scenario.scenario_code)
            )
        )
        .scalars()
        .all()
    )
    scenario_codes = [item.scenario_code for item in scenarios]
    # 取每个场景最新一次执行记录（按所属 Run 创建时间倒序）
    candidates = list(
        (
            db.execute(
                select(TestCaseRun, TestRun)
                .join(TestRun, TestRun.id == TestCaseRun.run_id)
                .where(TestCaseRun.scenario_code.in_(scenario_codes))
                .order_by(TestRun.created_at.desc(), TestCaseRun.created_at.desc())
            )
        ).all()
    )
    latest_by_code: dict[str, tuple[TestCaseRun, TestRun]] = {}
    for case, run in candidates:
        if case.scenario_code not in latest_by_code:
            latest_by_code[case.scenario_code] = (case, run)
    contexts = [_case_context(db, case) for case, _run in latest_by_code.values()]
    metrics = _compute_metrics(contexts) if contexts else _empty_metrics()
    recovery_metrics = _compute_recovery_metrics(contexts) if contexts else _empty_recovery_metrics()
    # 分类覆盖
    category_rows = []
    for category in sorted({item.category for item in scenarios}):
        codes = [item.scenario_code for item in scenarios if item.category == category]
        counts = Counter(
            str(latest_by_code[code][0].status or "未执行").upper()
            if code in latest_by_code
            else "NOT_RUN"
            for code in codes
        )
        category_rows.append(
            {
                "category": category,
                "total": len(codes),
                "PASS": counts.get("PASS", 0),
                "FAIL": counts.get("FAIL", 0),
                "BLOCKED": counts.get("BLOCKED", 0),
                "ERROR": counts.get("ERROR", 0),
                "SKIPPED": counts.get("SKIPPED", 0),
                "NOT_RUN": counts.get("NOT_RUN", 0),
                "pass_rate": round(counts.get("PASS", 0) / len(codes) * 100, 2)
                if codes
                else None,
            }
        )
    # 最新用例明细
    cases_out = []
    for scenario in scenarios:
        if scenario.scenario_code not in latest_by_code:
            cases_out.append(
                {
                    "scenario_code": scenario.scenario_code,
                    "scenario_title": scenario.title,
                    "category": scenario.category,
                    "current_scenario_version": scenario.current_version,
                    "status": "NOT_RUN",
                }
            )
            continue
        case, run = latest_by_code[scenario.scenario_code]
        artifacts = list(
            (
                db.execute(
                    select(EvidenceArtifact).where(EvidenceArtifact.case_run_id == case.id)
                )
            )
            .scalars()
            .all()
        )
        defect = db.scalar(
            select(Defect).where(Defect.case_run_id == case.id).order_by(Defect.created_at.desc())
        )
        cases_out.append(
            {
                "scenario_code": scenario.scenario_code,
                "scenario_title": scenario.title,
                "category": scenario.category,
                "case_run_id": str(case.id),
                "current_scenario_version": scenario.current_version,
                "executed_scenario_version": case.scenario_version,
                "status": case.status,
                "run_id": str(run.id),
                "run_name": run.name,
                "failure_category": case.failure_category,
                "failure_message": case.failure_message,
                "duration_ms": case.duration_ms,
                "total_tokens": case.total_tokens,
                "trace_id": case.trace_id,
                "conversation_id": case.conversation_id,
                "evidence_dir": str(
                    Path(settings_evidence_dir()) / str(run.id) / str(case.id)
                ),
                "artifact_counts": dict(Counter(item.kind for item in artifacts)),
                "defect_code": defect.bug_code if defect else None,
                "defect_status": defect.status if defect else None,
            }
        )
    # 批次与运行记录（含试点、重试和诊断运行）
    conv_runs = list(
        (
            db.execute(
                select(TestRun)
                .join(TestCaseRun, TestCaseRun.run_id == TestRun.id)
                .where(TestCaseRun.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"))
                .order_by(TestRun.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    seen_runs: set[str] = set()
    runs_out = []
    for run in conv_runs:
        if str(run.id) in seen_runs:
            continue
        seen_runs.add(str(run.id))
        run_cases = list(
            (
                db.execute(
                    select(TestCaseRun)
                    .where(
                        TestCaseRun.run_id == run.id,
                        TestCaseRun.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"),
                    )
                    .order_by(TestCaseRun.scenario_code)
                )
            )
            .scalars()
            .all()
        )
        runs_out.append(
            {
                "run_id": str(run.id),
                "name": run.name,
                "status": run.status,
                "target_base_url": run.target_base_url,
                "target_sha": run.target_sha,
                "created_at": run.created_at.isoformat() if run.created_at else None,
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                "total_cases": run.total_cases,
                "passed_cases": run.passed_cases,
                "failed_cases": run.failed_cases,
                "blocked_cases": run.blocked_cases,
                "skipped_cases": run.skipped_cases,
                "error_cases": run.error_cases,
                "total_tokens": run.total_tokens,
                "total_duration_ms": run.total_duration_ms,
                "scenario_codes": [item.scenario_code for item in run_cases],
                "scenario_details": [
                    {
                        "scenario_code": item.scenario_code,
                        "status": item.status,
                        "scenario_version": item.scenario_version,
                        "case_run_id": str(item.id),
                    }
                    for item in run_cases
                ],
                "evidence_dir": str(Path(settings_evidence_dir()) / str(run.id)),
            }
        )
    defects = list(
        (
            db.execute(
                select(Defect)
                .where(Defect.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"))
                .order_by(Defect.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    pilot_rows = list(
        (
            db.execute(
                select(TestCaseRun)
                .where(TestCaseRun.run_id == uuid.UUID(pilot_run_id))
                .order_by(TestCaseRun.scenario_code)
            )
        )
        .scalars()
        .all()
    )
    pilot_codes = sorted({row.scenario_code for row in pilot_rows if row.scenario_code})
    pilot_cases = [
        {"scenario_code": row.scenario_code, "status": row.status} for row in pilot_rows
    ]
    pilot_latest_cases = [
        item for item in cases_out if item.get("scenario_code") in set(pilot_codes)
    ]
    remaining_cases = [
        item for item in cases_out if item.get("scenario_code") not in set(pilot_codes)
    ]
    def _counts(items):
        counts = Counter(str(item.get("status") or "NOT_RUN").upper() for item in items)
        return {key: counts.get(key, 0) for key in ("PASS", "FAIL", "BLOCKED", "SKIPPED", "ERROR", "NOT_RUN") if counts.get(key, 0) or key in ("PASS", "FAIL", "BLOCKED", "SKIPPED", "ERROR")}
    from app.conversation_efficiency import compute_efficiency_metrics

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "evaluator_version": EVALUATOR_VERSION,
        "efficiency": compute_efficiency_metrics(db),
        "suite": {
            "name": SUITE_NAME,
            "description": SUITE_DESCRIPTION,
            "expected_count": 100,
            "scenario_count": len(scenarios),
        },
        "coverage": {
            "total_scenarios": len(scenarios),
            "status_counts": _counts(cases_out),
            "pass_rate": round(
                sum(1 for item in cases_out if str(item.get("status")).upper() == "PASS")
                / max(1, len(scenarios))
                * 100,
                2,
            ),
            "policy": "PASS 仅统计真实浏览器执行且有证据的 PASS；BLOCKED/ERROR/SKIPPED/NOT_RUN 不计入通过",
        },
        "pilot_vs_remaining": {
            "pilot_run_id": pilot_run_id,
            "pilot_count": len(pilot_cases),
            "pilot_status_counts": _counts(pilot_cases),
            "pilot_latest_status_counts": _counts(pilot_latest_cases),
            "remaining_count": len(remaining_cases),
            "remaining_status_counts": _counts(remaining_cases),
            "pilot_codes": pilot_codes,
        },
        "category_coverage": category_rows,
        "metrics": metrics,
        "recovery": {
            "policy": "页面刷新恢复与 SSE 断线游标续接分别计算；分子仅统计 PASS 且对应恢复证据核验通过的已判定案例；BLOCKED/ERROR/SKIPPED 排除出分母并单独列出；不得以刷新恢复替代 SSE 断线续接。",
            "metrics": recovery_metrics,
        },
        "runs": runs_out,
        "cases": cases_out,
        "defects": [
            {
                "bug_code": item.bug_code,
                "scenario_code": item.scenario_code,
                "severity": item.severity,
                "status": item.status,
                "title": item.title,
                "run_id": str(item.run_id) if item.run_id else None,
                "case_run_id": str(item.case_run_id) if item.case_run_id else None,
                "fixed_version": item.fixed_version,
                "regression_result": item.regression_result or {},
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in defects
        ],
    }


def settings_evidence_dir() -> str:
    from app.config import settings

    return str(settings.qa_evidence_dir)

