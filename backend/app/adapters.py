from __future__ import annotations

import json
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.config import settings
from app.nexus_client import NexusApiClient, NexusClientError
from app.security import decrypt_secret

EventCallback = Callable[[str, dict[str, Any]], None]
CancelCheck = Callable[[], bool]

TERMINAL_STATES = {"completed", "failed", "cancelled", "needs_input"}


class CaseExecutionError(RuntimeError):
    def __init__(self, message: str, *, category: str = "execution_error") -> None:
        super().__init__(message)
        self.category = category


def resolve_credentials(environment, simulated_user) -> tuple[str, str]:
    email = (getattr(simulated_user, "nexus_email", None) or environment.login_email or "").strip()
    password = decrypt_secret(
        getattr(simulated_user, "nexus_password_ciphertext", None)
    ) or decrypt_secret(environment.login_password_ciphertext)
    if not email or not password:
        raise CaseExecutionError(
            "缺少 NEXUS 测试账号凭据：请在模拟用户或环境中配置真实测试账号（不使用伪造 Cookie/请求头）",
            category="environment_credentials_missing",
        )
    return email, password


def resolve_observer_credentials(environment, simulated_user) -> tuple[str, str]:
    email = (
        environment.observer_email
        or getattr(simulated_user, "nexus_email", None)
        or environment.login_email
        or ""
    ).strip()
    password = (
        decrypt_secret(environment.observer_password_ciphertext)
        or decrypt_secret(getattr(simulated_user, "nexus_password_ciphertext", None))
        or decrypt_secret(environment.login_password_ciphertext)
    )
    if not email or not password:
        return resolve_credentials(environment, simulated_user)
    return email, password


def _write_json(path: Path, payload: Any) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def _maybe_approve_api(
    action_client: NexusApiClient, conversation_id: str, event: dict[str, Any]
) -> None:
    if event.get("type") == "turn.needs_user" and event.get("kind") == "approval":
        approval = event.get("approval") or {}
        turn_id = event.get("turn_id")
        if not turn_id:
            return
        action_client.approve_turn(
            conversation_id,
            turn_id,
            plan_version=int(approval.get("plan_version") or event.get("plan_version") or 1),
            tools=list(approval.get("required_tools") or []),
            client_request_id=uuid.uuid4().hex,
        )


def _api_stream_with_actions(
    client: NexusApiClient,
    action_client: NexusApiClient,
    content: str,
    *,
    client_request_id: str,
    conversation_id: str | None,
    trace_id: str,
    timeout: float,
    cancel_check: CancelCheck | None = None,
    event_cb: EventCallback | None = None,
    cancel_after_ms: int | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "content": content,
        "client_request_id": client_request_id,
        "stream_schema_version": 2,
    }
    if conversation_id:
        body["conversation_id"] = conversation_id
    events: list[dict[str, Any]] = []
    headers = {"Accept": "text/event-stream", "X-Trace-ID": trace_id}
    cancel_timer: threading.Timer | None = None
    cancel_state: dict[str, Any] = {"conv": conversation_id, "turn": None}

    def _schedule_cancel(conv: str | None, turn: str | None) -> None:
        nonlocal cancel_timer
        if cancel_timer is not None:
            return
        if not cancel_after_ms or not conv or not turn:
            return

        def _fire() -> None:
            try:
                action_client.cancel_turn(conv, turn)
            except Exception:
                pass

        cancel_timer = threading.Timer(max(0.0, float(cancel_after_ms) / 1000.0), _fire)
        cancel_timer.daemon = True
        cancel_timer.start()

    with client.client.stream(
        "POST", "/api/v1/chat/stream", json=body, headers=headers, timeout=timeout
    ) as response:
        if response.status_code != 200:
            text = response.read().decode("utf-8", errors="replace")[:400]
            raise CaseExecutionError(
                f"NEXUS 流式接口错误 HTTP {response.status_code}: {text}",
                category="nexus_api_error",
            )
        buffer = ""
        for chunk in response.iter_text():
            if cancel_check is not None and cancel_check():
                raise CaseExecutionError("测试批次已取消", category="cancelled")
            buffer += chunk
            while "\n\n" in buffer:
                frame, buffer = buffer.split("\n\n", 1)
                for line in frame.splitlines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw:
                        continue
                    try:
                        event = json.loads(raw)
                    except ValueError:
                        continue
                    events.append(event)
                    if event.get("conversation_id"):
                        cancel_state["conv"] = event.get("conversation_id")
                    if event.get("turn_id"):
                        cancel_state["turn"] = event.get("turn_id")
                    if cancel_after_ms and cancel_state.get("turn"):
                        _schedule_cancel(cancel_state.get("conv"), cancel_state.get("turn"))
                    if event_cb is not None:
                        event_cb("nexus.event", {"event": event})
                    if event.get("type") == "turn.needs_user" and event.get("kind") == "approval":
                        conv = event.get("conversation_id") or conversation_id
                        if conv:
                            _maybe_approve_api(action_client, conv, event)
                    if event.get("type") == "done":
                        break
    if cancel_timer is not None:
        cancel_timer.cancel()
    done = next((item for item in reversed(events) if item.get("type") == "done"), None)
    return {
        "events": events,
        "done": done,
        "conversation_id": (done or {}).get("conversation_id")
        or next((e.get("conversation_id") for e in events if e.get("conversation_id")), None),
        "reply": (done or {}).get("reply"),
        "user_message": (done or {}).get("user_message"),
    }


