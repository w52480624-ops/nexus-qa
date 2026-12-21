"""NEXUS QA 只读观测 / API 客户端（不使用 NEXUS 数据库）。"""

from __future__ import annotations

from typing import Any

import httpx


class NexusClientError(RuntimeError):
    pass


class NexusApiClient:
    def __init__(self, base_url: str, *, timeout: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(base_url=self.base_url, timeout=timeout, follow_redirects=True)

    def close(self) -> None:
        self.client.close()

    def login(self, email: str, password: str) -> dict[str, Any]:
        response = self.client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        if response.status_code != 200:
            raise NexusClientError(
                f"NEXUS 登录失败: HTTP {response.status_code} {response.text[:200]}"
            )
        return response.json()

    def me(self) -> dict[str, Any]:
        response = self.client.get("/api/v1/auth/me")
        if response.status_code != 200:
            raise NexusClientError(f"读取 NEXUS 当前用户失败: HTTP {response.status_code}")
        return response.json()

    def health(self) -> dict[str, Any]:
        response = self.client.get("/api/v1/health")
        response.raise_for_status()
        return response.json()

    def observability(
        self,
        client_request_id: str,
        *,
        trace_id: str | None = None,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        params = {"conversation_id": conversation_id} if conversation_id else None
        headers = {"X-Trace-ID": trace_id} if trace_id else None
        response = self.client.get(
            f"/api/v1/qa/observability/v1/requests/{client_request_id}",
            params=params,
            headers=headers,
        )
        if response.status_code == 404:
            raise NexusClientError("NEXUS QA 观测接口不可用或未找到请求")
        if response.status_code != 200:
            raise NexusClientError(
                f"读取 NEXUS 观测链路失败: HTTP {response.status_code} {response.text[:200]}"
            )
        return response.json()

    def stream_chat(
        self,
        content: str,
        *,
        client_request_id: str,
        conversation_id: str | None = None,
        trace_id: str | None = None,
        timeout: float = 180.0,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "content": content,
            "client_request_id": client_request_id,
            "stream_schema_version": 2,
        }
        if conversation_id:
            body["conversation_id"] = conversation_id
        headers = {"Accept": "text/event-stream", "X-Trace-ID": trace_id or client_request_id}
        events: list[dict[str, Any]] = []
        with self.client.stream(
            "POST", "/api/v1/chat/stream", json=body, headers=headers, timeout=timeout
        ) as response:
            if response.status_code != 200:
                text = response.read().decode("utf-8", errors="replace")[:300]
                raise NexusClientError(f"NEXUS 流式接口错误 HTTP {response.status_code}: {text}")
            buffer = ""
            for chunk in response.iter_text():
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
                            import json

                            events.append(json.loads(raw))
                        except Exception:
                            continue
        done = next((e for e in reversed(events) if e.get("type") == "done"), None)
        return {
            "events": events,
            "done": done,
            "conversation_id": (done or {}).get("conversation_id")
            or next((e.get("conversation_id") for e in events if e.get("conversation_id")), None),
            "reply": (done or {}).get("reply"),
            "user_message": (done or {}).get("user_message"),
        }

    def get_turn(self, conversation_id: str, turn_id: str) -> dict[str, Any]:
        response = self.client.get(f"/api/v1/conversations/{conversation_id}/turns/{turn_id}")
        if response.status_code != 200:
            raise NexusClientError(f"读取 Turn 失败: HTTP {response.status_code}")
        return response.json()

    def approve_turn(
        self,
        conversation_id: str,
        turn_id: str,
        *,
        plan_version: int,
        tools: list[str],
        client_request_id: str,
    ) -> dict[str, Any]:
        response = self.client.post(
            f"/api/v1/conversations/{conversation_id}/turns/{turn_id}/actions",
            json={
                "client_request_id": client_request_id,
                "type": "approve",
                "plan_version": plan_version,
                "tools": tools,
            },
        )
        if response.status_code != 200:
            raise NexusClientError(
                f"Turn 授权失败: HTTP {response.status_code} {response.text[:200]}"
            )
        return response.json()

    def cancel_turn(self, conversation_id: str, turn_id: str) -> dict[str, Any]:
        response = self.client.post(
            f"/api/v1/conversations/{conversation_id}/turns/{turn_id}/cancel"
        )
        if response.status_code != 200:
            raise NexusClientError(
                f"Turn 取消失败: HTTP {response.status_code} {response.text[:200]}"
            )
        return response.json()
