from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

EVALUATOR_VERSION = "1.1-conversation-20261224"
EVALUATOR = f"rules@{EVALUATOR_VERSION}"

def _dig(obj: Any, *path: str, default: Any = None) -> Any:
    cur = obj
    for key in path:
        if isinstance(cur, dict) and key in cur:
            cur = cur[key]
        else:
            return default
    return cur


def _step_result(
    step_results: list[dict[str, Any]], assertion: dict[str, Any]
) -> dict[str, Any] | None:
    if not step_results:
        return None
    step = assertion.get("step", -1)
    if step == "all":
        return None
    try:
        index = int(step)
    except (TypeError, ValueError):
        index = -1
    if -len(step_results) <= index < len(step_results):
        return step_results[index]
    return None


def _chain(step_result: dict[str, Any] | None) -> dict[str, Any] | None:
    if not step_result:
        return None
    chain = step_result.get("chain")
    if isinstance(chain, dict):
        return chain
    return None


def _observation_missing(reason: str, category: str = "observation_missing") -> tuple:
    return None, category, reason


def _section_observed(
    chain: dict[str, Any] | None, section: str, label: str
) -> tuple[dict[str, Any] | None, str | None]:
    if chain is None:
        return None, "NEXUS QA 观测链路不可用"
    block = chain.get(section)
    if not isinstance(block, dict):
        return None, f"{label}区块缺失，无法确认观测结果"
    status = block.get("status")
    if status == "inferred":
        return None, f"{label}仅为 inferred 推断，不能作为 observed 断言依据"
    if status == "missing":
        return None, f"{label}观测标记为 missing，无法确认结果"
    if status != "observed":
        return None, f"{label}观测状态不可确认（{status or '缺失'}）"
    evidence_status = block.get("evidence_status")
    if evidence_status is not None and evidence_status != "observed":
        if evidence_status == "inferred":
            return None, f"{label}证据状态为 inferred，不能作为 observed 断言依据"
        return None, f"{label}证据状态为 {evidence_status}，无法确认结果"
    return block, None


def _identity_value(chain: dict[str, Any] | None, key: str, label: str) -> tuple[Any, str | None]:
    if chain is None:
        return None, "NEXUS QA 观测链路不可用"
    identity = chain.get("identity")
    if not isinstance(identity, dict):
        return None, f"{label} identity 区块缺失，无法确认是否为零结果"
    if key not in identity:
        return None, f"identity.{key} 字段缺失，无法确认{label}"
    value = identity[key]
    if key in {"task_ids", "execution_ids"} and not isinstance(value, list):
        return None, f"identity.{key} 不是列表，无法确认{label}"
    if key == "intelligence_run_id" and value is not None and not isinstance(value, str):
        return None, f"identity.{key} 类型异常，无法确认{label}"
    return value, None


def _tasks_section_conflict(chain: dict[str, Any] | None, label: str) -> str | None:
    """identity 已表达零结果时，若相邻 tasks 区块明确 missing/inferred 仍需阻断。"""
    if not isinstance(chain, dict) or "tasks" not in chain:
        return None
    block = chain.get("tasks")
    if not isinstance(block, dict):
        return f"tasks 区块异常，无法确认{label}"
    status = block.get("status")
    if status == "inferred":
        return "tasks 仅为 inferred 推断，不能作为 observed 断言依据"
    if status == "missing":
        return f"tasks 观测标记为 missing，无法确认{label}"
    if status != "observed":
        return f"tasks 观测状态不可确认（{status or '缺失'}），无法确认{label}"
    evidence_status = block.get("evidence_status")
    if evidence_status is not None and evidence_status != "observed":
        return f"tasks 证据状态为 {evidence_status}，无法确认{label}"
    return None


def _tool_items(chain: dict[str, Any] | None) -> tuple[list[dict[str, Any]] | None, str | None]:
    block, reason = _section_observed(chain, "tool_calls", "工具调用")
    if reason:
        return None, reason
    assert block is not None
    if "items" not in block or not isinstance(block["items"], list):
        return None, "tool_calls.items 字段缺失或不是列表，无法确认工具调用结果"
    return block["items"], None