def run_api_case(
    *,
    environment,
    simulated_user,
    version,
    run_id: str,
    case_id: str,
    evidence_root: Path,
    cancel_check: CancelCheck | None = None,
    event_cb: EventCallback | None = None,
) -> dict[str, Any]:
    email, password = resolve_credentials(environment, simulated_user)
    observer_email, observer_password = resolve_observer_credentials(environment, simulated_user)
    client = NexusApiClient(environment.base_url, timeout=float(version.timeout_seconds or 180))
    action_client = NexusApiClient(
        environment.base_url, timeout=float(version.timeout_seconds or 180)
    )
    observer = NexusApiClient(environment.base_url, timeout=30.0)
    artifacts: list[dict[str, Any]] = []
    step_results: list[dict[str, Any]] = []
    conversation_id: str | None = None
    try:
        client.login(email, password)
        action_client.login(email, password)
        try:
            observer.login(observer_email, observer_password)
        except NexusClientError:
            observer = client
        case_dir = evidence_root / run_id / case_id
        steps = list(version.steps or [])
        for index, step in enumerate(steps):
            if cancel_check is not None and cancel_check():
                raise CaseExecutionError("测试批次已取消", category="cancelled")
            content = str(step.get("input") or step.get("content") or "").strip()
            if not content:
                continue
            client_request_id = str(step.get("client_request_id") or uuid.uuid4().hex)
            trace_id = f"qa-{run_id[:8]}-{case_id[:8]}-{index + 1}-{uuid.uuid4().hex[:8]}"
            if event_cb is not None:
                event_cb(
                    "step.begin",
                    {"step": index + 1, "input": content, "client_request_id": client_request_id},
                )
            started = time.time()
            result = _api_stream_with_actions(
                client,
                action_client,
                content,
                client_request_id=client_request_id,
                conversation_id=conversation_id,
                trace_id=trace_id,
                timeout=float(version.timeout_seconds or 180),
                cancel_check=cancel_check,
                event_cb=event_cb,
                cancel_after_ms=(
                    int(step["cancel_after_ms"]) if step.get("cancel_after_ms") else None
                ),
            )
            conversation_id = result.get("conversation_id") or conversation_id
            chain = None
            observation_error = None
            for _ in range(15):
                try:
                    chain = observer.observability(
                        client_request_id, trace_id=trace_id, conversation_id=conversation_id
                    )
                    if chain and chain.get("terminal", {}).get("state") in TERMINAL_STATES:
                        break
                except Exception as exc:  # noqa: BLE001
                    observation_error = str(exc)
                time.sleep(0.2)
            obs_path = case_dir / f"observability-step-{index + 1}.json"
            if chain is not None:
                _write_json(obs_path, chain)
                artifacts.append(
                    {
                        "kind": "observability_json",
                        "name": f"step-{index + 1}-observability.json",
                        "path": str(obs_path),
                        "content_type": "application/json",
                    }
                )
            events_path = case_dir / f"sse-step-{index + 1}.json"
            _write_json(events_path, result["events"])
            artifacts.append(
                {
                    "kind": "sse_events",
                    "name": f"step-{index + 1}-sse-events.json",
                    "path": str(events_path),
                    "content_type": "application/json",
                }
            )
            step_record = {
                "step_index": index,
                "input": content,
                "execution_mode": "api",
                "client_request_id": client_request_id,
                "trace_id": trace_id,
                "conversation_id": conversation_id,
                "turn_id": (result.get("done") or {}).get("turn_id")
                or (chain or {}).get("identity", {}).get("turn_id"),
                "request_id": (chain or {}).get("identity", {}).get("request_id"),
                "chain": chain,
                "observation_error": observation_error,
                "done": result.get("done"),
                "events_count": len(result.get("events") or []),
                "duration_ms": round((time.time() - started) * 1000),
                "browser": {
                    "assistant_messages": 1 if result.get("reply") else 0,
                    "last_assistant_text": (result.get("reply") or {}).get("content") or "",
                    "console_errors": [],
                    "page_errors": [],
                },
            }
            if step.get("client_request_id"):
                try:
                    repeated = _api_stream_with_actions(
                        client,
                        action_client,
                        content,
                        client_request_id=client_request_id,
                        conversation_id=conversation_id,
                        trace_id=trace_id,
                        timeout=float(version.timeout_seconds or 180),
                        cancel_check=cancel_check,
                        event_cb=event_cb,
                    )
                    step_record["repeat_same_request"] = {
                        "same_client_request_id": True,
                        "reused_reply": (repeated.get("reply") or {}).get("content")
                        == (result.get("reply") or {}).get("content"),
                        "done": repeated.get("done"),
                        "events_count": len(repeated.get("events") or []),
                    }
                except Exception as exc:  # noqa: BLE001
                    step_record["repeat_same_request"] = {
                        "same_client_request_id": True,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
            step_results.append(step_record)
            if event_cb is not None:
                event_cb(
                    "step.finished",
                    {
                        "step": index + 1,
                        "client_request_id": client_request_id,
                        "state": (chain or {}).get("terminal", {}).get("state"),
                    },
                )
        return {
            "steps": step_results,
            "artifacts": artifacts,
            "console_errors": [],
            "page_errors": [],
        }
    finally:
        client.close()
        action_client.close()
        if observer is not client:
            observer.close()


def run_browser_case(
    *,
    environment,
    simulated_user,
    version,
    run_id: str,
    case_id: str,
    evidence_root: Path,
    cancel_check: CancelCheck | None = None,
    event_cb: EventCallback | None = None,
) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    email, password = resolve_credentials(environment, simulated_user)
    observer_email, observer_password = resolve_observer_credentials(environment, simulated_user)
    case_dir = evidence_root / run_id / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    artifacts: list[dict[str, Any]] = []
    step_results: list[dict[str, Any]] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    network_requests: list[dict[str, Any]] = []
    conversation_id: str | None = None
    started_case = time.time()
    browser_exe = (
        getattr(environment, "browser_executable_path", None)
        or settings.qa_browser_executable
        or ""
    ).strip()
    if not browser_exe:
        for candidate in (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/usr/bin/google-chrome",
            "/usr/bin/chromium",
            "/usr/bin/chromium-browser",
        ):
            if Path(candidate).exists():
                browser_exe = candidate
                break
    with sync_playwright() as p:
        launch_args: dict[str, Any] = {"headless": bool(environment.headless)}
        if browser_exe:
            launch_args["executable_path"] = browser_exe
        browser = p.chromium.launch(**launch_args)
        context = browser.new_context(viewport={"width": 1440, "height": 960})
        tracing = context.tracing
        tracing.start(screenshots=True, snapshots=True, sources=False)
        page = context.new_page()
        page.add_init_script(
            r"""
            (() => {
              window.__qaSseMetrics = [];
              window.__qaTurnEventStreams = [];
              window.__qaFaultControl = { sseCutAfterTextDelta: false };
              const origFetch = window.fetch ? window.fetch.bind(window) : null;
              if (!origFetch) return;
              const parseEvents = (record, text) => {
                for (const line of text.split('\n')) {
                  if (!line.startsWith('data:')) continue;
                  const raw = line.slice(5).trim();
                  if (!raw) continue;
                  let evt;
                  try { evt = JSON.parse(raw); } catch (err) { continue; }
                  if (typeof evt.id === 'number') record.eventIds.push(evt.id);
                  if (Array.isArray(record.eventTypes)) record.eventTypes.push(evt.type || '');
                  if (evt.type === 'message.text.delta' || evt.type === 'text') {
                    if (!record.sawTextDelta) {
                      record.sawTextDelta = true;
                      record.firstTextDeltaAt = Date.now();
                      record.firstTextDeltaMs = Math.round(performance.now() - record.startedPerf);
                    }
                    if (typeof evt.text === 'string') record.deltaText += evt.text;
                  }
                  if (evt.type === 'done') record.sawDone = true;
                  if (evt.type === 'turn.result' || evt.type === 'turn.error' || evt.type === 'done') {
                    record.sawTerminal = true;
                  }
                }
              };
              const wrapStream = (sourceResponse, record, mode) => {
                const reader = sourceResponse.body.getReader();
                const decoder = new TextDecoder();
                let buffer = '';
                let closed = false;
                const stream = new ReadableStream({
                  async pull(controller) {
                    try {
                      const { value, done } = await reader.read();
                      if (done) {
                        if (!record.endedAt) {
                          record.endedAt = Date.now();
                          record.durationMs = Math.round(performance.now() - record.startedPerf);
                        }
                        if (!closed) { closed = true; controller.close(); }
                        return;
                      }
                      if (value) {
                        if (record.firstChunkAt === null) {
                          record.firstChunkAt = Date.now();
                          record.firstChunkMs = Math.round(performance.now() - record.startedPerf);
                        }
                        record.chunkCount += 1;
                        record.bytes += value.length || 0;
                        buffer += decoder.decode(value, { stream: true });
                        buffer = buffer.replace(/\r\n/g, '\n');
                        let idx = buffer.indexOf('\n\n');
                        while (idx !== -1) {
                          const frame = buffer.slice(0, idx);
                          buffer = buffer.slice(idx + 2);
                          parseEvents(record, frame);
                          idx = buffer.indexOf('\n\n');
                        }
                      }
                      if (record.eventIds.length) {
                        record.lastEventId = record.eventIds[record.eventIds.length - 1];
                      }
                      if (record.sawTextDelta && record.firstTokenMs === null) {
                        record.firstTokenMs = record.firstTextDeltaMs;
                      }
                      controller.enqueue(value);
                      if (
                        mode === 'chat' &&
                        window.__qaFaultControl.sseCutAfterTextDelta &&
                        record.sawTextDelta &&
                        !record.injectedCut
                      ) {
                        record.injectedCut = true;
                        record.cutReason = 'qa_browser_fetch_stream_disconnect_after_first_text_delta';
                        record.cutBeforeDone = !record.sawDone;
                        window.__qaFaultControl.sseCutAfterTextDelta = false;
                        record.endedAt = Date.now();
                        record.durationMs = Math.round(performance.now() - record.startedPerf);
                        try { await reader.cancel(); } catch (err) { record.cancelError = String(err); }
                        if (!closed) { closed = true; controller.close(); }
                      }
                    } catch (err) {
                      record.error = String(err);
                      if (!record.endedAt) {
                        record.endedAt = Date.now();
                        record.durationMs = Math.round(performance.now() - record.startedPerf);
                      }
                      if (String(err).toLowerCase().includes('abort')) {
                        record.aborted = true;
                        record.abortReason = String(err);
                      }
                      if (!closed) {
                        closed = true;
                        try { controller.error(err); } catch (err2) { record.controllerError = String(err2); }
                      }
                    }
                  },
                  cancel(reason) {
                    record.cancelledByClient = String(reason || '');
                    try { reader.cancel(reason); } catch (err) { record.cancelError = String(err); }
                  },
                });
                return new Response(stream, {
                  status: sourceResponse.status,
                  statusText: sourceResponse.statusText,
                  headers: sourceResponse.headers,
                });
              };
              window.fetch = async (...args) => {
                const url = typeof args[0] === 'string' ? args[0] : (args[0] && args[0].url) || '';
                const urlStr = String(url);
                const isChatStream = urlStr.includes('/api/v1/chat/stream');
                const turnMatch = urlStr.match(/\/api\/v1\/conversations\/([^/]+)\/turns\/([^/]+)\/events/);
                const isTurnEvents = Boolean(turnMatch);
                const startedPerf = performance.now();
                const response = await origFetch(...args);
                if (!isChatStream && !isTurnEvents) return response;
                const record = {
                  url: urlStr,
                  startedAt: Date.now(),
                  startedPerf,
                  status: response.status,
                  firstChunkAt: null,
                  firstChunkMs: null,
                  firstTextDeltaAt: null,
                  firstTextDeltaMs: null,
                  firstTokenMs: null,
                  sawTextDelta: false,
                  sawTerminal: false,
                  sawDone: false,
                  endedAt: null,
                  durationMs: null,
                  chunkCount: 0,
                  bytes: 0,
                  eventIds: [],
                  eventTypes: [],
                  deltaText: '',
                  injectedCut: false,
                  cutBeforeDone: null,
                  conversationId: turnMatch ? turnMatch[1] : null,
                  turnId: turnMatch ? turnMatch[2] : null,
                  since: null,
                };
                if (isTurnEvents) {
                  try {
                    const parsedUrl = new URL(urlStr, window.location.origin);
                    const sinceRaw = parsedUrl.searchParams.get('since');
                    record.since = sinceRaw === null ? null : Number(sinceRaw);
                  } catch (err) {
                    record.urlParseError = String(err);
                  }
                  window.__qaTurnEventStreams.push(record);
                } else {
                  window.__qaSseMetrics.push(record);
                }
                try {
                  return wrapStream(response, record, isChatStream ? 'chat' : 'turn_events');
                } catch (err) {
                  record.error = String(err);
                  return response;
                }
              };
            })();
            """
        )
        page.on(
            "console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        observer_api: httpx.Client | None = None
        page.on(
            "request",
            lambda req: (
                network_requests.append(
                    {
                        "method": req.method,
                        "url": req.url,
                        "resource_type": req.resource_type,
                    }
                )
                if "/api/v1/" in req.url
                else None
            ),
        )
        try:
            timeout_ms = int(float(version.timeout_seconds or 180) * 1000)
            page.goto(environment.base_url, wait_until="domcontentloaded", timeout=timeout_ms)
            # 真实前端登录
            if page.locator('input[autocomplete="username"]').count() > 0:
                page.locator('input[autocomplete="username"]').first.fill(email)
                page.locator('input[type="password"]').first.fill(password)
                page.get_by_role("button", name="登录").click()
            page.wait_for_selector(".nx-workspace", timeout=timeout_ms)
            page.wait_for_selector(".nx-composer textarea, textarea", timeout=timeout_ms)
            if event_cb is not None:
                event_cb("browser.login", {"email": email, "url": page.url})
            # observer API 使用浏览器登录后的同一 Cookie 之外，再用独立 observer 账号复制会话更清晰
            candidate_client = httpx.Client(
                base_url=environment.base_url, timeout=30.0, follow_redirects=True
            )
            try:
                resp = candidate_client.post(
                    "/api/v1/auth/login",
                    json={"email": observer_email, "password": observer_password},
                )
                if resp.status_code == 200:
                    observer_api = candidate_client
                else:
                    candidate_client.close()
            except Exception:
                candidate_client.close()
            steps = list(version.steps or [])
            for index, step in enumerate(steps):
                if cancel_check is not None and cancel_check():
                    raise CaseExecutionError("测试批次已取消", category="cancelled")
                if step.get("new_conversation"):
                    new_btn = page.locator(".nx-sidebar .nx-new-chat, .nx-new-chat").first
                    if new_btn.count() and new_btn.is_visible():
                        new_btn.click()
                        page.wait_for_timeout(200)
                content = str(step.get("input") or step.get("content") or "").strip()
                if not content:
                    continue
                client_request_id = str(step.get("client_request_id") or uuid.uuid4().hex)
                trace_id = f"qa-{run_id[:8]}-{case_id[:8]}-{index + 1}-{uuid.uuid4().hex[:8]}"
                context.set_extra_http_headers({"X-Trace-ID": trace_id})
                if event_cb is not None:
                    event_cb(
                        "browser.action",
                        {"step": index + 1, "action": "send_message", "input": content},
                    )
                textarea = page.locator(".nx-composer textarea, textarea").first
                textarea.wait_for(state="visible", timeout=timeout_ms)
                # 等待上一步发送完成，发送按钮不再 loading/disabled
                page.wait_for_timeout(150)
                textarea.fill(content)
                send_btn = page.locator('button[aria-label="发送"]')
                send_btn.wait_for(state="visible", timeout=timeout_ms)
                if send_btn.is_disabled() or textarea.is_disabled():
                    raise CaseExecutionError(
                        "测试账号无法发送消息：请检查该账号的模型配置与角色权限",
                        category="environment_account_not_ready",
                    )
                page.wait_for_function(
                    "() => { const b=document.querySelector('button[aria-label=\\\"发送\\\"]'); return b && !b.disabled && !b.classList.contains('ant-btn-loading'); }",
                    timeout=timeout_ms,
                )
                started = time.time()
                try:
                    sse_index_before = int(
                        page.evaluate("() => (window.__qaSseMetrics || []).length")
                    )
                    turn_events_index_before = int(
                        page.evaluate("() => (window.__qaTurnEventStreams || []).length")
                    )
                except Exception:
                    sse_index_before = 0
                    turn_events_index_before = 0
                if step.get("sse_disconnect_after_text_delta"):
                    page.evaluate(
                        "() => { window.__qaFaultControl = window.__qaFaultControl || {}; window.__qaFaultControl.sseCutAfterTextDelta = true; }"
                    )
                with page.expect_request(
                    lambda req: "/api/v1/chat/stream" in req.url and req.method == "POST",
                    timeout=min(20000, timeout_ms),
                ) as req_info:
                    send_btn.click()
                request = req_info.value
                try:
                    post_body = request.post_data_json or {}
                except Exception:
                    post_body = {}
                client_request_id = str(post_body.get("client_request_id") or client_request_id)
                # 等待 NEXUS 只读观测链路终态（同时处理授权按钮）
                chain: dict[str, Any] | None = None
                observation_status = "unavailable"
                cancel_sent = False
                deadline = time.time() + float(version.timeout_seconds or 180)
                while time.time() < deadline:
                    if cancel_check is not None and cancel_check():
                        raise CaseExecutionError("测试批次已取消", category="cancelled")
                    if observer_api is not None:
                        try:
                            obs_resp = observer_api.get(
                                f"/api/v1/qa/observability/v1/requests/{client_request_id}",
                                headers={"X-Trace-ID": trace_id},
                            )
                            if obs_resp.status_code == 200:
                                chain = obs_resp.json()
                                observation_status = "observed"
                                state = (chain.get("terminal") or {}).get("state")
                                if (
                                    step.get("cancel_after_ms")
                                    and not cancel_sent
                                    and observer_api is not None
                                ):
                                    idn = chain.get("identity") or {}
                                    c_turn = idn.get("turn_id")
                                    c_conv = idn.get("conversation_id")
                                    elapsed_ms = (time.time() - started) * 1000
                                    if (
                                        c_turn
                                        and c_conv
                                        and elapsed_ms >= int(step["cancel_after_ms"])
                                    ):
                                        observer_api.post(
                                            f"/api/v1/conversations/{c_conv}/turns/{c_turn}/cancel"
                                        )
                                        cancel_sent = True
                                if state in TERMINAL_STATES:
                                    break
                                if state == "waiting_authorization":
                                    approve_btn = page.get_by_role("button", name="授权并继续")
                                    if approve_btn.count() and approve_btn.first.is_visible():
                                        approve_btn.first.click()
                                    else:
                                        turn_id = (chain.get("identity") or {}).get("turn_id")
                                        conv_id = (chain.get("identity") or {}).get(
                                            "conversation_id"
                                        )
                                        approval = (chain.get("tasks") or {}).get(
                                            "intelligence", {}
                                        ).get("approval") or {}
                                        if turn_id and conv_id and approval:
                                            observer_api.post(
                                                f"/api/v1/conversations/{conv_id}/turns/{turn_id}/actions",
                                                json={
                                                    "client_request_id": uuid.uuid4().hex,
                                                    "type": "approve",
                                                    "plan_version": approval.get("plan_version", 1),
                                                    "tools": approval.get("required_tools") or [],
                                                },
                                            )
                            elif obs_resp.status_code == 404:
                                observation_status = "missing"
                        except Exception:
                            pass
                    page.wait_for_timeout(500)
                if step.get("sse_disconnect_after_text_delta"):
                    reconnect_deadline = time.time() + min(
                        20.0, float(version.timeout_seconds or 180)
                    )
                    while time.time() < reconnect_deadline:
                        try:
                            recovery_state = page.evaluate(
                                """(sseStart, turnStart) => {
                                  const chats = (window.__qaSseMetrics || []).slice(sseStart);
                                  const streams = (window.__qaTurnEventStreams || []).slice(turnStart);
                                  return {
                                    cut: chats.some((item) => item.injectedCut === true),
                                    resumed: streams.some(
                                      (item) => typeof item.since === 'number' && item.since > 0 && item.sawTerminal === true
                                    ),
                                  };
                                }""",
                                sse_index_before,
                                turn_events_index_before,
                            )
                            if recovery_state.get("cut") and recovery_state.get("resumed"):
                                break
                        except Exception:
                            pass
                        page.wait_for_timeout(300)
                # 等待页面显示最终回复
                try:
                    page.wait_for_timeout(600)
                    page.wait_for_function(
                        "() => document.querySelectorAll('.nx-msg-assistant .nx-presentation-message, .nx-msg-assistant .nx-bubble').length > 0",
                        timeout=min(8000, timeout_ms),
                    )
                except Exception:
                    pass
                assistant_count = page.locator(".nx-msg-assistant").count()
                last_text = ""
                if assistant_count:
                    last_text = page.locator(".nx-msg-assistant").last.inner_text()
                screenshot_path = case_dir / f"step-{index + 1}.png"
                page.screenshot(path=str(screenshot_path), full_page=False)
                artifacts.append(
                    {
                        "kind": "screenshot",
                        "name": f"step-{index + 1}.png",
                        "path": str(screenshot_path),
                        "content_type": "image/png",
                    }
                )
                obs_path = case_dir / f"observability-step-{index + 1}.json"
                if chain is not None:
                    _write_json(obs_path, chain)
                    artifacts.append(
                        {
                            "kind": "observability_json",
                            "name": f"step-{index + 1}-observability.json",
                            "path": str(obs_path),
                            "content_type": "application/json",
                        }
                    )
                conversation_id = (chain or {}).get("identity", {}).get(
                    "conversation_id"
                ) or conversation_id
                try:
                    all_chat_streams = page.evaluate("() => window.__qaSseMetrics || []")
                    all_turn_streams = page.evaluate(
                        "() => window.__qaTurnEventStreams || []"
                    )
                except Exception:
                    all_chat_streams = []
                    all_turn_streams = []
                new_chat_streams = all_chat_streams[sse_index_before:] if isinstance(all_chat_streams, list) else []
                new_turn_streams = (
                    all_turn_streams[turn_events_index_before:]
                    if isinstance(all_turn_streams, list)
                    else []
                )
                sse_metrics = new_chat_streams[-1] if new_chat_streams else None
                idempotent_retry = None
                if step.get("browser_idempotent_retry"):
                    retry_body = dict(post_body) if isinstance(post_body, dict) else {}
                    if not retry_body:
                        retry_body = {
                            "content": content,
                            "client_request_id": client_request_id,
                            "stream_schema_version": 2,
                        }
                        if conversation_id:
                            retry_body["conversation_id"] = conversation_id
                    retry_body.setdefault("client_request_id", client_request_id)
                    retry_body.setdefault("stream_schema_version", 2)
                    primary_final = str(
                        ((chain or {}).get("final_response") or {}).get("content") or ""
                    )
                    try:
                        retry_result = page.evaluate(
                            """async (body) => {
                              const resp = await fetch('/api/v1/chat/stream', {
                                method: 'POST',
                                credentials: 'include',
                                headers: {
                                  'Content-Type': 'application/json',
                                  'Accept': 'text/event-stream',
                                },
                                body: JSON.stringify(body),
                              });
                              const text = await resp.text();
                              return { status: resp.status, text };
                            }""",
                            retry_body,
                        )
                        retry_events: list[dict[str, Any]] = []
                        for frame in str(retry_result.get("text") or "").split("\n\n"):
                            for line in frame.splitlines():
                                if not line.startswith("data:"):
                                    continue
                                raw = line[5:].strip()
                                if not raw:
                                    continue
                                try:
                                    parsed = json.loads(raw)
                                except ValueError:
                                    continue
                                if isinstance(parsed, dict):
                                    retry_events.append(parsed)
                        done_event = next(
                            (
                                item
                                for item in reversed(retry_events)
                                if item.get("type") == "done"
                            ),
                            None,
                        )
                        retry_reply = str(
                            ((done_event or {}).get("reply") or {}).get("content") or ""
                        )
                        idempotent_retry = {
                            "same_client_request_id": True,
                            "request_client_request_id": retry_body.get("client_request_id"),
                            "status": retry_result.get("status"),
                            "events_count": len(retry_events),
                            "done_present": done_event is not None,
                            "reply_content": retry_reply,
                            "primary_reply_content": primary_final,
                            "same_as_primary": bool(retry_reply)
                            and retry_reply == primary_final,
                            "event_types": [
                                str(item.get("type") or "") for item in retry_events[-20:]
                            ],
                        }
                    except Exception as exc:  # noqa: BLE001
                        idempotent_retry = {
                            "same_client_request_id": True,
                            "request_client_request_id": retry_body.get("client_request_id"),
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                server_history = None
                if (
                    observer_api is not None
                    and conversation_id
                    and (
                        step.get("sse_disconnect_after_text_delta")
                        or step.get("reload_after")
                        or step.get("browser_idempotent_retry")
                    )
                ):
                    try:
                        hist_resp = observer_api.get(
                            f"/api/v1/conversations/{conversation_id}"
                        )
                        if hist_resp.status_code == 200:
                            detail = hist_resp.json()
                            messages = list(detail.get("messages") or [])
                            assistant_messages = [
                                item for item in messages if item.get("role") == "assistant"
                            ]
                            user_messages = [
                                item for item in messages if item.get("role") == "user"
                            ]
                            server_history = {
                                "conversation_id": conversation_id,
                                "message_count": len(messages),
                                "user_messages": len(user_messages),
                                "assistant_messages": len(assistant_messages),
                                "latest_assistant_content": str(
                                    (assistant_messages[-1] or {}).get("content") or ""
                                )
                                if assistant_messages
                                else "",
                                "message_ids": [str(item.get("id")) for item in messages],
                                "pending": bool(detail.get("pending")),
                            }
                        else:
                            server_history = {
                                "status": hist_resp.status_code,
                                "error": "读取会话历史失败",
                            }
                    except Exception as exc:  # noqa: BLE001
                        server_history = {"error": f"{type(exc).__name__}: {exc}"}
                step_record = {
                    "step_index": index,
                    "input": content,
                    "execution_mode": "browser",
                    "client_request_id": client_request_id,
                    "trace_id": trace_id,
                    "conversation_id": conversation_id,
                    "turn_id": (chain or {}).get("identity", {}).get("turn_id"),
                    "request_id": (chain or {}).get("identity", {}).get("request_id"),
                    "chain": chain,
                    "observation_status": observation_status,
                    "duration_ms": round((time.time() - started) * 1000),
                    "browser": {
                        "assistant_messages": assistant_count,
                        "last_assistant_text": last_text,
                        "console_errors": list(console_errors),
                        "page_errors": list(page_errors),
                        "url": page.url,
                        "screenshot": str(screenshot_path),
                        "sse": sse_metrics,
                        "chat_streams": new_chat_streams,
                        "turn_event_streams": new_turn_streams,
                        "idempotent_retry": idempotent_retry,
                        "server_history": server_history,
                    },
                }
                step_results.append(step_record)
                if event_cb is not None:
                    event_cb(
                        "browser.response",
                        {
                            "step": index + 1,
                            "client_request_id": client_request_id,
                            "terminal": (chain or {}).get("terminal"),
                            "assistant_count": assistant_count,
                        },
                    )
                if step.get("reload_after_sse_verify"):
                    page.reload(wait_until="domcontentloaded", timeout=timeout_ms)
                    page.wait_for_selector(".nx-workspace", timeout=timeout_ms)
                    page.wait_for_timeout(900)
                    hist_count = page.locator(".nx-msg-assistant").count()
                    hist_text = ""
                    if hist_count:
                        hist_text = page.locator(".nx-msg-assistant").last.inner_text()
                    hist_shot = case_dir / f"step-{index + 1}-after-history-reload.png"
                    page.screenshot(path=str(hist_shot), full_page=False)
                    artifacts.append(
                        {
                            "kind": "screenshot",
                            "name": f"step-{index + 1}-after-history-reload.png",
                            "path": str(hist_shot),
                            "content_type": "image/png",
                        }
                    )
                    step_record["browser"]["history_after_reload"] = {
                        "url": page.url,
                        "assistant_messages": hist_count,
                        "last_assistant_text": hist_text,
                        "screenshot": str(hist_shot),
                    }
                if step.get("reload_after"):
                    page.reload(wait_until="domcontentloaded", timeout=timeout_ms)
                    page.wait_for_selector(".nx-workspace", timeout=timeout_ms)
                    page.wait_for_timeout(800)
                    reload_assistant_count = page.locator(".nx-msg-assistant").count()
                    reload_last_text = ""
                    if reload_assistant_count:
                        reload_last_text = page.locator(".nx-msg-assistant").last.inner_text()
                    reload_shot = case_dir / f"step-{index + 1}-after-reload.png"
                    page.screenshot(path=str(reload_shot), full_page=False)
                    artifacts.append(
                        {
                            "kind": "screenshot",
                            "name": f"step-{index + 1}-after-reload.png",
                            "path": str(reload_shot),
                            "content_type": "image/png",
                        }
                    )
                    step_record["browser"]["reload_evidence"] = {
                        "url": page.url,
                        "assistant_messages": reload_assistant_count,
                        "last_assistant_text": reload_last_text,
                        "screenshot": str(reload_shot),
                    }
                if (
                    step.get("cancel_after_ms")
                    and not cancel_sent
                    and observer_api is not None
                    and chain
                ):
                    turn_id = (chain.get("identity") or {}).get("turn_id")
                    conv_id = (chain.get("identity") or {}).get("conversation_id")
                    if turn_id and conv_id:
                        observer_api.post(f"/api/v1/conversations/{conv_id}/turns/{turn_id}/cancel")
            try:
                all_sse_metrics = page.evaluate("() => window.__qaSseMetrics || []")
            except Exception:
                all_sse_metrics = []
            sse_path = case_dir / "sse-metrics.json"
            _write_json(sse_path, all_sse_metrics)
            artifacts.append(
                {
                    "kind": "sse_metrics",
                    "name": "sse-metrics.json",
                    "path": str(sse_path),
                    "content_type": "application/json",
                }
            )
            try:
                all_turn_event_streams = page.evaluate("() => window.__qaTurnEventStreams || []")
            except Exception:
                all_turn_event_streams = []
            reconnect_path = case_dir / "reconnect-metrics.json"
            _write_json(reconnect_path, all_turn_event_streams)
            artifacts.append(
                {
                    "kind": "reconnect_metrics",
                    "name": "reconnect-metrics.json",
                    "path": str(reconnect_path),
                    "content_type": "application/json",
                }
            )
            trace_path = case_dir / "playwright-trace.zip"
            tracing.stop(path=str(trace_path))
            artifacts.append(
                {
                    "kind": "playwright_trace",
                    "name": "playwright-trace.zip",
                    "path": str(trace_path),
                    "content_type": "application/zip",
                }
            )
            network_path = case_dir / "network-summary.json"
            _write_json(network_path, network_requests[-200:])
            artifacts.append(
                {
                    "kind": "network_summary",
                    "name": "network-summary.json",
                    "path": str(network_path),
                    "content_type": "application/json",
                }
            )
            console_path = case_dir / "console.json"
            _write_json(
                console_path,
                {"console_errors": console_errors, "page_errors": page_errors},
            )
            artifacts.append(
                {
                    "kind": "console",
                    "name": "console.json",
                    "path": str(console_path),
                    "content_type": "application/json",
                }
            )
            return {
                "steps": step_results,
                "artifacts": artifacts,
                "console_errors": console_errors,
                "page_errors": page_errors,
                "duration_ms": round((time.time() - started_case) * 1000),
            }
        finally:
            if observer_api is not None:
                observer_api.close()
            try:
                context.close()
            except Exception:
                pass
            browser.close()
