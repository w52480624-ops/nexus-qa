#!/usr/bin/env python3
"""Conversation 36 场景隔离 QA 替身：本地只读监控 MCP + 本地制度知识库。

严格隔离：
- 只绑定 127.0.0.1，只读取本地合成 fixture JSON，不连接任何外部网络/正式数据库/正式知识库；
- 故障模式由本地模式文件控制（healthy / partial_timeout / empty_malformed），仅作用于隔离 QA 目标。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path("/Users/wangchao/nexus-qa")
DEFAULT_DATA = ROOT / "docs/evidence/orchestration-36-pr21-20261227/fixtures/standin_data.json"
MODE_FILE = Path(os.environ.get("QA36_MODE_FILE", "/tmp/qa36_standin_mode.txt"))


def current_mode() -> str:
    try:
        return (MODE_FILE.read_text().strip() or "healthy").lower()
    except OSError:
        return "healthy"


def tool_schemas(data: dict) -> list[dict]:
    descriptions = data.get("tools", {})
    return [
        {
            "name": name,
            "description": desc,
            "inputSchema": {"type": "object", "properties": {}},
        }
        for name, desc in descriptions.items()
    ]


def _server_by_id(data: dict, instance_id: str) -> dict | None:
    return next((item for item in data["servers"] if item["instance_id"] == instance_id), None)


def _health(item: dict, thresholds: dict) -> dict:
    reasons: list[str] = []
    level = "healthy"
    cpu = item.get("cpu_usage")
    mem = item.get("memory_usage")
    disk = item.get("disk_usage")
    if cpu is not None:
        if cpu >= thresholds["cpu_critical"]:
            reasons.append(f"CPU {cpu}% ≥ 严重阈值 {thresholds['cpu_critical']}%")
            level = "critical"
        elif cpu >= thresholds["cpu_warning"]:
            reasons.append(f"CPU {cpu}% ≥ 警告阈值 {thresholds['cpu_warning']}%")
            level = "warning" if level == "healthy" else level
    if mem is not None:
        if mem >= thresholds["memory_critical"]:
            reasons.append(f"内存 {mem}% ≥ 严重阈值 {thresholds['memory_critical']}%")
            level = "critical"
        elif mem >= thresholds["memory_warning"]:
            reasons.append(f"内存 {mem}% ≥ 警告阈值 {thresholds['memory_warning']}%")
            level = "warning" if level == "healthy" else level
    if disk is not None:
        if disk >= thresholds["disk_critical"]:
            reasons.append(f"磁盘 {disk}% ≥ 严重阈值 {thresholds['disk_critical']}%")
            level = "critical"
        elif disk >= thresholds["disk_warning"]:
            reasons.append(f"磁盘 {disk}% ≥ 警告阈值 {thresholds['disk_warning']}%")
            level = "warning" if level == "healthy" else level
    if disk is None:
        reasons.append("磁盘指标缺失（采集任务部分失败），需人工确认")
        if level == "healthy":
            level = "unknown"
    return {
        "instance_id": item["instance_id"],
        "instance_name": item["name"],
        "region": item["region"],
        "health": level,
        "thresholds": thresholds,
        "reasons": reasons,
        "collected_at": item.get("collected_at"),
        "notes": item.get("notes"),
    }


def _partial_subset(data: dict) -> tuple[list[dict], str]:
    available = [item for item in data["servers"] if item["instance_id"] != "i-qa0005"][:4]
    notes = "部分服务器采集超时：i-qa0004、i-qa0005 未返回完整最新指标（上游 MCP 模拟部分失败）；其余数据可用。"
    return available, notes


def call_tool(name: str, arguments: dict, data: dict) -> tuple[str | None, str | None]:
    mode = current_mode()
    if mode == "empty_malformed":
        if name in {"get_server_latest_metrics", "get_server_health", "get_server_alerts"}:
            return None, "MALFORMED_DATA,server_metrics=["
        if name == "get_server_list":
            return None, ""
    if mode == "partial_timeout" and name == "get_server_alerts":
        return "upstream MCP timeout while fetching alerts (QA simulated)", None
    servers = list(data["servers"])
    thresholds = data["thresholds"]
    data_time = data["data_time"]
    instance_id = str(arguments.get("instance_id") or "").strip()
    if mode == "partial_timeout" and name in {
        "get_server_latest_metrics",
        "get_server_health",
        "get_server_alerts",
        "get_top_resource_usage",
    }:
        available, note = _partial_subset(data)
        if name == "get_server_latest_metrics":
            return None, json.dumps(
                {
                    "data_time": data_time,
                    "covered": len(available),
                    "total": len(servers),
                    "servers": available,
                    "notes": note,
                },
                ensure_ascii=False,
            )
        if name == "get_server_health":
            return None, json.dumps(
                {
                    "data_time": data_time,
                    "covered": len(available),
                    "total": len(servers),
                    "servers": [_health(item, thresholds) for item in available],
                    "notes": note,
                },
                ensure_ascii=False,
            )
        if name == "get_top_resource_usage":
            metric = str(arguments.get("metric") or "disk_usage")
            ordered = sorted(
                [item for item in available if item.get(metric) is not None],
                key=lambda item: float(item[metric]),
                reverse=True,
            )
            return None, json.dumps(
                {"metric": metric, "covered": len(ordered), "total": len(servers), "ranking": ordered, "notes": note},
                ensure_ascii=False,
            )
    if name == "get_server_list":
        keyword = str(arguments.get("keyword") or "").strip().lower()
        page = max(1, int(arguments.get("page") or 1))
        page_size = max(1, min(int(arguments.get("page_size") or 20), 50))
        filtered = [
            item
            for item in servers
            if not keyword
            or keyword in item["name"].lower()
            or keyword in item["instance_id"].lower()
            or keyword in item["region"].lower()
        ]
        start = (page - 1) * page_size
        items = filtered[start : start + page_size]
        return None, json.dumps(
            {
                "data_time": data_time,
                "page": page,
                "page_size": page_size,
                "total": len(filtered),
                "has_more": start + page_size < len(filtered),
                "servers": [
                    {
                        key: item[key]
                        for key in ("instance_id", "name", "region", "os")
                    }
                    for item in items
                ],
            },
            ensure_ascii=False,
        )
    if name == "get_server_detail":
        item = _server_by_id(data, instance_id)
        if item is None:
            return None, json.dumps({"error": "server_not_found", "instance_id": instance_id, "available": [s["instance_id"] for s in servers]}, ensure_ascii=False)
        return None, json.dumps(
            {
                "data_time": data_time,
                "server": item,
                "health": _health(item, thresholds),
                "alerts": [a for a in data["alerts"] if a["instance_id"] == instance_id],
                "history": data["history"].get(instance_id, []),
            },
            ensure_ascii=False,
        )
    if name == "get_server_latest_metrics":
        selected = [item for item in servers if not instance_id or item["instance_id"] == instance_id]
        return None, json.dumps(
            {
                "data_time": data_time,
                "covered": len(selected),
                "total": len(servers) if not instance_id else len(selected),
                "servers": selected,
                "notes": "instance_id 留空时返回全部服务器；磁盘缺失项已显式标注。",
            },
            ensure_ascii=False,
        )
    if name == "get_server_health":
        selected = [item for item in servers if not instance_id or item["instance_id"] == instance_id]
        return None, json.dumps(
            {
                "data_time": data_time,
                "thresholds": thresholds,
                "covered": len(selected),
                "total": len(servers) if not instance_id else len(selected),
                "servers": [_health(item, thresholds) for item in selected],
                "notes": "阈值：CPU 80/90，内存 75/85，磁盘 80/90；90.0 为边界值（不满足 >90）；缺失指标需人工确认。",
            },
            ensure_ascii=False,
        )
    if name == "get_server_alerts":
        alerts = [a for a in data["alerts"] if not instance_id or a["instance_id"] == instance_id]
        return None, json.dumps(
            {"data_time": data_time, "total": len(alerts), "alerts": alerts},
            ensure_ascii=False,
        )
    if name == "get_all_alerts":
        page = max(1, int(arguments.get("page") or 1))
        page_size = max(1, min(int(arguments.get("page_size") or 20), 50))
        alerts = data["alerts"]
        start = (page - 1) * page_size
        return None, json.dumps(
            {
                "data_time": data_time,
                "page": page,
                "page_size": page_size,
                "total": len(alerts),
                "has_more": start + page_size < len(alerts),
                "alerts": alerts[start : start + page_size],
            },
            ensure_ascii=False,
        )
    if name == "get_server_metrics_history":
        if not instance_id:
            return None, json.dumps(
                {
                    "data_time": data_time,
                    "available_instance_ids": list(data["history"].keys()),
                    "history": data["history"],
                },
                ensure_ascii=False,
            )
        points = data["history"].get(instance_id, [])
        return None, json.dumps(
            {"data_time": data_time, "instance_id": instance_id, "points": points},
            ensure_ascii=False,
        )
    if name == "get_monitor_overview":
        by_health = {"healthy": 0, "warning": 0, "critical": 0, "unknown": 0}
        for item in servers:
            by_health[_health(item, thresholds)["health"]] += 1
        firing = [a for a in data["alerts"] if a["status"] == "firing"]
        return None, json.dumps(
            {
                "data_time": data_time,
                "server_count": len(servers),
                "alerts_firing": len(firing),
                "health_counts": by_health,
                "collection": {"total": len(servers), "partial": 1, "missing_disk": ["i-qa0005"]},
            },
            ensure_ascii=False,
        )
    if name == "get_top_resource_usage":
        metric = str(arguments.get("metric") or "disk_usage")
        if metric not in {"cpu_usage", "memory_usage", "disk_usage"}:
            return None, json.dumps({"error": "unsupported_metric", "supported": ["cpu_usage", "memory_usage", "disk_usage"]}, ensure_ascii=False)
        missing = [item["instance_id"] for item in servers if item.get(metric) is None]
        ordered = sorted(
            [item for item in servers if item.get(metric) is not None],
            key=lambda item: float(item[metric]),
            reverse=True,
        )
        return None, json.dumps(
            {
                "data_time": data_time,
                "metric": metric,
                "covered": len(ordered),
                "total": len(servers),
                "missing": missing,
                "ranking": [
                    {"instance_id": item["instance_id"], "name": item["name"], "value": item[metric]}
                    for item in ordered
                ],
            },
            ensure_ascii=False,
        )
    if name == "get_collection_status":
        logs = [
            {"instance_id": item["instance_id"], "status": "ok" if item.get("disk_usage") is not None else "partial", "last_success": data_time}
            for item in servers
        ]
        return None, json.dumps({"data_time": data_time, "collection": logs}, ensure_ascii=False)
    if name == "get_metric_dictionary":
        return None, json.dumps(
            {
                "metrics": [
                    {"code": "cpu_usage", "name": "CPU 使用率", "unit": "%", "warning": thresholds["cpu_warning"], "critical": thresholds["cpu_critical"]},
                    {"code": "memory_usage", "name": "内存使用率", "unit": "%", "warning": thresholds["memory_warning"], "critical": thresholds["memory_critical"]},
                    {"code": "disk_usage", "name": "磁盘使用率", "unit": "%", "warning": thresholds["disk_warning"], "critical": thresholds["disk_critical"]},
                ]
            },
            ensure_ascii=False,
        )
    return None, json.dumps({"error": "unknown_tool", "tool": name}, ensure_ascii=False)


class MCPHandler(BaseHTTPRequestHandler):
    data: dict = {}
    server_version = "QA36StandinMCP/1.0"

    def log_message(self, fmt, *args):  # noqa: A003
        sys.stdout.write("[mcp] " + (fmt % args) + "\n")
        sys.stdout.flush()

    def _json(self, status: int, payload: dict | None) -> None:
        body = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Mcp-Session-Id", "qa36-isolated-session")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._json(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            return
        method = payload.get("method")
        req_id = payload.get("id")
        if method == "notifications/initialized":
            self._json(202, None)
            return
        if method == "initialize":
            self._json(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "qa36-isolated-mcp", "version": "1.0"},
                    },
                },
            )
            return
        if method == "tools/list":
            self._json(200, {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tool_schemas(self.data)}})
            return
        if method == "tools/call":
            params = payload.get("params") or {}
            tool_name = str(params.get("name") or "")
            arguments = params.get("arguments") or {}
            error_text, ok_or_error = call_tool(tool_name, arguments, self.data)
            if error_text is not None and error_text.startswith("upstream MCP timeout"):
                self._json(
                    200,
                    {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": error_text}},
                )
                return
            if error_text is not None and ok_or_error is None:
                self._json(
                    200,
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": error_text}], "isError": False},
                    },
                )
                return
            self._json(
                200,
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": ok_or_error or ""}],
                        "isError": False,
                    },
                },
            )
            return
        self._json(200, {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "method not found"}})


def _bigrams(text: str) -> set[str]:
    cleaned = re.sub(r"\s+", "", str(text or "").lower())
    chars = re.findall(r"[a-z0-9\u4e00-\u9fa5]", cleaned)
    grams = {chars[i] + chars[i + 1] for i in range(max(0, len(chars) - 1))}
    if len(chars) == 1:
        grams.add(chars[0])
    return grams


def search_policies(query: str, policies: list[dict], limit: int) -> list[dict]:
    q = _bigrams(query)
    scored: list[tuple[float, dict]] = []
    for policy in policies:
        p = _bigrams(policy["title"] + policy["content"])
        if not q or not p:
            overlap = 0.0
        else:
            overlap = len(q & p) / max(1, len(q))
        if overlap <= 0:
            continue
        scored.append((overlap, policy))
    scored.sort(key=lambda item: (-item[0], item[1]["title"]))
    return [
        {
            "id": policy["id"],
            "content": policy["content"],
            "score": round(score, 4),
            "knowledge_title": policy["title"],
            "knowledge_filename": policy["title"],
        }
        for score, policy in scored[:limit]
    ]


class KBHandler(BaseHTTPRequestHandler):
    data: dict = {}
    server_version = "QA36StandinKB/1.0"

    def log_message(self, fmt, *args):  # noqa: A003
        sys.stdout.write("[kb] " + (fmt % args) + "\n")
        sys.stdout.flush()

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/health":
            self._json(200, {"status": "ok", "service": "qa36-isolated-kb"})
            return
        if path == "/api/v1/knowledge-bases":
            self._json(
                200,
                {
                    "data": [
                        {
                            "id": "qa-policy-kb",
                            "name": "QA制度知识库（合成）",
                            "description": "仅隔离 QA 使用的合成制度文档",
                            "knowledge_count": len(self.data.get("policies") or []),
                        }
                    ]
                },
            )
            return
        if path.endswith("/knowledge/folders"):
            self._json(200, {"data": {"folders": []}})
            return
        if path == "/api/v1/knowledge-bases/qa-policy-kb/knowledge":
            items = [
                {
                    "id": policy["id"],
                    "title": policy["title"],
                    "file_name": policy["title"],
                    "parse_status": "completed",
                    "file_type": "md",
                    "file_size": len(policy["content"].encode("utf-8")),
                }
                for policy in self.data.get("policies") or []
            ]
            self._json(200, {"data": items})
            return
        if path.startswith("/api/v1/knowledge/") and path.endswith("/download"):
            kid = path.split("/")[4]
            policy = next((p for p in self.data.get("policies") or [] if p["id"] == kid), None)
            if policy is None:
                self._json(404, {"error": "not_found"})
                return
            body = policy["content"].encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{policy["title"]}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._json(404, {"error": "not_found", "path": path})

    def do_POST(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except ValueError:
            self._json(400, {"error": "bad_json"})
            return
        if parsed.path == "/api/v1/knowledge-bases/qa-policy-kb/hybrid-search":
            query = str(payload.get("query_text") or "")
            limit = max(1, min(int(payload.get("match_count") or 5), 30))
            hits = search_policies(query, self.data.get("policies") or [], limit)
            self._json(200, {"data": hits})
            return
        self._json(404, {"error": "not_found", "path": parsed.path})


class ReusableServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> int:
    global MODE_FILE
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--mcp-port", type=int, default=18101)
    parser.add_argument("--kb-port", type=int, default=18100)
    parser.add_argument("--mode-file", default=str(MODE_FILE))
    args = parser.parse_args()
    MODE_FILE = Path(args.mode_file)
    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    MCPHandler.data = data
    KBHandler.data = data
    mcp = ReusableServer(("127.0.0.1", args.mcp_port), MCPHandler)
    kb = ReusableServer(("127.0.0.1", args.kb_port), KBHandler)
    threads = [
        threading.Thread(target=mcp.serve_forever, daemon=True),
        threading.Thread(target=kb.serve_forever, daemon=True),
    ]
    for thread in threads:
        thread.start()
    print(
        json.dumps(
            {
                "ok": True,
                "mcp": f"http://127.0.0.1:{args.mcp_port}/mcp",
                "kb": f"http://127.0.0.1:{args.kb_port}",
                "data": args.data,
                "mode_file": str(MODE_FILE),
            }
        ),
        flush=True,
    )
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        mcp.shutdown()
        kb.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
