from __future__ import annotations

import json
import os
import re
from typing import Any

import httpx

EVALUATOR_VERSION = "1.3-tool-dedupe-20261224"
EVALUATOR = f"rules@{EVALUATOR_VERSION}"

def _normalize_conversation_text(text: str) -> str:
    cleaned = re.sub(r"[`*#>\-]+", "", text or "")
    cleaned = re.sub(r"(?m)^\s*\d+[.、]\s*", "", cleaned)
    cleaned = re.sub(r"\s+", "", cleaned)
    return cleaned


def _plain_answer_complete(ui_text: str, final_text: str) -> bool:
    ui = _normalize_conversation_text(ui_text)
    final = _normalize_conversation_text(final_text)
    if not ui or not final:
        return False
    tail_len = min(20, len(final))
    if tail_len and final[-tail_len:] not in ui:
        return False
    return len(ui) >= max(1, int(len(final) * 0.8))


def browser_sse_resumed_checks(step_result: dict[str, Any] | None) -> dict[str, Any]:
    """核验浏览器受控 SSE 断线后的游标续接证据。"""
    if not isinstance(step_result, dict):
        return {"ok": False, "checks": {"browser_evidence_present": False}}
    browser = step_result.get("browser")
    if not isinstance(browser, dict):
        return {"ok": False, "checks": {"browser_evidence_present": False}}
    chat_streams = browser.get("chat_streams")
    if not isinstance(chat_streams, list):
        chat_streams = [browser.get("sse")] if isinstance(browser.get("sse"), dict) else []
    chat_streams = [item for item in chat_streams if isinstance(item, dict)]
    turn_streams = browser.get("turn_event_streams")
    if not isinstance(turn_streams, list):
        turn_streams = []
    turn_streams = [item for item in turn_streams if isinstance(item, dict)]
    server_history = browser.get("server_history")
    if not isinstance(server_history, dict):
        server_history = {}
    history_after_reload = browser.get("history_after_reload")
    if not isinstance(history_after_reload, dict):
        history_after_reload = {}
    chain = step_result.get("chain") if isinstance(step_result.get("chain"), dict) else {}
    final_text = str(_dig(chain, "final_response", "content", default="") or "")
    terminal_state = str(_dig(chain, "terminal", "state", default="") or "")
    ui_text = str(browser.get("last_assistant_text") or "")
    cut = next((item for item in chat_streams if item.get("injectedCut") is True), None)
    consumed_cursor = 0
    if cut is not None:
        consumed_cursor = int(cut.get("lastEventId") or 0)
    cut_ok = bool(
        cut is not None
        and cut.get("sawTextDelta") is True
        and cut.get("cutBeforeDone") is True
    )
    resumed_streams = [
        item
        for item in turn_streams
        if item.get("status") == 200
        and isinstance(item.get("since"), (int, float))
        and int(item.get("since") or 0) > 0
    ]
    all_streams_ordered = True
    cursor_progression_ok = True
    last_since = -1
    for item in sorted(
        [s for s in turn_streams if isinstance(s.get("since"), (int, float))],
        key=lambda s: int(s.get("startedAt") or 0),
    ):
        ids = [int(value) for value in (item.get("eventIds") or [])]
        if ids != sorted(ids) or len(ids) != len(set(ids)):
            all_streams_ordered = False
        since = int(item.get("since") or 0)
        if since < last_since:
            cursor_progression_ok = False
        if ids and any(event_id <= since for event_id in ids):
            cursor_progression_ok = False
        last_since = max(last_since, since)
    resume_start_cursors = [int(item.get("since") or 0) for item in resumed_streams]
    cursor_start_valid = bool(resume_start_cursors) and any(
        cursor > 0 and cursor <= consumed_cursor + 1 for cursor in resume_start_cursors
    )
    # 事件完整性：与 NEXUS 观测链路中的 turn_events 对照
    turn_events = []
    events_block = chain.get("events")
    if isinstance(events_block, dict):
        turn_events = events_block.get("turn_events") or []
    full_event_ids = sorted(
        {
            int(item.get("id"))
            for item in turn_events
            if isinstance(item, dict) and isinstance(item.get("id"), int)
        }
    )
    observed_ids: set[int] = set()
    stream_event_ids: list[int] = []
    if cut is not None:
        stream_event_ids.extend(int(x) for x in (cut.get("eventIds") or []))
    for item in turn_streams:
        stream_event_ids.extend(int(x) for x in (item.get("eventIds") or []))
    observed_ids = set(stream_event_ids)
    missing_event_ids = [item for item in full_event_ids if item not in observed_ids]
    duplicate_event_ids = sorted(
        {item for item in stream_event_ids if stream_event_ids.count(item) > 1}
    )
    complete_event_sequence = bool(full_event_ids) and not missing_event_ids
    server_assistant_count = server_history.get("assistant_messages")
    message_unique = bool(
        server_assistant_count == 1
        and str(server_history.get("latest_assistant_content") or "").strip()
    )
    server_content_complete = bool(
        final_text.strip()
        and str(server_history.get("latest_assistant_content") or "").strip() == final_text.strip()
    )
    final_ui_complete = _plain_answer_complete(ui_text, final_text)
    # 重复正文渲染检测：最终答复开头一段在页面中不应重复出现
    plain_final = _normalize_conversation_text(final_text)
    plain_ui = _normalize_conversation_text(ui_text)
    prefix = plain_final[: min(20, len(plain_final))]
    duplicate_rendered = bool(prefix and plain_ui.count(prefix) > 1)
    history_reload_complete = bool(
        int(history_after_reload.get("assistant_messages") or 0) >= 1
        and _plain_answer_complete(
            str(history_after_reload.get("last_assistant_text") or ""), final_text
        )
    )
    checks: dict[str, Any] = {
        "fault_injected": bool(cut is not None),
        "cut_after_text_delta_before_done": cut_ok,
        "consumed_cursor_observed": consumed_cursor > 0,
        "resume_stream_observed": bool(resumed_streams),
        "resume_start_cursor_valid": bool(cursor_start_valid),
        "resume_cursor_progression_valid": bool(cursor_progression_ok),
        "resume_event_order_valid": bool(all_streams_ordered),
        "complete_event_sequence": bool(complete_event_sequence),
        "duplicate_event_dedup_ok": bool(message_unique and not duplicate_rendered),
        "final_text_complete": bool(final_ui_complete),
        "server_content_complete": bool(server_content_complete),
        "message_unique": bool(message_unique),
        "history_after_reload_complete": bool(history_reload_complete),
        "server_terminal_completed": terminal_state == "completed",
        "server_history_present": bool(server_history.get("conversation_id")),
    }
    terminal_streams = [
        item for item in resumed_streams if item.get("sawTerminal") is True
    ]
    checks["resume_terminal_stream_observed"] = bool(terminal_streams)
    return {
        "ok": all(bool(value) for value in checks.values()),
        "checks": checks,
        "summary": {
            "consumed_cursor": consumed_cursor,
            "resume_start_cursors": resume_start_cursors,
            "observed_event_count": len(observed_ids),
            "full_event_count": len(full_event_ids),
            "missing_event_ids": missing_event_ids,
            "duplicate_event_ids": duplicate_event_ids,
            "terminal_stream_count": len(terminal_streams),
            "cut_stream": cut,
            "resume_streams": turn_streams,
            "server_history": {
                "message_count": server_history.get("message_count"),
                "user_messages": server_history.get("user_messages"),
                "assistant_messages": server_history.get("assistant_messages"),
            },
            "ui_text_length": len(ui_text),
            "final_text_length": len(final_text),
        },
    }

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


