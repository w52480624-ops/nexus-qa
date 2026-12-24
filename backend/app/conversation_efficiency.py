"""Conversation 专项效率指标（从现有浏览器/观测证据离线计算）。"""

from __future__ import annotations

import json
import math
import statistics
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.evaluator import EVALUATOR_VERSION
from app.models import ScenarioVersion, TestCaseRun, TestRun

CONVERSATION_CODE_PREFIX = "CONV-"
ROUTE_ORDER = ["DIRECT", "TOOL", "LIGHT", "ORCHESTRATE", "MIXED"]


def _map_route(route: str | None) -> str | None:
    if not route:
        return None
    value = str(route).upper()
    if value == "DEEP":
        return "ORCHESTRATE"
    if value in {"DIRECT", "TOOL", "LIGHT", "ORCHESTRATE"}:
        return value
    return value


def _p50(values: list[float]) -> float | None:
    return round(statistics.median(values), 2) if values else None


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return round(ordered[index], 2)


def _parse_iso_ms(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000.0
    except ValueError:
        return None


def _load_trace_times(
    evidence_dir: Path, run_id: str, case_id: str
) -> dict[str, list[float]]:
    """从 Playwright Trace 提取发送点击时间与 /chat/stream 请求开始时间。"""
    path = evidence_dir / run_id / case_id / "playwright-trace.zip"
    result: dict[str, list[float]] = {"clicks": [], "streams": []}
    if not path.is_file():
        return result
    try:
        with zipfile.ZipFile(path) as archive:
            trace_lines = archive.read("trace.trace").decode("utf-8", errors="replace").splitlines()
            context = None
            click_times: list[float] = []
            for line in trace_lines:
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if obj.get("type") == "context-options" and context is None:
                    context = obj
                if obj.get("type") == "before" and obj.get("method") == "click":
                    params = obj.get("params") or {}
                    selector = str(params.get("selector") or "")
                    if "发送" in selector:
                        click_times.append(float(obj.get("startTime") or 0))
            if context is not None and click_times:
                wall_time = float(context.get("wallTime") or 0)
                mono = float(context.get("monotonicTime") or 0)
                result["clicks"] = [wall_time + (value - mono) for value in sorted(click_times)]
            stream_times: list[float] = []
            for line in archive.read("trace.network").decode("utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                snapshot = obj.get("snapshot") or {}
                request = snapshot.get("request") or {}
                if (
                    request.get("method") == "POST"
                    and str(request.get("url") or "").endswith("/api/v1/chat/stream")
                ):
                    started_ms = _parse_iso_ms(snapshot.get("startedDateTime"))
                    if started_ms is not None:
                        stream_times.append(started_ms)
            result["streams"] = sorted(stream_times)
    except Exception:
        return result
    return result


def _load_trace_steps(
    evidence_dir: Path, run_id: str, case_id: str, step_count: int
) -> list[dict[str, float | None]]:
    times = _load_trace_times(evidence_dir, run_id, case_id)
    clicks = times["clicks"]
    streams = times["streams"]
    out: list[dict[str, float | None]] = []
    for idx in range(step_count):
        click_ms = clicks[idx] if idx < len(clicks) else None
        stream_ms = streams[idx] if idx < len(streams) else None
        click_to_stream = (
            round(stream_ms - click_ms, 2)
            if click_ms is not None and stream_ms is not None
            else None
        )
        out.append({"click_ms": click_ms, "stream_start_ms": stream_ms, "click_to_stream_ms": click_to_stream})
    return out


def _load_chains(evidence_dir: Path, run_id: str, case_id: str, step_count: int) -> dict[int, dict]:
    chains: dict[int, dict] = {}
    for idx in range(step_count):
        path = evidence_dir / run_id / case_id / f"observability-step-{idx + 1}.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            chains[idx] = data
    return chains


def _actual_route_from_chain(chain: dict | None) -> str | None:
    if not isinstance(chain, dict):
        return None
    routing = chain.get("routing") or {}
    value = routing.get("route") or routing.get("mode")
    if not value:
        diagnostics = routing.get("diagnostics") or {}
        value = diagnostics.get("route")
    return _map_route(str(value) if value else None)


def _model_calls_from_chain(chain: dict | None) -> int | None:
    if not isinstance(chain, dict):
        return None
    block = chain.get("model_calls")
    if not isinstance(block, dict) or block.get("status") != "observed":
        return None
    summary = block.get("summary")
    if isinstance(summary, dict):
        diagnostics = summary.get("diagnostics")
        if isinstance(diagnostics, dict) and isinstance(diagnostics.get("model_calls"), int):
            return int(diagnostics["model_calls"])
    items = block.get("items")
    if isinstance(items, list) and block.get("status") == "observed":
        return len(items)
    return None


def _browser_finish_ms(step_result: dict[str, Any] | None) -> float | None:
    if not isinstance(step_result, dict):
        return None
    browser = step_result.get("browser") or {}
    values: list[float] = []
    chat_streams = browser.get("chat_streams")
    if not isinstance(chat_streams, list):
        chat_streams = [browser.get("sse")] if isinstance(browser.get("sse"), dict) else []
    for item in chat_streams:
        if isinstance(item, dict) and isinstance(item.get("endedAt"), (int, float)):
            values.append(float(item["endedAt"]))
    for item in browser.get("turn_event_streams") or []:
        if isinstance(item, dict) and isinstance(item.get("endedAt"), (int, float)):
            values.append(float(item["endedAt"]))
    return max(values) if values else None


def _terminal_finished_ms(chain: dict | None) -> float | None:
    if not isinstance(chain, dict):
        return None
    terminal = chain.get("terminal")
    if not isinstance(terminal, dict):
        return None
    return _parse_iso_ms(terminal.get("finished_at"))


def _route_group_for_steps(routes: list[str | None]) -> str:
    values = [value for value in routes if value]
    if not values:
        return "MIXED"
    unique = sorted(set(values))
    return unique[0] if len(unique) == 1 else "MIXED"


def _latest_cases(db: Session) -> list[tuple[TestCaseRun, TestRun, ScenarioVersion | None]]:
    candidates = list(
        (
            db.execute(
                select(TestCaseRun, TestRun)
                .join(TestRun, TestRun.id == TestCaseRun.run_id)
                .where(TestCaseRun.scenario_code.like(f"{CONVERSATION_CODE_PREFIX}%"))
                .order_by(TestRun.created_at.desc(), TestCaseRun.created_at.desc())
            )
        ).all()
    )
    latest: dict[str, tuple[TestCaseRun, TestRun]] = {}
    for case, run in candidates:
        if case.scenario_code not in latest:
            latest[case.scenario_code] = (case, run)
    out = []
    for case, run in latest.values():
        version = (
            db.get(ScenarioVersion, case.scenario_version_id)
            if case.scenario_version_id
            else None
        )
        out.append((case, run, version))
    return sorted(out, key=lambda item: item[0].scenario_code)


def _stats_for(values: list[float]) -> dict[str, Any]:
    return {
        "samples": len(values),
        "mean": round(statistics.mean(values), 2) if values else None,
        "p50": _p50(values),
        "p95": _p95(values),
        "max": round(max(values), 2) if values else None,
        "min": round(min(values), 2) if values else None,
    }


def compute_efficiency_metrics(db: Session) -> dict[str, Any]:
    evidence_dir = Path(settings.qa_evidence_dir)
    cases = _latest_cases(db)
    samples: list[dict[str, Any]] = []
    latency_by_route: dict[str, list[float]] = {key: [] for key in ROUTE_ORDER}
    latency_missing: Counter[str] = Counter()
    model_by_route: dict[str, list[float]] = {key: [] for key in ROUTE_ORDER}
    model_missing: Counter[str] = Counter()
    duration_by_route: dict[str, list[float]] = {key: [] for key in ROUTE_ORDER}
    duration_missing: Counter[str] = Counter()
    model_names: Counter[str] = Counter()
    unnecessary_numerator: list[str] = []
    unnecessary_denominator: list[str] = []
    unnecessary_missing: list[dict[str, Any]] = []
    first_delta_missing: list[dict[str, Any]] = []
    duration_missing_cases: list[dict[str, Any]] = []
    model_missing_cases: list[dict[str, Any]] = []

    for case, run, version in cases:
        step_results = list(case.step_results or [])
        step_meta = list((version.steps if version else None) or [])
        step_count = len(step_results)
        chains = _load_chains(evidence_dir, str(run.id), str(case.id), step_count)
        trace_steps = _load_trace_steps(evidence_dir, str(run.id), str(case.id), step_count)
        routes = [_actual_route_from_chain(chains.get(idx)) for idx in range(step_count)]
        # 若链路路由缺失，从 step_results 兜底
        for idx, step in enumerate(step_results):
            if routes[idx] is None and step.get("route"):
                routes[idx] = _map_route(str(step.get("route")))
        route_group = _route_group_for_steps(routes)
        status = str(case.status or "").upper()
        base_record = {
            "scenario_code": case.scenario_code,
            "status": status,
            "run_id": str(run.id),
            "case_run_id": str(case.id),
            "execution_mode": case.execution_mode,
            "route": route_group,
            "evidence_dir": str(evidence_dir / str(run.id) / str(case.id)),
        }
        # 仅在成功（PASS）场景统计延迟与总时长
        first_delta_value = None
        missing_delta_reason = None
        if status == "PASS":
            for idx in range(step_count):
                browser = step_results[idx].get("browser") or {}
                chat_streams = browser.get("chat_streams")
                if not isinstance(chat_streams, list):
                    chat_streams = [browser.get("sse")] if isinstance(browser.get("sse"), dict) else []
                stream_metrics = next(
                    (
                        item
                        for item in chat_streams
                        if isinstance(item, dict) and item.get("firstTextDeltaMs") is not None
                    ),
                    None,
                )
                if stream_metrics is None:
                    continue
                click_to_stream = trace_steps[idx].get("click_to_stream_ms") if idx < len(trace_steps) else None
                if click_to_stream is None:
                    missing_delta_reason = "trace_click_or_stream_time_missing"
                    break
                value = float(click_to_stream) + float(stream_metrics.get("firstTextDeltaMs") or 0)
                first_delta_value = round(value, 2)
                step_route = routes[idx] or route_group
                latency_by_route.setdefault(step_route, []).append(value)
                break
            if first_delta_value is None and missing_delta_reason is None:
                missing_delta_reason = "no_text_delta_metric"
            if first_delta_value is None:
                latency_missing[route_group] += 1
                first_delta_missing.append({**base_record, "reason": missing_delta_reason})
        # 模型调用次数：仅统计可观测步骤；缺失不以 0 替代
        observed_calls: list[int] = []
        calls_missing = False
        for idx in range(step_count):
            count = _model_calls_from_chain(chains.get(idx))
            if count is None:
                calls_missing = True
            else:
                observed_calls.append(count)
            chain = chains.get(idx)
            if isinstance(chain, dict):
                model_calls = chain.get("model_calls")
                if isinstance(model_calls, dict):
                    summary = model_calls.get("summary")
                    if isinstance(summary, dict) and summary.get("reply_model"):
                        model_names[str(summary["reply_model"])] += 1
        total_model_calls = sum(observed_calls) if observed_calls else None
        if status == "PASS":
            if calls_missing or total_model_calls is None:
                if route_group in model_by_route:
                    model_missing[route_group] += 1
                else:
                    model_missing["MIXED"] += 1
                model_missing_cases.append({**base_record, "reason": "model_call_observation_missing"})
            else:
                model_by_route.setdefault(route_group, []).append(float(total_model_calls))
        # 总回答时长：用户首次提交点击 -> 最终服务端终态 finished_at
        total_duration = None
        total_duration_source = None
        if status == "PASS":
            first_click = trace_steps[0].get("click_ms") if trace_steps else None
            finish_ms = (
                _browser_finish_ms(step_results[step_count - 1]) if step_count else None
            )
            if finish_ms is not None:
                total_duration_source = "browser_stream_ended_at"
            else:
                finish_ms = _terminal_finished_ms(chains.get(step_count - 1) if step_count else None)
                if finish_ms is not None:
                    total_duration_source = "server_terminal_finished_at"
            if first_click is not None and finish_ms is not None:
                total_duration = round(finish_ms - first_click, 2)
                duration_by_route.setdefault(route_group, []).append(float(total_duration))
            else:
                duration_missing[route_group] += 1
                duration_missing_cases.append(
                    {**base_record, "reason": "first_click_or_terminal_finished_at_missing"}
                )
        # 不必要模型调用：所有已执行场景中，具有可验证 max_model_calls 且全步骤可观测的案例
        expected_limits = []
        for idx in range(step_count):
            raw_limit = (
                step_meta[idx].get("max_model_calls")
                if idx < len(step_meta) and isinstance(step_meta[idx], dict)
                else None
            )
            expected_limits.append(int(raw_limit) if raw_limit is not None else 1)
        expected_total = sum(expected_limits) if step_count else 0
        if status in {"PASS", "FAIL"}:
            if calls_missing or total_model_calls is None:
                unnecessary_missing.append(
                    {**base_record, "expected_max_model_calls": expected_total, "reason": "observation_missing"}
                )
            else:
                unnecessary_denominator.append(case.scenario_code)
                if total_model_calls > expected_total:
                    unnecessary_numerator.append(case.scenario_code)
        samples.append(
            {
                **base_record,
                "scenario_version": case.scenario_version,
                "steps": step_count,
                "routes_per_step": routes,
                "first_text_delta_ms": first_delta_value,
                "first_text_delta_missing_reason": missing_delta_reason,
                "model_calls": total_model_calls,
                "expected_max_model_calls": expected_total,
                "total_answer_duration_ms": total_duration,
                "total_duration_source": total_duration_source,
                "duration_missing_reason": None
                if total_duration is not None or status != "PASS"
                else "first_click_or_terminal_finished_at_missing",
            }
        )
    latency_stats = {
        key: {
            **_stats_for(latency_by_route.get(key, [])),
            "missing": latency_missing.get(key, 0),
        }
        for key in ROUTE_ORDER
    }
    model_stats = {
        key: {
            **_stats_for(model_by_route.get(key, [])),
            "missing": model_missing.get(key, 0),
        }
        for key in ROUTE_ORDER
    }
    duration_stats = {
        key: {
            **_stats_for(duration_by_route.get(key, [])),
            "missing": duration_missing.get(key, 0),
        }
        for key in ROUTE_ORDER
    }
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "evaluator_version": EVALUATOR_VERSION,
        "scope": {
            "latest_case_policy": "每个场景取最新一次浏览器执行记录",
            "successful_scenario_definition": "最新状态为 PASS；FAIL/BLOCKED/ERROR/SKIPPED/NOT_RUN 不进入延迟/调用/时长成功统计",
            "environment_context": {
                "target_base_url": "http://127.0.0.1:18085",
                "target_commit": "d95afcce39bba456f1938f4a61a74eda551515cf",
                "runtime_build": "aa732c95f3ff",
                "provider_or_model_observed": dict(model_names),
                "note": "模型供应商、本机负载与网络环境影响延迟；延迟为同机浏览器执行器采集，非生产容量承诺。",
            },
        },
        "first_text_delta_latency_ms": {
            "definition": "从浏览器点击发送（Playwright Trace Frame.click 单调时间经 context wallTime 对齐）到首个 message.text.delta 正文增量的毫秒数；连接首块 firstChunkMs 仅作辅助，不替代本指标。",
            "evidence_source": "playwright-trace.zip（发送按钮 click startTime / POST /chat/stream startedDateTime）+ browser.chat_streams.firstTextDeltaMs；无法对齐或缺失的样本列入 missing，不以 0 替代。",
            "by_route": latency_stats,
            "missing_samples": first_delta_missing,
            "sample_policy": "仅 PASS 场景；路由按首步骤路由分类（DEEP 记为 ORCHESTRATE）",
        },
        "model_calls_per_scenario": {
            "definition": "按 PASS 场景汇总该场景所有步骤的模型调用总次数；按场景路由类型给出每场景均值、p50、p95；模型调用数缺失记为 missing，不以 0 代替。",
            "evidence_source": "NEXUS QA 只读观测 model_calls.summary.diagnostics.model_calls（或 observed model_calls.items 数量）；未依赖 NEXUS 服务端独立 ledger。",
            "by_route": model_stats,
            "missing_samples": model_missing_cases,
        },
        "unnecessary_model_calls": {
            "definition": "仅在场景每步骤定义了 max_model_calls 且全部步骤模型调用可观测时判定；分子=实际调用总数超过步骤上限之和的案例，分母=可观测且已定义上限的 PASS/FAIL 案例；缺失观测单列且不视为符合。",
            "evidence_source": "场景 steps.max_model_calls + NEXUS QA 观测 model_calls 计数",
            "numerator": len(unnecessary_numerator),
            "denominator": len(unnecessary_denominator),
            "rate": round(len(unnecessary_numerator) / len(unnecessary_denominator) * 100, 2)
            if unnecessary_denominator
            else None,
            "scenarios": unnecessary_numerator,
            "missing_observations": unnecessary_missing,
        },
        "total_answer_duration_ms": {
            "definition": "从首次点击发送到浏览器收到最终 SSE/turn 终态事件结束（browser chat_streams/turn_event_streams 的 endedAt；缺失时以服务端观测 terminal.finished_at 兜底）的毫秒数（辅助指标）；按场景路由类型给出 p50/p95；缺少终态或点击时间的样本列入 missing。",
            "evidence_source": "Playwright Trace 点击时间 + browser.sse/turn_event_streams.endedAt（兜底 NEXUS terminal.finished_at）",
            "by_route": duration_stats,
            "missing_samples": duration_missing_cases,
        },
        "samples": samples,
    }
