from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx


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


def _actual_for_assertion(
    assertion: dict[str, Any], step_result: dict[str, Any] | None
) -> tuple[Any, str | None, str | None]:
    """返回 (actual, failure_category, missing_reason)。"""
    chain = _chain(step_result)
    atype = str(assertion.get("type") or "")
    if atype == "browser_no_console_error":
        return (
            step_result.get("browser", {}).get("console_errors", []) if step_result else [],
            "browser_error",
            None,
        )
    if atype in {
        "final_contains",
        "final_not_contains",
        "final_regex",
        "final_non_empty",
        "final_min_length",
    }:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        if _dig(chain, "final_response", "status") != "observed":
            return None, "observation_missing", "最终回答未观测到"
        content = str(_dig(chain, "final_response", "content") or "")
        if atype in {"final_contains", "final_not_contains", "final_regex"}:
            return content, None, None
        if atype == "final_non_empty":
            return content, None, None
        return content, None, None
    if atype == "request_contains":
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        return _dig(chain, "request", "content") or "", "observation_missing", None
    if atype in {"route", "route_in", "route_not_in"}:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        route = _dig(chain, "routing", "route")
        if not route:
            return None, "observation_missing", "路由结果不可观测"
        return route, "routing_error", None
    if atype in {"data_capability", "data_capability_in"}:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        value = _dig(chain, "routing", "data_capability") or _dig(
            chain, "routing", "diagnostics", "data_capability"
        )
        if value is None and _dig(chain, "routing", "status") != "observed":
            return None, "observation_missing", "数据能力结果不可观测"
        return value, "routing_error", None
    if atype in {"no_run", "run_created"}:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        run_id = _dig(chain, "identity", "intelligence_run_id")
        return bool(run_id), "routing_error", None
    if atype in {"no_task", "task_created"}:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        task_ids = _dig(chain, "identity", "task_ids") or []
        return bool(task_ids), "task_error", None
    if atype in {"max_tool_calls", "min_tool_calls", "tool_call_count"}:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        count = len(_dig(chain, "tool_calls", "items") or [])
        return count, "tool_error", None
    if atype in {"tool_used", "tool_not_used", "tool_used_prefix"}:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        items = _dig(chain, "tool_calls", "items") or []
        names = [str(item.get("tool_name")) for item in items if item.get("tool_name")]
        return names, "tool_error", None
    if atype in {
        "status",
        "status_in",
        "result_status",
        "result_status_in",
        "error_code",
        "error_code_in",
    }:
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        if atype.startswith("status"):
            return _dig(chain, "terminal", "state"), "terminal_error", None
        if atype.startswith("result_status"):
            return _dig(chain, "terminal", "result_status"), "terminal_error", None
        return _dig(chain, "terminal", "error", "code"), "terminal_error", None
    if atype == "terminal_no_error":
        if chain is None:
            return None, "observation_missing", "NEXUS QA 观测链路不可用"
        return _dig(chain, "terminal", "error"), "terminal_error", None
    if atype == "max_steps":
        return len(step_result.get("steps", [])) if step_result else 0, "evaluation_error", None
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
                "evaluator": "rules",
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
                "evaluator": "rules",
                "evidence_status": "missing",
            }
        return {
            "check_type": "deterministic",
            "name": name,
            "status": "pass",
            "expected": expected,
            "actual": [item.get("actual") for item in evaluations],
            "message": "全部步骤通过",
            "evaluator": "rules",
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
            "evaluator": "rules",
            "evidence_status": "missing",
        }
    passed = False
    if atype in {"route", "data_capability", "status", "result_status", "error_code"}:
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
    elif atype == "max_steps":
        passed = actual <= int(expected)
    result = {
        "check_type": "deterministic",
        "name": name,
        "status": "pass" if passed else "fail",
        "expected": expected,
        "actual": actual,
        "message": "通过" if passed else f"预期 {expected!r}，实际 {actual!r}",
        "evaluator": "rules",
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