def _tool_item_keys(item: dict[str, Any]) -> set[tuple[Any, ...]]:
    """跨来源（task_steps/tool_intents/tool_invocations）识别同一次工具调用的键。"""
    tool = str(item.get("tool_name") or "")
    if not tool:
        return set()
    keys: set[tuple[Any, ...]] = set()
    call_id = item.get("call_id")
    if call_id:
        keys.add(("call", str(call_id), tool))
    seq = item.get("step_seq")
    if seq is None:
        seq = item.get("seq")
    if seq is not None:
        try:
            seq_value: Any = int(seq)
        except (TypeError, ValueError):
            seq_value = str(seq)
        execution_id = item.get("execution_id")
        if execution_id:
            keys.add(("exec", str(execution_id), seq_value, tool))
        task_id = item.get("task_id")
        if task_id:
            keys.add(("task", str(task_id), seq_value, tool))
    return keys


def _dedupe_tool_items(items: list[Any]) -> list[dict[str, Any]]:
    seen: set[tuple[Any, ...]] = set()
    result: list[dict[str, Any]] = []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        keys = _tool_item_keys(raw)
        if keys and keys & seen:
            continue
        seen.update(keys)
        result.append(raw)
    return result


def _tool_items(chain: dict[str, Any] | None) -> tuple[list[dict[str, Any]] | None, str | None]:
    block, reason = _section_observed(chain, "tool_calls", "工具调用")
    if reason:
        return None, reason
    assert block is not None
    if "items" not in block or not isinstance(block["items"], list):
        return None, "tool_calls.items 字段缺失或不是列表，无法确认工具调用结果"
    return _dedupe_tool_items(block["items"]), None



