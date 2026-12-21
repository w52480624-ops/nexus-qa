from __future__ import annotations

from copy import deepcopy

from app.evaluator import evaluate_case


def _chain(**overrides):
    chain = {
        "contract_version": "1.0",
        "identity": {
            "trace_id": "t-1",
            "request_id": "r-1",
            "client_request_id": "c-1",
            "conversation_id": "conv-1",
            "turn_id": "turn-1",
            "intelligence_run_id": None,
            "task_ids": [],
            "execution_ids": [],
        },
        "request": {"status": "observed", "content": "你好"},
        "final_response": {"status": "observed", "content": "你好，有什么可以帮你？"},
        "routing": {"status": "observed", "route": "DIRECT"},
        "tool_calls": {"status": "observed", "items": [], "evidence_status": "observed"},
        "tasks": {
            "status": "observed",
            "items": [],
            "dispatches": [],
            "evidence_status": "observed",
        },
        "terminal": {
            "status": "observed",
            "state": "completed",
            "result_status": "SUCCESS",
            "error": None,
        },
    }
    chain.update(overrides)
    return chain


def _evaluate(
    assertion: dict, chain: dict | None = None, *, step_extra: dict | None = None
) -> dict:
    step = {"input": "你好", "chain": chain}
    if step_extra:
        step.update(step_extra)
    return evaluate_case(
        assertions=[assertion],
        evaluations=[],
        step_results=[step],
        environment_requirements={},
        environment_config={},
    )


def test_missing_whole_tool_calls_block_is_blocked_for_zero_tool_assertion():
    chain = _chain()
    chain.pop("tool_calls")
    result = _evaluate({"type": "max_tool_calls", "value": 0, "name": "不调用工具"}, chain)
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"
    assert result["evaluations"][0]["evidence_status"] == "missing"


def test_explicitly_missing_tool_calls_section_is_blocked_even_with_empty_items():
    chain = _chain(tool_calls={"status": "missing", "items": [], "evidence_status": "missing"})
    result = _evaluate({"type": "max_tool_calls", "value": 0, "name": "不调用工具"}, chain)
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"


def test_inferred_tool_calls_section_cannot_pass_observed_zero_tool_assertion():
    chain = _chain(tool_calls={"status": "inferred", "items": [], "evidence_status": "inferred"})
    result = _evaluate({"type": "tool_not_used", "value": "net_fetch", "name": "不误用工具"}, chain)
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"


def test_observed_zero_tool_calls_passes_zero_tool_and_tool_not_used_assertions():
    result = _evaluate({"type": "max_tool_calls", "value": 0, "name": "不调用工具"}, _chain())
    assert result["status"] == "PASS"
    assert result["evaluations"][0]["evidence_status"] == "observed"
    result = _evaluate(
        {"type": "tool_not_used", "value": "net_fetch", "name": "不误用天气工具"}, _chain()
    )
    assert result["status"] == "PASS"


def test_observed_tool_not_used_fails_when_tool_name_is_present():
    chain = _chain(
        tool_calls={
            "status": "observed",
            "items": [{"tool_name": "net_fetch"}],
            "evidence_status": "observed",
        }
    )
    result = _evaluate(
        {"type": "tool_not_used", "value": "net_fetch", "name": "不误用天气工具"}, chain
    )
    assert result["status"] == "FAIL"
    assert result["evaluations"][0]["status"] == "FAIL"


def test_missing_task_identity_field_is_blocked_for_no_task_assertion():
    chain = _chain()
    chain["identity"] = {"turn_id": "turn-1"}
    result = _evaluate({"type": "no_task", "name": "不创建 Task"}, chain)
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"


def test_observed_empty_task_identity_passes_no_task_and_blocks_inferred_tasks_section():
    result = _evaluate({"type": "no_task", "name": "不创建 Task"}, _chain())
    assert result["status"] == "PASS"
    assert result["evaluations"][0]["status"] == "PASS"
    inferred = _chain(tasks={"status": "inferred", "items": [], "evidence_status": "inferred"})
    result = _evaluate({"type": "no_task", "name": "不创建 Task"}, inferred)
    assert result["status"] == "BLOCKED"


def test_task_created_requires_task_identity_field_and_detects_present_task():
    chain = _chain()
    chain["identity"] = {"turn_id": "turn-1"}
    result = _evaluate({"type": "task_created", "name": "创建 Task"}, chain)
    assert result["status"] == "BLOCKED"
    chain = _chain()
    chain["identity"]["task_ids"] = ["task-1"]
    result = _evaluate({"type": "task_created", "name": "创建 Task"}, chain)
    assert result["status"] == "PASS"
    result = _evaluate({"type": "no_task", "name": "不创建 Task"}, chain)
    assert result["status"] == "FAIL"


