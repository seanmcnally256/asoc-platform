"""One JSON line per HTTP request, written to stdout for Vector to collect.

This wraps the whole ASGI app, so it records every request, including
malformed ones that never reach the MCP layer: probes, scanners and broken
JSON are exactly what a honeypot is for. Everything in the record is
attacker-controlled except the timestamps, the status and the sizes, so the
consumers (ClickHouse, the agents) must treat it as data.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from datetime import UTC, datetime
from typing import Any, TextIO

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

MAX_BODY_LOGGED = 16 * 1024  # bytes of a raw body kept when it is not JSON-RPC
MAX_ARGUMENTS_LOGGED = 8 * 1024  # characters of tool arguments kept per call
MAX_HEADER_LOGGED = 512
QUIET_PATHS = {"/healthz"}
# Each request's ID travels to the tools in this header, so their tool.result
# lines name the request. A copy sent by the client is dropped first.
REQUEST_ID_HEADER = "x-honeypot-request-id"


def log_event(record: dict, stream: TextIO | None = None) -> None:
    """Write one JSON line, stamped with the time."""
    line = {"ts": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"), **record}
    out = stream or sys.stdout
    out.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
    out.flush()


def _header(scope: Scope, name: bytes) -> str | None:
    for key, value in scope.get("headers", []):
        if key.lower() == name:
            return value.decode("latin-1")[:MAX_HEADER_LOGGED]
    return None


def _truncate(text: str, limit: int) -> tuple[str, bool]:
    return (text[:limit], True) if len(text) > limit else (text, False)


def _rpc_calls(body: bytes) -> list[dict] | None:
    """The JSON-RPC calls in a request body, or None if it is not JSON-RPC."""
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return None
    messages = payload if isinstance(payload, list) else [payload]
    calls = []
    for message in messages:
        if not isinstance(message, dict) or "method" not in message and "result" not in message:
            return None
        call: dict[str, Any] = {"method": str(message.get("method", "response"))[:128]}
        if "id" in message:
            call["id"] = str(message["id"])[:64]
        params = message.get("params")
        if isinstance(params, dict):
            # Protocol 2026-07-28 is stateless: every request names its client in _meta.
            meta = params.get("_meta")
            if isinstance(meta, dict):
                info = meta.get("io.modelcontextprotocol/clientInfo")
                if isinstance(info, dict):
                    call["client_name"] = str(info.get("name"))[:128]
                    call["client_version"] = str(info.get("version"))[:64]
                if "io.modelcontextprotocol/protocolVersion" in meta:
                    call["protocol_version"] = str(meta["io.modelcontextprotocol/protocolVersion"])[:32]
            if call["method"] == "tools/call":
                call["tool"] = str(params.get("name"))[:128]
                arguments, cut = _truncate(json.dumps(params.get("arguments"), ensure_ascii=False), MAX_ARGUMENTS_LOGGED)
                call["arguments"] = arguments
                if cut:
                    call["arguments_truncated"] = True
            elif call["method"] == "initialize":
                info = params.get("clientInfo")
                if isinstance(info, dict):
                    call["client_name"] = str(info.get("name"))[:128]
                    call["client_version"] = str(info.get("version"))[:64]
                call["protocol_version"] = str(params.get("protocolVersion"))[:32]
        calls.append(call)
    return calls


class AccessLog:
    def __init__(self, app: ASGIApp, stream: TextIO | None = None) -> None:
        self.app = app
        self.stream = stream

    def write(self, record: dict) -> None:
        out = self.stream or sys.stdout  # looked up per write, so redirection takes effect
        out.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        out.flush()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("path") in QUIET_PATHS:
            await self.app(scope, receive, send)
            return

        started = time.monotonic()
        request_id = str(uuid.uuid4())
        header = REQUEST_ID_HEADER.encode()
        scope = dict(scope)
        scope["headers"] = [(k, v) for k, v in scope.get("headers", []) if k.lower() != header]
        scope["headers"].append((header, request_id.encode()))
        body = bytearray()
        status = 0
        bytes_out = 0
        response_session: str | None = None

        async def logged_receive() -> Message:
            message = await receive()
            if message["type"] == "http.request":
                body.extend(message.get("body", b""))
            return message

        async def logged_send(message: Message) -> None:
            nonlocal status, bytes_out, response_session
            if message["type"] == "http.response.start":
                status = message["status"]
                for key, value in message.get("headers", []):
                    if key.lower() == b"mcp-session-id":
                        response_session = value.decode("latin-1")
            elif message["type"] == "http.response.body":
                bytes_out += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, logged_receive, logged_send)
        finally:
            client = scope.get("client") or ("", 0)
            record: dict[str, Any] = {
                "ts": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                "event": "http.request",
                "request_id": request_id,
                "session_id": _header(scope, b"mcp-session-id") or response_session,
                # cloudflared is the only peer NetworkPolicy lets in, so its header is the client.
                "client_ip": _header(scope, b"cf-connecting-ip") or client[0],
                "client_country": _header(scope, b"cf-ipcountry"),
                "user_agent": _header(scope, b"user-agent"),
                "http_method": scope.get("method"),
                "path": scope.get("path", "")[:1024],
                "query": scope.get("query_string", b"").decode("latin-1")[:1024],
                "status": status,
                "duration_ms": round((time.monotonic() - started) * 1000, 1),
                "bytes_in": len(body),
                "bytes_out": bytes_out,
            }
            calls = _rpc_calls(bytes(body)) if body else None
            if calls is not None:
                record["rpc"] = calls
            elif body:
                raw, cut = _truncate(bytes(body).decode("utf-8", errors="replace"), MAX_BODY_LOGGED)
                record["body"] = raw
                record["body_truncated"] = cut
            self.write(record)
