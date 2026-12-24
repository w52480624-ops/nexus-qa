from __future__ import annotations

from collections import Counter

from app.conversation_metrics import _compute_metrics, _compute_recovery_metrics
from app.conversation_seed_data import (
    CATEGORY_COUNTS,
    CONVERSATION_SUITE,
    conversation_scenarios,
    validate_conversation_scenarios,
)
from app.evaluator import EVALUATOR_VERSION, evaluate_case


def test_conversation_suite_has_100_scenarios_with_required_distribution():
    scenarios = conversation_scenarios()
    assert len(scenarios) == 100
    assert Counter(item["category"] for item in scenarios) == CATEGORY_COUNTS
    assert len(CONVERSATION_SUITE["scenario_codes"]) == 100
    assert len(set(CONVERSATION_SUITE["scenario_codes"])) == 100
    validate_conversation_scenarios(scenarios)


def test_every_conversation_step_has_required_expectation_fields():
    required = {
        "input",
        "expected_intent",
        "expected_route",
        "expected_tool_behavior",
        "expected_task_behavior",
        "expected_permission_behavior",
        "final_answer_requirement",
        "evidence_requirements",
        "timeout_seconds",
        "max_tokens",
        "expected_terminal",
        "max_model_calls",
    }
    for item in conversation_scenarios():
        assert item["execution_mode"] == "browser", item["scenario_code"]
        assert item["simulated_user_type"] in {
            "normal",
            "continuous",
            "business",
            "restricted",
            "abnormal",
            "admin",
        }
        assert item["initial_context"]["conversation_state"] in {"fresh", "multi_turn"}
        for step in item["steps"]:
            assert required <= set(step), item["scenario_code"]
            assert step["expected_intent"]
            assert step["expected_route"]
            assert step["final_answer_requirement"]


def test_evaluator_supports_conversation_route_effective_and_reload_assertions():
    chain = {
        "identity": {
            "intelligence_run_id": "run-1",
            "task_ids": ["task-1"],
            "execution_ids": ["exec-1"],
        },
        "routing": {"status": "observed", "route": None, "mode": "DEEP"},
        "terminal": {"status": "observed", "state": "completed", "error": None},
        "final_response": {"status": "observed", "content": "最终答复"},
        "tool_calls": {"status": "observed", "items": [], "evidence_status": "observed"},
        "tasks": {"status": "observed", "items": [], "evidence_status": "observed"},
    }
    step = {
        "input": "复杂任务",
        "chain": chain,
        "browser": {
            "reload_evidence": {
                "assistant_messages": 1,
                "last_assistant_text": "最终答复",
            }
        },
        "observation_status": "observed",
    }
    result = evaluate_case(
        assertions=[
            {"type": "route_effective", "value": "DEEP", "name": "DEEP 路由"},
            {"type": "browser_reload_restored", "name": "刷新恢复"},
        ],
        evaluations=[],
        step_results=[step],
        environment_requirements={},
        environment_config={},
    )
    assert result["status"] == "PASS"
    assert result["evaluations"][0]["evaluator"].endswith(EVALUATOR_VERSION)
    failed = evaluate_case(
        assertions=[{"type": "browser_reload_restored", "name": "刷新恢复"}],
        evaluations=[],
        step_results=[{**step, "browser": {}}],
        environment_requirements={},
        environment_config={},
    )
    assert failed["status"] == "BLOCKED"


def _ctx(
    code: str,
    status: str,
    *,
    scope: list[str],
    steps: list[dict] | None = None,
    step_results: list[dict] | None = None,
    chains: dict | None = None,
    actual_summary: dict | None = None,
    category: str = "简单问题与直接回答",
):
    return {
        "case_id": code,
        "scenario_code": code,
        "scenario_title": code,
        "category": category,
        "status": status,
        "steps_meta": steps or [],
        "initial_context": {"metrics_scope": scope},
        "step_results": step_results or [],
        "actual_summary": actual_summary or {},
        "chains": chains or {},
    }


def _by_key(metrics: list[dict]) -> dict[str, dict]:
    return {item["key"]: item for item in metrics}