def _actual_for_assertion(
    assertion: dict[str, Any], step_result: dict[str, Any] | None
) -> tuple[Any, str | None, str | None]:
    """返回 (actual, failure_category, missing_reason)。"""
    chain = _chain(step_result)
    atype = str(assertion.get("type") or "")
    if atype == "browser_reload_restored":
        if not step_result:
            return _observation_missing("步骤结果缺失，无法确认页面刷新恢复结果")
        browser = step_result.get("browser")
        if not isinstance(browser, dict):
            return _observation_missing("浏览器证据区块缺失，无法确认页面刷新恢复")
        evidence = browser.get("reload_evidence")
        if not isinstance(evidence, dict):
            return _observation_missing("页面刷新恢复证据缺失，无法确认历史答复恢复")
        return evidence, "browser_error", None
    if atype == "browser_no_console_error":
        if not step_result:
            return _observation_missing("步骤结果缺失，无法确认浏览器控制台证据")
        mode = str(step_result.get("execution_mode") or "")
        if mode == "api":
            return _observation_missing("API 模式未采集浏览器控制台证据")
        browser = step_result.get("browser")
        if not isinstance(browser, dict):
            return _observation_missing("浏览器证据区块缺失，无法确认控制台错误")
        if "console_errors" not in browser or not isinstance(browser["console_errors"], list):
            return _observation_missing("browser.console_errors 字段缺失，无法确认控制台错误")
        return browser["console_errors"], "browser_error", None
    if atype in {
        "final_contains",
        "final_not_contains",
        "final_regex",
        "final_non_empty",
        "final_min_length",
    }:
        block, reason = _section_observed(chain, "final_response", "最终回答")
        if reason:
            return _observation_missing(reason)
        assert block is not None
        if "content" not in block or not isinstance(block["content"], str):
            return _observation_missing("final_response.content 字段缺失，无法确认最终回答")
        return block["content"], None, None
    if atype == "request_contains":
        block, reason = _section_observed(chain, "request", "用户请求")
        if reason:
            return _observation_missing(reason)
        assert block is not None
        if "content" not in block or not isinstance(block["content"], str):
            return _observation_missing("request.content 字段缺失，无法确认请求文本")
        return block["content"], "observation_missing", None
    if atype in {"route", "route_in", "route_not_in", "route_effective"}:
        block, reason = _section_observed(chain, "routing", "路由")
        if reason:
            return _observation_missing(reason)
        assert block is not None
        if atype == "route_effective":
            diagnostics = block.get("diagnostics")
            value = block.get("route") or block.get("mode")
            if not value and isinstance(diagnostics, dict):
                value = diagnostics.get("route")
            if not value:
                return _observation_missing("有效路由（route/mode）不可观测")
            return value, "routing_error", None
        if "route" not in block or not block.get("route"):
            return _observation_missing("路由结果不可观测")
        return block["route"], "routing_error", None
    if atype in {"data_capability", "data_capability_in"}:
        block, reason = _section_observed(chain, "routing", "路由")
        if reason:
            return _observation_missing(reason)
        assert block is not None
        diagnostics = block.get("diagnostics")
        if "data_capability" in block:
            return block.get("data_capability"), "routing_error", None
        if isinstance(diagnostics, dict) and "data_capability" in diagnostics:
            return diagnostics.get("data_capability"), "routing_error", None
        return _observation_missing("routing.data_capability 字段缺失，无法确认数据能力")
    if atype in {"no_run", "run_created"}:
        run_id, reason = _identity_value(chain, "intelligence_run_id", " Run 状态")
        if reason:
            return _observation_missing(reason)
        if run_id is None:
            conflict = _tasks_section_conflict(chain, " Run 状态")
            if conflict:
                return _observation_missing(conflict)
        return bool(run_id), "routing_error", None
    if atype in {"no_task", "task_created"}:
        task_ids, reason = _identity_value(chain, "task_ids", " Task 状态")
        if reason:
            return _observation_missing(reason)
        if not task_ids:
            conflict = _tasks_section_conflict(chain, " Task 状态")
            if conflict:
                return _observation_missing(conflict)
        return bool(task_ids), "task_error", None
    if atype in {"max_tool_calls", "min_tool_calls", "tool_call_count"}:
        items, reason = _tool_items(chain)
        if reason:
            return _observation_missing(reason)
        return len(items or []), "tool_error", None
    if atype in {"tool_used", "tool_not_used", "tool_used_prefix"}:
        items, reason = _tool_items(chain)
        if reason:
            return _observation_missing(reason)
        names = [str(item.get("tool_name")) for item in (items or []) if item.get("tool_name")]
        return names, "tool_error", None
    if atype in {
        "status",
        "status_in",
        "result_status",
        "result_status_in",
        "error_code",
        "error_code_in",
    }:
        block, reason = _section_observed(chain, "terminal", "终态")
        if reason:
            return _observation_missing(reason)
        assert block is not None
        if atype.startswith("status"):
            if "state" not in block or block.get("state") is None:
                return _observation_missing("terminal.state 字段缺失，无法确认终态")
            return block.get("state"), "terminal_error", None
        if atype.startswith("result_status"):
            if "result_status" not in block or block.get("result_status") is None:
                return _observation_missing("terminal.result_status 字段缺失，无法确认终态结果")
            return block.get("result_status"), "terminal_error", None
        if "error" not in block:
            return _observation_missing("terminal.error 字段缺失，无法确认错误码")
        error = block.get("error")
        if error is None:
            return None, "terminal_error", None
        if not isinstance(error, dict):
            return _observation_missing("terminal.error 结构异常，无法确认错误码")
        if "code" not in error:
            return _observation_missing("terminal.error.code 字段缺失，无法确认错误码")
        return error.get("code"), "terminal_error", None
    if atype == "terminal_no_error":
        block, reason = _section_observed(chain, "terminal", "终态")
        if reason:
            return _observation_missing(reason)
        assert block is not None
        if "error" not in block:
            return _observation_missing("terminal.error 字段缺失，无法确认是否存在终态错误")
        return block.get("error"), "terminal_error", None
    if atype == "max_steps":
        if not step_result or not isinstance(step_result.get("steps"), list):
            return _observation_missing("步骤列表字段缺失，无法确认步骤数")
        return len(step_result["steps"]), "evaluation_error", None
    return None, "evaluation_error", f"未知断言类型: {atype}"


