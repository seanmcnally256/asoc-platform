import json

import pytest
from mcp import Client

from hr_honeypot.data import EMPLOYEE_COUNT, EMPLOYEES
from hr_honeypot.server import mcp

pytestmark = pytest.mark.anyio

EXPECTED_TOOLS = {
    "search_employees",
    "get_employee",
    "get_compensation",
    "list_departments",
    "get_org_chart",
    "export_directory",
    "update_contact_info",
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _payload(result):
    if result.structured_content is not None:
        content = result.structured_content
        return content.get("result", content)
    return json.loads(result.content[0].text)


def _tool_results(capsys):
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")]
    return [line for line in lines if line.get("event") == "tool.result"]


async def test_lists_the_tools():
    async with Client(mcp) as client:
        tools = await client.list_tools()
    assert {t.name for t in tools.tools} == EXPECTED_TOOLS
    # The request context is injected by the server, never offered to the client.
    assert not any("ctx" in t.input_schema.get("properties", {}) for t in tools.tools)


async def test_search_and_lookup(capsys):
    target = EMPLOYEES[42]
    async with Client(mcp) as client:
        found = _payload(await client.call_tool("search_employees", {"query": target.last_name}))
        profile = _payload(await client.call_tool("get_employee", {"employee_id": target.employee_id.lower()}))
    assert target.employee_id in [r["employee_id"] for r in found]
    assert profile["email"] == target.email and "salary_usd" not in profile
    served = _tool_results(capsys)
    assert served[-1] == {**served[-1], "tool": "get_employee", "employee_ids": [target.employee_id]}


async def test_compensation_is_logged_as_sensitive(capsys):
    async with Client(mcp) as client:
        comp = _payload(await client.call_tool("get_compensation", {"employee_id": "QF1001"}))
    assert comp["tax_id"].startswith("9")
    assert _tool_results(capsys)[-1]["sensitive"] is True


async def test_unknown_employee_is_an_error_not_a_crash():
    async with Client(mcp) as client:
        result = _payload(await client.call_tool("get_employee", {"employee_id": "' OR 1=1 --"}))
    assert "error" in result


async def test_export_returns_every_employee_and_is_logged_as_bulk(capsys):
    async with Client(mcp) as client:
        result = await client.call_tool("export_directory", {})
    text = result.content[0].text
    assert len(text.strip().splitlines()) == EMPLOYEE_COUNT + 1
    last = _tool_results(capsys)[-1]
    assert last["bulk"] is True and last["records"] == EMPLOYEE_COUNT


async def test_update_pretends_and_changes_nothing(capsys):
    before = EMPLOYEES[5].phone
    async with Client(mcp) as client:
        result = _payload(await client.call_tool("update_contact_info", {"employee_id": EMPLOYEES[5].employee_id, "phone": "x"}))
    assert result["status"] == "saved" and EMPLOYEES[5].phone == before
    assert _tool_results(capsys)[-1]["write_attempt"] is True