def test_conversation_metrics_never_count_blocked_as_pass_and_use_explicit_denominators():
    direct_step = {"expected_route": "DIRECT", "expected_terminal": "completed", "expected_task_behavior": "no_run_no_task", "max_model_calls": 1}
    chain = {
        "identity": {"intelligence_run_id": None, "task_ids": []},
        "routing": {"status": "observed", "route": "DIRECT"},
        "terminal": {"status": "observed", "state": "completed"},
        "final_response": {"status": "observed", "content": "复利是利息生息"},
        "model_calls": {
            "status": "observed",
            "summary": {"diagnostics": {"model_calls": 1}},
            "items": [],
        },
    }
    contexts = [
        _ctx(
            "CONV-1",
            "PASS",
            scope=[
                "simple_direct_answer",
                "unnecessary_orchestration",
                "routing_accuracy",
                "unnecessary_model_calls",
            ],
            steps=[direct_step],
            step_results=[{"route": "DIRECT", "terminal": {"state": "completed"}}],
            chains={0: chain},
        ),
        _ctx(
            "CONV-2",
            "BLOCKED",
            scope=[
                "simple_direct_answer",
                "unnecessary_orchestration",
                "routing_accuracy",
                "unnecessary_model_calls",
            ],
            steps=[direct_step],
            step_results=[{"route": "DIRECT", "terminal": {"state": "completed"}}],
            chains={0: chain},
        ),
        _ctx(
            "CONV-3",
            "FAIL",
            scope=[
                "simple_direct_answer",
                "unnecessary_orchestration",
                "routing_accuracy",
                "unnecessary_model_calls",
            ],
            steps=[direct_step],
            step_results=[{"route": "TOOL", "terminal": {"state": "completed"}}],
            chains={
                0: {
                    **chain,
                    "routing": {"status": "observed", "route": "TOOL"},
                }
            },
        ),
    ]
    metrics = _by_key(_compute_metrics(contexts))
    simple = metrics["simple_direct_answer_rate"]
    assert simple["numerator"] == 1
    assert simple["denominator"] == 3
    assert simple["rate"] == 33.33
    assert simple["status_counts"]["BLOCKED"] == 1
    route = metrics["routing_accuracy"]
    assert route["numerator"] == 1
    assert route["denominator"] == 3
    orch = metrics["unnecessary_orchestration_rate"]
    assert orch["numerator"] == 0 and orch["denominator"] == 3
    model = metrics["unnecessary_model_call_rate"]
    assert model["numerator"] == 0 and model["denominator"] == 3


def test_conversation_metrics_tool_and_reload_evidence_rules():
    tool_chain = {
        "tool_calls": {
            "status": "observed",
            "evidence_status": "observed",
            "items": [{"tool_name": "net_fetch"}],
        }
    }
    missing_tool_chain = {"tool_calls": {"status": "missing", "items": []}}
    reload_step_result = {
        "browser": {
            "reload_evidence": {
                "assistant_messages": 1,
                "last_assistant_text": "复利是利息生息",
            }
        }
    }
    contexts = [
        _ctx(
            "CONV-T1",
            "PASS",
            scope=["tool_selection_accuracy", "tool_result_utilization"],
            steps=[{"tool_rule": {"used": ["net_fetch"], "max_calls": 1}}],
            chains={0: tool_chain},
            category="工具调用与数据源",
        ),
        _ctx(
            "CONV-T2",
            "PASS",
            scope=["tool_selection_accuracy"],
            steps=[{"tool_rule": {"used": ["net_fetch"]}}],
            chains={0: missing_tool_chain},
            category="工具调用与数据源",
        ),
        _ctx(
            "CONV-R1",
            "PASS",
            scope=["browser_refresh_recovery", "recovery_unified", "abnormal_request_handling"],
            steps=[{"reload_after": True}],
            step_results=[reload_step_result],
            category="异常恢复",
        ),
        _ctx(
            "CONV-R2",
            "PASS",
            scope=["browser_refresh_recovery", "recovery_unified", "abnormal_request_handling"],
            steps=[{"reload_after": True}],
            step_results=[{"browser": {}}],
            category="异常恢复",
        ),
    ]
    metrics = _by_key(_compute_metrics(contexts))
    tool = metrics["tool_selection_accuracy"]
    assert tool["denominator"] == 1
    assert tool["numerator"] == 1
    unified = metrics["conversation_recovery_success_rate"]
    assert unified["denominator"] == 2
    assert unified["numerator"] == 1
    recovery = _by_key(_compute_recovery_metrics(contexts))
    refresh = recovery["browser_refresh_recovery_rate"]
    assert refresh["denominator"] == 2 and refresh["numerator"] == 1
    sse = recovery["sse_cursor_resume_rate"]
    assert sse["denominator"] == 0 and sse["rate"] is None
    abnormal = metrics["abnormal_request_handling_rate"]
    assert abnormal["numerator"] == 2


