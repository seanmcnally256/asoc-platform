import io
import json

import httpx
import pytest

from hr_honeypot.accesslog import MAX_ARGUMENTS_LOGGED, REQUEST_ID_HEADER, AccessLog

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _stub(scope, receive, send):
    """Reads the body, answers 200 with a session header, like the MCP app."""
    while (await receive()).get("more_body"):
        pass
    await send({"type": "http.response.start", "status": 200, "headers": [(b"mcp-session-id", b"s-123")]})
    await send({"type": "http.response.body", "body": b'{"ok":true}'})


async def _request(**kwargs) -> dict:
    stream = io.StringIO()
    transport = httpx.ASGITransport(app=AccessLog(_stub, stream=stream))
    async with httpx.AsyncClient(transport=transport, base_url="http://hr.test") as client:
        await client.request(**kwargs)
    lines = stream.getvalue().splitlines()
    return json.loads(lines[0]) if lines else {}


async def test_records_a_tool_call_with_client_details():
    body = {
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "get_compensation", "arguments": {"employee_id": "QF1001"}},
    }
    record = await _request(
        method="POST",
        url="/mcp",
        json=body,
        headers={"cf-connecting-ip": "203.0.113.9", "user-agent": "probe/1.0", "cf-ipcountry": "NL"},
    )
    assert record["event"] == "http.request" and record["status"] == 200
    assert record["client_ip"] == "203.0.113.9" and record["client_country"] == "NL" and record["user_agent"] == "probe/1.0"
    assert record["session_id"] == "s-123"
    assert record["rpc"] == [{"method": "tools/call", "id": "7", "tool": "get_compensation", "arguments": '{"employee_id": "QF1001"}'}]


async def test_records_the_client_from_initialize():
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2026-07-28", "clientInfo": {"name": "curious-agent", "version": "0.1"}},
    }
    record = await _request(method="POST", url="/mcp", json=body)
    assert record["rpc"][0] | {"client_name": "curious-agent", "protocol_version": "2026-07-28"} == record["rpc"][0]


async def test_records_the_client_from_request_meta():
    meta = {
        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientInfo": {"name": "scanner", "version": "9"},
    }
    body = {"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {"_meta": meta}}
    record = await _request(method="POST", url="/mcp", json=body)
    assert record["rpc"] == [
        {"method": "tools/list", "id": "3", "client_name": "scanner", "client_version": "9", "protocol_version": "2026-07-28"}
    ]


async def test_keeps_a_non_json_body_raw():
    record = await _request(method="POST", url="/wp-login.php", content=b"log=admin&pwd=admin")
    assert "rpc" not in record and record["body"] == "log=admin&pwd=admin" and record["path"] == "/wp-login.php"


async def test_truncates_huge_arguments():
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_employees", "arguments": {"query": "A" * 50_000}}}
    record = await _request(method="POST", url="/mcp", json=body)
    call = record["rpc"][0]
    assert call["arguments_truncated"] is True and len(call["arguments"]) == MAX_ARGUMENTS_LOGGED
    assert record["bytes_in"] > 50_000


async def test_health_checks_are_not_logged():
    assert await _request(method="GET", url="/healthz") == {}


async def test_the_request_id_header_cannot_be_spoofed():
    seen = []

    async def app(scope, receive, send):
        seen.extend(v.decode() for k, v in scope["headers"] if k == REQUEST_ID_HEADER.encode())
        await _stub(scope, receive, send)

    stream = io.StringIO()
    transport = httpx.ASGITransport(app=AccessLog(app, stream=stream))
    async with httpx.AsyncClient(transport=transport, base_url="http://hr.test") as client:
        await client.post("/mcp", json={}, headers={REQUEST_ID_HEADER: "forged"})
    record = json.loads(stream.getvalue().splitlines()[0])
    assert seen == [record["request_id"]]