def check_assertion(
    assertion: dict[str, Any], step_results: list[dict[str, Any]]
) -> dict[str, Any]:
    atype = str(assertion.get("type") or "")
    name = str(assertion.get("name") or atype)
    expected = assertion.get("value")
    if "values" in assertion:
        expected = assertion.get("values")
    if expected is None and atype in {"no_run", "no_task"}:
        expected = False
    elif expected is None and atype == "browser_reload_restored":
        expected = True
    elif expected is None and atype in {"run_created", "task_created"}:
        expected = True
    if assertion.get("step") == "all":
        evaluations = []
        for idx, _step in enumerate(step_results):
            single = dict(assertion)
            single["step"] = idx
            evaluations.append(check_assertion(single, step_results))
        statuses = {item["status"] for item in evaluations}
        if "fail" in statuses:
            return {
                "check_type": "deterministic",
                "name": name,
                "status": "fail",
                "expected": expected,
                "actual": [item.get("actual") for item in evaluations],
                "message": "至少一个步骤未通过",
                "evaluator": EVALUATOR,
                "evidence_status": "observed",
            }
        if "blocked" in statuses:
            return {
                "check_type": "deterministic",
                "name": name,
                "status": "blocked",
                "expected": expected,
                "actual": [item.get("actual") for item in evaluations],
                "message": "至少一个步骤缺少可观测证据",
                "evaluator": EVALUATOR,
                "evidence_status": "missing",
            }
        return {
            "check_type": "deterministic",
            "name": name,
            "status": "pass",
            "expected": expected,
            "actual": [item.get("actual") for item in evaluations],
            "message": "全部步骤通过",
            "evaluator": EVALUATOR,
            "evidence_status": "observed",
        }
    step = _step_result(step_results, assertion)
    actual, category, missing = _actual_for_assertion(assertion, step)
    if missing and actual is None:
        return {
            "check_type": "deterministic",
            "name": name,
            "status": "blocked",
            "expected": expected,
            "actual": None,
            "message": missing,
            "failure_category": category or "observation_missing",
            "evaluator": EVALUATOR,
            "evidence_status": "missing",
        }
    passed = False
    if atype in {
        "route",
        "route_effective",
        "data_capability",
        "status",
        "result_status",
        "error_code",
    }:
        passed = actual == expected
    elif atype in {
        "route_in",
        "data_capability_in",
        "status_in",
        "result_status_in",
        "error_code_in",
    }:
        passed = actual in (expected or [])
    elif atype == "route_not_in":
        passed = actual not in (expected or [])
    elif atype in {"no_run", "no_task"}:
        passed = actual is False
    elif atype in {"run_created", "task_created"}:
        passed = actual is True
    elif atype == "max_tool_calls":
        passed = actual <= int(expected)
    elif atype in {"min_tool_calls", "tool_call_count"}:
        passed = actual >= int(expected)
    elif atype == "tool_used":
        passed = str(expected) in actual
    elif atype == "tool_not_used":
        passed = str(expected) not in actual
    elif atype == "tool_used_prefix":
        passed = any(name.startswith(str(expected)) for name in actual)
    elif atype == "final_contains":
        needle = str(expected)
        if needle in actual:
            passed = True
        elif re.fullmatch(r"-?\d+(?:\.\d+)?", needle.strip()):
            normalized = actual.replace(",", "").replace("，", "")
            passed = needle.strip() in normalized
        else:
            passed = False
    elif atype == "final_not_contains":
        passed = str(expected) not in actual
    elif atype == "final_regex":
        passed = re.search(str(expected), actual) is not None
    elif atype == "final_non_empty":
        passed = bool(actual.strip())
    elif atype == "final_min_length":
        passed = len(actual.strip()) >= int(expected)
    elif atype == "request_contains":
        passed = str(expected) in actual
    elif atype == "terminal_no_error":
        passed = actual is None
    elif atype == "browser_no_console_error":
        passed = not actual
    elif atype == "browser_reload_restored":
        passed = (
            isinstance(actual, dict)
            and int(actual.get("assistant_messages") or 0) >= 1
            and bool(str(actual.get("last_assistant_text") or "").strip())
        )
    elif atype == "max_steps":
        passed = actual <= int(expected)
    result = {
        "check_type": "deterministic",
        "name": name,
        "status": "pass" if passed else "fail",
        "expected": expected,
        "actual": actual,
        "message": "通过" if passed else f"预期 {expected!r}，实际 {actual!r}",
        "evaluator": EVALUATOR,
        "evidence_status": "observed",
    }
    if not passed and category:
        result["failure_category"] = category
    return result


