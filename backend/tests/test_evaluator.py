from __future__ import annotations

from app.evaluator import evaluate_case

CHAIN = {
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
    "request": {"content": "什么是复利？", "status": "observed"},
    "final_response": {
        "status": "observed",
        "content": "复利就是利息也生息。",
        "prompt_tokens": 10,
        "completion_tokens": 12,
    },
    "routing": {"route": "DIRECT", "status": "observed"},
    "tool_calls": {"status": "observed", "items": []},
    "terminal": {
        "status": "observed",
        "state": "completed",
        "result_status": "SUCCESS",
        "error": None,
    },
}


def _step(chain: dict | None = CHAIN) -> dict:
    return {
        "input": "什么是复利？",
        "chain": chain,
        "browser": {"console_errors": []},
        "observation_status": "observed" if chain else "missing",
    }


def _run(
    assertions: list[dict], steps: list[dict] | None = None, env_req=None, env_cfg=None
) -> dict:
    return evaluate_case(
        assertions=assertions,
        evaluations=[],
        step_results=[_step()] if steps is None else steps,
        environment_requirements=env_req or {},
        environment_config=env_cfg or {},
    )


def test_direct_answer_passes_all_deterministic_checks():
    result = _run(
        [
            {"type": "no_run", "name": "不创建 Run"},
            {"type": "no_task", "name": "不创建 Task"},
            {"type": "route", "value": "DIRECT", "name": "DIRECT 路由"},
            {"type": "max_tool_calls", "value": 0, "name": "不调用工具"},
            {"type": "final_contains", "value": "复利", "name": "答复包含复利"},
            {"type": "status", "value": "completed", "name": "正常结束"},
        ]
    )
    assert result["status"] == "PASS"
    assert all(item["status"] == "PASS" for item in result["evaluations"])


def test_wrong_route_fails_with_routing_category():
    result = _run([{"type": "route", "value": "DEEP", "name": "应为 DEEP"}])
    assert result["status"] == "FAIL"
    assert result["failure_category"] == "routing_error"
    assert result["evaluations"][0]["status"] == "FAIL"


def test_blocked_environment_is_never_pass():
    result = _run(
        [{"type": "status", "value": "completed"}],
        env_req={"fault_injection": True},
        env_cfg={"fault_injection": False},
    )
    assert result["status"] == "BLOCKED"
    assert result["summary"]["passed"] == 0
    assert result["summary"]["blocked"] == 1


def test_missing_observation_blocks_instead_of_passing():
    result = _run(
        [{"type": "final_contains", "value": "复利"}], steps=[{"input": "x", "chain": None}]
    )
    assert result["status"] == "BLOCKED"
    assert result["evaluations"][0]["status"] == "BLOCKED"


def test_step_specific_assertions_and_tool_checks():
    step_chain = {
        **CHAIN,
        "tool_calls": {"status": "observed", "items": [{"tool_name": "shell_exec"}]},
        "terminal": {
            "status": "observed",
            "state": "completed",
            "result_status": "SUCCESS",
            "error": None,
        },
    }
    steps = [_step(), {**_step(step_chain), "input": "第二步"}]
    result = _run(
        [
            {"type": "status", "step": 0, "value": "completed", "name": "首步完成"},
            {"type": "tool_used", "step": 1, "value": "shell_exec", "name": "使用工具"},
            {"type": "max_tool_calls", "step": 1, "value": 1, "name": "工具次数上限"},
        ],
        steps=steps,
    )
    assert result["status"] == "PASS"


def test_console_error_is_failure():
    step = _step()
    step["browser"]["console_errors"] = ["Uncaught TypeError"]
    result = _run([{"type": "browser_no_console_error", "name": "无控制台错误"}], steps=[step])
    assert result["status"] == "FAIL"
    assert result["failure_category"] == "browser_error"


def test_numeric_final_contains_ignores_thousands_separator():
    chain = {
        **CHAIN,
        "final_response": {
            "status": "observed",
            "content": "123 × 456 = **56,088**",
        },
    }
    result = _run(
        [{"type": "final_contains", "value": "56088", "name": "结果正确"}],
        steps=[_step(chain)],
    )
    assert result["status"] == "PASS"


def test_tool_call_count_dedupes_steps_and_invocation_ledger():
    items = [
        {
            "source": "task_steps",
            "execution_id": "exec-1",
            "task_id": "task-1",
            "seq": 1,
            "tool_name": "system_now",
        },
        {
            "source": "tool_invocations",
            "execution_id": "exec-1",
            "step_seq": 1,
            "tool_name": "system_now",
        },
        {
            "source": "task_steps",
            "execution_id": "exec-1",
            "task_id": "task-1",
            "seq": 2,
            "tool_name": "system_calc",
        },
        {
            "source": "tool_invocations",
            "execution_id": "exec-1",
            "step_seq": 2,
            "tool_name": "system_calc",
        },
        {
            "source": "tool_invocations",
            "execution_id": None,
            "step_seq": None,
            "tool_name": "system_calc",
        },
    ]
    chain = {**CHAIN, "tool_calls": {"status": "observed", "items": items}}
    result = _run(
        [{"type": "max_tool_calls", "value": 3, "name": "工具次数上限"}],
        steps=[_step(chain)],
    )
    assert result["status"] == "PASS"
    assert result["evaluations"][0]["actual"] == 3