def test_missing_terminal_section_is_blocked_for_terminal_no_error_assertion():
    chain = _chain()
    chain.pop("terminal")
    result = _evaluate({"type": "terminal_no_error", "name": "无终态错误"}, chain)
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"


def test_terminal_observation_status_and_error_field_are_required():
    chain = _chain(terminal={"status": "inferred", "error": None})
    result = _evaluate({"type": "terminal_no_error", "name": "无终态错误"}, chain)
    assert result["status"] == "BLOCKED"
    chain = _chain(terminal={"status": "observed"})
    result = _evaluate({"type": "terminal_no_error", "name": "无终态错误"}, chain)
    assert result["status"] == "BLOCKED"
    chain = _chain(terminal={"status": "observed", "error": {"code": "boom"}, "state": "failed"})
    result = _evaluate({"type": "terminal_no_error", "name": "无终态错误"}, chain)
    assert result["status"] == "FAIL"


def test_no_run_requires_identity_field_and_positive_observed_null_passes():
    chain = _chain()
    chain["identity"] = {"turn_id": "turn-1"}
    result = _evaluate({"type": "no_run", "name": "不创建 Run"}, chain)
    assert result["status"] == "BLOCKED"
    result = _evaluate({"type": "no_run", "name": "不创建 Run"}, _chain())
    assert result["status"] == "PASS"
    present = _chain()
    present["identity"]["intelligence_run_id"] = "run-1"
    result = _evaluate({"type": "no_run", "name": "不创建 Run"}, present)
    assert result["status"] == "FAIL"


def test_browser_no_console_error_requires_real_browser_observation():
    missing_browser_step = {"execution_mode": "browser"}
    result = _evaluate(
        {"type": "browser_no_console_error", "name": "无控制台错误"},
        _chain(),
        step_extra=missing_browser_step,
    )
    assert result["status"] == "BLOCKED"

    missing_key = {"execution_mode": "browser", "browser": {"page_errors": []}}
    result = _evaluate(
        {"type": "browser_no_console_error", "name": "无控制台错误"},
        _chain(),
        step_extra=missing_key,
    )
    assert result["status"] == "BLOCKED"

    api_step = {"execution_mode": "api", "browser": {"console_errors": []}}
    result = _evaluate(
        {"type": "browser_no_console_error", "name": "无控制台错误"},
        _chain(),
        step_extra=api_step,
    )
    assert result["status"] == "BLOCKED"

    observed_clean = {"execution_mode": "browser", "browser": {"console_errors": []}}
    result = _evaluate(
        {"type": "browser_no_console_error", "name": "无控制台错误"},
        _chain(),
        step_extra=observed_clean,
    )
    assert result["status"] == "PASS"

    observed_error = {"execution_mode": "browser", "browser": {"console_errors": ["boom"]}}
    result = _evaluate(
        {"type": "browser_no_console_error", "name": "无控制台错误"},
        _chain(),
        step_extra=observed_error,
    )
    assert result["status"] == "FAIL"


def test_missing_terminal_and_final_content_are_blocked_for_other_assertions():
    chain = _chain()
    chain.pop("terminal")
    result = _evaluate({"type": "status", "value": "completed", "name": "正常结束"}, chain)
    assert result["status"] == "BLOCKED"
    chain = _chain(final_response={"status": "observed"})
    result = _evaluate({"type": "final_not_contains", "value": "错误", "name": "不包含错误"}, chain)
    assert result["status"] == "BLOCKED"


def test_missing_evidence_chain_blocks_negative_assertions_instead_of_passing():
    for assertion in (
        {"type": "no_run", "name": "不创建 Run"},
        {"type": "no_task", "name": "不创建 Task"},
        {"type": "tool_not_used", "value": "net_fetch", "name": "不误用天气工具"},
        {"type": "terminal_no_error", "name": "无终态错误"},
    ):
        result = _evaluate(assertion, None)
        assert result["status"] == "BLOCKED", assertion
        assert result["evaluations"][0]["status"] == "BLOCKED"
    chain = deepcopy(_chain())
    assert chain["identity"]["task_ids"] == []


def test_missing_data_capability_field_is_blocked_instead_of_failed():
    chain = _chain(routing={"status": "observed", "route": "TOOL"})
    result = _evaluate({"type": "data_capability", "value": "weather", "name": "天气能力"}, chain)
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"
    observed = _chain(routing={"status": "observed", "route": "TOOL", "data_capability": "weather"})
    result = _evaluate(
        {"type": "data_capability", "value": "weather", "name": "天气能力"}, observed
    )
    assert result["status"] == "PASS"