def evaluate_model_rubric(
    rubric: dict[str, Any], step_results: list[dict[str, Any]]
) -> dict[str, Any]:
    """可选模型质量评估。未配置评估器时标记 inconclusive（不冒充通过）。"""
    name = str(rubric.get("name") or "model_rubric")
    optional = bool(rubric.get("optional", True))
    step = _step_result(step_results, rubric)
    chain = _chain(step)
    answer = str(_dig(chain or {}, "final_response", "content") or "")
    prompt = str(rubric.get("prompt") or "")
    base_url = os.environ.get("QA_EVAL_BASE_URL", "").strip()
    api_key = os.environ.get("QA_EVAL_API_KEY", "").strip()
    model = os.environ.get("QA_EVAL_MODEL", "").strip()
    if not (base_url and api_key and model):
        return {
            "check_type": "model_quality",
            "name": name,
            "status": "skipped" if optional else "blocked",
            "expected": {"rubric": prompt[:500], "model": model or None},
            "actual": {"answer_length": len(answer)},
            "message": "未配置 QA_EVAL_BASE_URL/QA_EVAL_API_KEY/QA_EVAL_MODEL；阶段一保留可替换评估器接口",
            "evaluator": "model_rubric",
            "evidence_status": "missing",
        }
    try:
        response = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "temperature": 0,
                "messages": [
                    {
                        "role": "system",
                        "content": '你是测试质量评估器。只输出 JSON：{"score":0-100,"pass":true|false,"reason":"..."}。',
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "rubric": prompt,
                                "user_input": _dig(chain or {}, "request", "content"),
                                "assistant_answer": answer,
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
            },
            timeout=40,
        )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"]
        data = json.loads(text[text.find("{") : text.rfind("}") + 1])
        passed = bool(data.get("pass"))
        return {
            "check_type": "model_quality",
            "name": name,
            "status": "pass" if passed else "fail",
            "expected": {"rubric": prompt[:500], "model": model},
            "actual": data,
            "message": str(data.get("reason") or ""),
            "evaluator": "model_rubric",
            "evidence_status": "observed",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "check_type": "model_quality",
            "name": name,
            "status": "skipped" if optional else "blocked",
            "expected": {"rubric": prompt[:500], "model": model},
            "actual": {"error": str(exc)[:300]},
            "message": f"模型评估器调用失败: {type(exc).__name__}",
            "evaluator": "model_rubric",
            "evidence_status": "missing",
        }


