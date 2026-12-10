"""End to end over real HTTP: uvicorn serves the app, the SDK client connects."""

import json
import socket
import threading
import time

import pytest
import uvicorn
from mcp import Client

from hr_honeypot.__main__ import build_app

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def server_url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(build_app(), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


async def test_a_session_over_http_is_logged(server_url, capsys):
    async with Client(f"{server_url}/mcp") as client:
        await client.list_tools()
        await client.call_tool("get_compensation", {"employee_id": "QF1002"})
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")]
    requests = [r for r in records if r["event"] == "http.request"]
    methods = [c["method"] for r in requests for c in r.get("rpc", [])]
    assert "tools/list" in methods and "tools/call" in methods
    assert all(r["client_ip"] == "127.0.0.1" for r in requests)
    assert all(c.get("client_name") == "mcp" for r in requests for c in r.get("rpc", []))
    result = next(r for r in records if r["event"] == "tool.result")
    assert result["employee_ids"] == ["QF1002"]
    # The tool result names the HTTP request that asked for it.
    call = next(r for r in requests if any(c["method"] == "tools/call" for c in r.get("rpc", [])))
    assert result["request_id"] == call["request_id"]