def _clarify_questions(chain: dict[str, Any] | None) -> list[str]:
    if not isinstance(chain, dict):
        return []
    questions: list[str] = []
    tasks = chain.get("tasks")
    if isinstance(tasks, dict):
        intelligence = tasks.get("intelligence")
        if isinstance(intelligence, dict) and intelligence.get("status") == "awaiting_clarification":
            response = intelligence.get("response")
            if isinstance(response, str) and response.strip():
                questions.append(response.strip())
    events = chain.get("events")
    if isinstance(events, dict):
        for event in events.get("turn_events") or []:
            if not isinstance(event, dict) or event.get("type") != "turn.needs_user":
                continue
            payload = event.get("payload")
            if not isinstance(payload, dict):
                continue
            if payload.get("kind") == "clarify" or payload.get("questions"):
                for item in payload.get("questions") or []:
                    if isinstance(item, str) and item.strip():
                        questions.append(item.strip())
                    elif isinstance(item, dict) and str(item.get("question") or "").strip():
                        questions.append(str(item["question"]).strip())
                if isinstance(payload.get("message"), str) and payload["message"].strip():
                    questions.append(payload["message"].strip())
    return questions


def _clarify_requested(chain: dict[str, Any] | None) -> bool:
    return bool(_clarify_questions(chain))

def _actual_for_assertion(
    assertion: dict[str, Any], step_result: dict[str, Any] | None
) -> tuple[Any, str | None, str | None]:
    """返回 (actual, failure_category, missing_reason)。"""
    chain = _chain(step_result)
    atype = str(assertion.get("type") or "")
    if atype == "clarify_requested":
        if chain is None:
            return _observation_missing("NEXUS QA 观测链路不可用，无法确认澄清请求")
        return _clarify_requested(chain), "clarification_error", None
    if atype == "task_or_clarify":
        task_ids, reason = _identity_value(chain, "task_ids", " Task 状态")
        if reason:
            return _observation_missing(reason)
        if not task_ids:
            conflict = _tasks_section_conflict(chain, " Task 状态")
            if conflict:
                return _observation_missing(conflict)
        return bool(task_ids) or _clarify_requested(chain), "task_error", None
    if atype == "final_or_clarify":
        if _clarify_requested(chain):
            return True, None, None
        if chain is None:
            return _observation_missing("NEXUS QA 观测链路不可用")
        block = chain.get("final_response")
        if not isinstance(block, dict) or block.get("status") != "observed":
            return _observation_missing("最终回答观测缺失，无法确认最终答复")
        content = block.get("content")
        if not isinstance(content, str):
            return _observation_missing("final_response.content 字段缺失")
        return bool(content.strip()), None, None
    if atype == "max_tool_calls_or_clarify":
        if _clarify_requested(chain):
            return 0, None, None
        items, reason = _tool_items(chain)
        if reason:
            return _observation_missing(reason)
        return len(items or []), "tool_error", None
    if atype == "browser_idempotency_reused":
        if not step_result:
            return _observation_missing("步骤结果缺失，无法确认浏览器同键幂等重试")
        mode = str(step_result.get("execution_mode") or "")
        if mode == "api":
            return _observation_missing("API 模式未采集浏览器同键幂等重试证据")
        browser = step_result.get("browser")
        if not isinstance(browser, dict):
            return _observation_missing("浏览器证据区块缺失，无法确认同键幂等重试")
        retry = browser.get("idempotent_retry")
        history = browser.get("server_history")
        if not isinstance(retry, dict):
            return _observation_missing("browser.idempotent_retry 证据缺失")
        history = history if isinstance(history, dict) else {}
        chain = step_result.get("chain") if isinstance(step_result.get("chain"), dict) else {}
        final_text = str(_dig(chain, "final_response", "content", default="") or "")
        checks = {
            "browser_retry_executed": bool(retry.get("same_client_request_id")),
            "retry_http_200": retry.get("status") == 200,
            "retry_done_present": retry.get("done_present") is True,
            "same_reply_reused": bool(retry.get("same_as_primary"))
            and bool(retry.get("reply_content"))
            and (not final_text or retry.get("reply_content") == final_text),
            "message_unique": bool(
                history.get("user_messages") == 1
                and history.get("assistant_messages") == 1
                and str(history.get("latest_assistant_content") or "").strip()
            ),
        }
        return {"ok": all(checks.values()), "checks": checks, "summary": {"retry": retry, "server_history": {"user_messages": history.get("user_messages"), "assistant_messages": history.get("assistant_messages")}}}, "recovery_error", None
    if atype == "browser_sse_resumed":
        if not step_result:
            return _observation_missing("步骤结果缺失，无法确认 SSE 断线续接证据")
        mode = str(step_result.get("execution_mode") or "")
        if mode == "api":
            return _observation_missing("API 模式未采集浏览器 SSE 断线续接证据")
        browser = step_result.get("browser")
        if not isinstance(browser, dict):
            return _observation_missing("浏览器证据区块缺失，无法确认 SSE 断线续接")
        return browser_sse_resumed_checks(step_result), "recovery_error", None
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
    elif atype in {"max_tool_calls", "max_tool_calls_or_clarify"}:
        passed = actual <= int(expected)
    elif atype in {"clarify_requested", "task_or_clarify", "final_or_clarify"}:
        passed = actual is True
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
    elif atype in {"browser_sse_resumed", "browser_idempotency_reused"}:
        passed = isinstance(actual, dict) and actual.get("ok") is True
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