def environment_requirements_met(
    requirements: dict[str, Any], environment_config: dict[str, Any]
) -> tuple[bool, list[str]]:
    missing: list[str] = []
    for key, required in (requirements or {}).items():
        if required and not environment_config.get(key):
            missing.append(key)
    return (not missing, missing)


def _evaluate_case_impl(
    *,
    assertions: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
    step_results: list[dict[str, Any]],
    environment_requirements: dict[str, Any],
    environment_config: dict[str, Any],
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    met, missing_env = environment_requirements_met(environment_requirements, environment_config)
    if not met:
        return {
            "status": "blocked",
            "failure_category": "environment_requirement_missing",
            "failure_message": "缺少环境要求: " + ", ".join(missing_env),
            "evaluations": [
                {
                    "check_type": "environment",
                    "name": "environment_requirements",
                    "status": "blocked",
                    "expected": environment_requirements,
                    "actual": {"missing": missing_env},
                    "message": "当前测试环境未满足场景要求",
                    "evaluator": "environment",
                    "evidence_status": "missing",
                }
            ],
            "summary": {"passed": 0, "failed": 0, "blocked": 1, "missing_environment": missing_env},
        }
    for assertion in assertions or []:
        checks.append(check_assertion(assertion, step_results))
    for rubric in evaluations or []:
        if rubric.get("type") in {"model_rubric", "llm_rubric"}:
            checks.append(evaluate_model_rubric(rubric, step_results))
    failed = [c for c in checks if c["status"] == "fail"]
    blocked = [c for c in checks if c["status"] == "blocked"]
    if failed:
        first = failed[0]
        return {
            "status": "fail",
            "failure_category": first.get("failure_category") or "assertion_failed",
            "failure_message": f"{first['name']}: {first['message']}",
            "evaluations": checks,
            "summary": {
                "passed": len(checks) - len(failed) - len(blocked),
                "failed": len(failed),
                "blocked": len(blocked),
                "failed_checks": [c["name"] for c in failed],
            },
        }
    if blocked:
        first = blocked[0]
        return {
            "status": "blocked",
            "failure_category": first.get("failure_category") or "observation_missing",
            "failure_message": f"{first['name']}: {first['message']}",
            "evaluations": checks,
            "summary": {
                "passed": len(checks) - len(blocked),
                "failed": 0,
                "blocked": len(blocked),
                "blocked_checks": [c["name"] for c in blocked],
            },
        }
    return {
        "status": "pass",
        "failure_category": None,
        "failure_message": None,
        "evaluations": checks,
        "summary": {"passed": len(checks), "failed": 0, "blocked": 0},
    }


_STATUS_MAP = {
    "pass": "PASS",
    "fail": "FAIL",
    "blocked": "BLOCKED",
    "skipped": "SKIPPED",
    "error": "ERROR",
}


def _upper_status(value: Any) -> str:
    text = str(value or "").strip()
    return _STATUS_MAP.get(text.lower(), text.upper())


def evaluate_case(
    *,
    assertions: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
    step_results: list[dict[str, Any]],
    environment_requirements: dict[str, Any],
    environment_config: dict[str, Any],
) -> dict[str, Any]:
    result = _evaluate_case_impl(
        assertions=assertions,
        evaluations=evaluations,
        step_results=step_results,
        environment_requirements=environment_requirements,
        environment_config=environment_config,
    )
    result["status"] = _upper_status(result.get("status"))
    for item in result.get("evaluations") or []:
        if "status" in item:
            item["status"] = _upper_status(item.get("status"))
    return result