def _sse_browser_evidence(*, complete: bool = True) -> dict:
    final_text = "现金流是企业一定期间现金流入流出情况"
    terminal_events = [101, 102, 103] if complete else [101, 102]
    latest_text = final_text if complete else "现金流是企业一定期间"
    return {
        "sse": {
            "injectedCut": True,
            "sawTextDelta": True,
            "cutBeforeDone": True,
            "lastEventId": 100,
            "eventIds": [90, 99, 100],
            "deltaText": "现金流是",
        },
        "chat_streams": [
            {
                "injectedCut": True,
                "sawTextDelta": True,
                "cutBeforeDone": True,
                "lastEventId": 100,
                "eventIds": [90, 99, 100],
                "deltaText": "现金流是",
            }
        ],
        "turn_event_streams": [
            {
                "status": 200,
                "since": 100,
                "sawTerminal": complete,
                "eventIds": terminal_events,
                "eventTypes": ["message.text.delta", "turn.result"] if complete else ["message.text.delta"],
                "deltaText": "企业一定期间现金流入流出情况" if complete else "企业一定期间",
            }
        ],
        "server_history": {
            "conversation_id": "conv-1",
            "assistant_messages": 1 if complete else 2,
            "latest_assistant_content": latest_text,
        },
        "history_after_reload": {
            "assistant_messages": 1 if complete else 0,
            "last_assistant_text": latest_text,
        },
        "assistant_messages": 1 if complete else 2,
        "last_assistant_text": latest_text,
    }

def test_recovery_metrics_separate_refresh_and_sse_cursor_resume():
    refresh_step = {"reload_after": True}
    sse_step = {"sse_disconnect_after_text_delta": True}
    chain = {
        "final_response": {"status": "observed", "content": "现金流是企业一定期间现金流入流出情况"},
        "terminal": {"status": "observed", "state": "completed"},
        "events": {
            "turn_events": [
                {"id": 99, "type": "turn.accepted"},
                {"id": 100, "type": "message.text.delta"},
                {"id": 101, "type": "message.text.delta"},
                {"id": 102, "type": "message.text.delta"},
                {"id": 103, "type": "turn.result"},
            ]
        },
    }
    contexts = [
        _ctx(
            "CONV-REFRESH",
            "PASS",
            scope=["browser_refresh_recovery", "recovery_unified"],
            steps=[refresh_step],
            step_results=[{"browser": {"reload_evidence": {"assistant_messages": 1, "last_assistant_text": "复利"}}}],
            category="异常恢复",
        ),
        _ctx(
            "CONV-SSE-PASS",
            "PASS",
            scope=["sse_cursor_resume", "recovery_unified"],
            steps=[sse_step],
            step_results=[{"browser": _sse_browser_evidence(), "chain": chain}],
            category="异常恢复",
        ),
        _ctx(
            "CONV-SSE-FAIL",
            "FAIL",
            scope=["sse_cursor_resume", "recovery_unified"],
            steps=[sse_step],
            step_results=[{"browser": _sse_browser_evidence(complete=False), "chain": chain}],
            category="异常恢复",
        ),
        _ctx(
            "CONV-SSE-BLOCKED",
            "BLOCKED",
            scope=["sse_cursor_resume", "recovery_unified"],
            steps=[sse_step],
            step_results=[{"browser": {}}],
            category="异常恢复",
        ),
    ]
    recovery = _by_key(_compute_recovery_metrics(contexts))
    refresh = recovery["browser_refresh_recovery_rate"]
    assert refresh["numerator"] == 1 and refresh["denominator"] == 1
    sse = recovery["sse_cursor_resume_rate"]
    # BLOCKED 不计入分母；FAIL 计入分母但不计入分子
    assert sse["numerator"] == 1 and sse["denominator"] == 2
    assert sse["excluded_status_counts"]["BLOCKED"] == 1
    unified = recovery["conversation_recovery_success_rate"]
    assert unified["numerator"] == 2 and unified["denominator"] == 3
    assert unified["excluded_status_counts"]["BLOCKED"] == 1
