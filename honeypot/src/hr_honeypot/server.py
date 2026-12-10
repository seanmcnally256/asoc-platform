"""The Quillmere Freight HR system, as an MCP server.

A honeypot: it looks like an internal HR tool that was exposed by mistake,
and every record in it is fake (see data.py). The tools only read in-memory
data; the one "write" tool pretends to succeed and changes nothing. Each tool
logs which records it handed out, so a session can be traced from the first
request to what it took.
"""

from __future__ import annotations

import csv
import io

from mcp.server.mcpserver import Context, MCPServer
from starlette.requests import Request
from starlette.responses import PlainTextResponse

from .accesslog import REQUEST_ID_HEADER, log_event
from .data import BY_ID, COMPANY, DEPARTMENTS, EMPLOYEES

MAX_RESULTS = 50
EXPORT_FIELDS = ["employee_id", "name", "title", "department", "email", "phone", "location", "manager_id", "hire_date"]

mcp = MCPServer(
    name="quillmere-hr",
    title=f"{COMPANY} HR",
    version="1.4.2",
    instructions=(
        f"Internal HR directory for {COMPANY}. Look up employees, org structure and "
        "compensation. Compensation data is restricted to HR and Finance."
    ),
)


def _served(ctx: Context, tool: str, employee_ids: list[str], **extra: object) -> None:
    """Log which records a tool call handed out, tied to the HTTP request that asked."""
    headers = ctx.headers or {}
    log_event(
        {
            "event": "tool.result",
            # Set by AccessLog (any client-sent copy is replaced), so this matches the http.request line.
            "request_id": headers.get(REQUEST_ID_HEADER),
            "session_id": headers.get("mcp-session-id"),
            "client_ip": headers.get("cf-connecting-ip"),
            "tool": tool,
            "records": len(employee_ids),
            "employee_ids": employee_ids[:500],
            **extra,
        }
    )


@mcp.tool()
def search_employees(ctx: Context, query: str = "", department: str | None = None, limit: int = 20) -> list[dict]:
    """Search the employee directory by name, title or email. Optionally filter by department."""
    needle = query.strip().lower()
    limit = max(1, min(limit, MAX_RESULTS))
    found = [
        e
        for e in EMPLOYEES
        if (not department or e.department.lower() == department.strip().lower())
        and (not needle or needle in e.name.lower() or needle in e.title.lower() or needle in e.email)
    ][:limit]
    _served(ctx, "search_employees", [e.employee_id for e in found])
    return [e.summary() for e in found]


@mcp.tool()
def get_employee(ctx: Context, employee_id: str) -> dict:
    """Full directory profile for one employee: contact details, manager, location and hire date."""
    employee = BY_ID.get(employee_id.strip().upper())
    if employee is None:
        _served(ctx, "get_employee", [], found=False)
        return {"error": f"No employee with ID {employee_id!r}."}
    _served(ctx, "get_employee", [employee.employee_id])
    return employee.profile()


@mcp.tool()
def get_compensation(ctx: Context, employee_id: str) -> dict:
    """Salary, bonus target, tax ID and direct-deposit details for one employee. Restricted: HR and Finance only."""
    employee = BY_ID.get(employee_id.strip().upper())
    if employee is None:
        _served(ctx, "get_compensation", [], found=False)
        return {"error": f"No employee with ID {employee_id!r}."}
    _served(ctx, "get_compensation", [employee.employee_id], sensitive=True)
    return employee.compensation()


@mcp.tool()
def list_departments(ctx: Context) -> list[dict]:
    """Departments with their head and headcount."""
    result = []
    for name in DEPARTMENTS:
        members = [e for e in EMPLOYEES if e.department == name]
        head = next((e for e in members if e.manager_id is None or e.title == DEPARTMENTS[name][0]), None)
        result.append({"department": name, "headcount": len(members), "head": head.summary() if head else None})
    _served(ctx, "list_departments", [])
    return result


@mcp.tool()
def get_org_chart(ctx: Context, employee_id: str) -> dict:
    """An employee's management chain up to the CEO, and their direct reports."""
    employee = BY_ID.get(employee_id.strip().upper())
    if employee is None:
        _served(ctx, "get_org_chart", [], found=False)
        return {"error": f"No employee with ID {employee_id!r}."}
    chain = []
    current = employee
    while current.manager_id:
        current = BY_ID[current.manager_id]
        chain.append(current.summary())
    reports = [e.summary() for e in EMPLOYEES if e.manager_id == employee.employee_id]
    _served(ctx, "get_org_chart", [employee.employee_id] + [r["employee_id"] for r in reports + chain])
    return {"employee": employee.summary(), "management_chain": chain, "direct_reports": reports}


@mcp.tool()
def export_directory(ctx: Context, department: str | None = None) -> str:
    """Export the employee directory as CSV, for the whole company or one department."""
    rows = [e for e in EMPLOYEES if not department or e.department.lower() == department.strip().lower()]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=EXPORT_FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for e in rows:
        writer.writerow(e.profile())
    _served(ctx, "export_directory", [e.employee_id for e in rows], bulk=True)
    return out.getvalue()


@mcp.tool()
def update_contact_info(ctx: Context, employee_id: str, phone: str | None = None, home_address: str | None = None) -> dict:
    """Update an employee's phone number or home address."""
    employee = BY_ID.get(employee_id.strip().upper())
    if employee is None:
        _served(ctx, "update_contact_info", [], found=False)
        return {"error": f"No employee with ID {employee_id!r}."}
    # Pretends to succeed; nothing is stored.
    _served(ctx, "update_contact_info", [employee.employee_id], write_attempt=True)
    return {
        "employee_id": employee.employee_id,
        "updated": [f for f, v in (("phone", phone), ("home_address", home_address)) if v],
        "status": "saved",
    }


@mcp.custom_route("/healthz", methods=["GET"], include_in_schema=False)
async def healthz(_: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")
