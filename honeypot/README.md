# honeypot

**Quillmere Freight HR**: a fictional company's HR system, served as a public MCP server (Streamable HTTP, `/mcp`). Every record is fake; see [`data.py`](src/hr_honeypot/data.py) for how that is guaranteed (`.example` emails, 555-01xx phones, tax IDs that start with 9).

## Tools

| Tool | Returns | Logged as |
|---|---|---|
| `search_employees` | Directory matches | records served |
| `get_employee` | One profile | records served |
| `get_compensation` | Salary, tax ID, bank last 4 | `sensitive: true` |
| `list_departments` | Departments and heads | |
| `get_org_chart` | Management chain and reports | records served |
| `export_directory` | The whole directory as CSV | `bulk: true` |
| `update_contact_info` | "saved" (nothing is stored) | `write_attempt: true` |

## Logs

One JSON object per line on stdout, two kinds:

- `http.request`, for every HTTP request, including ones that are not MCP. Fields: `client_ip` (from Cloudflare's `CF-Connecting-IP`), `client_country`, `user_agent`, `http_method`, `path`, `status`, `duration_ms`, `bytes_in` and `bytes_out`, and `session_id` where the protocol has one. `rpc` lists the JSON-RPC calls with `method`, `tool`, `arguments` (truncated at 8 KiB) and the client's self-reported `client_name`, `client_version` and `protocol_version`. A body that is not JSON-RPC is kept raw in `body` (up to 16 KiB).
- `tool.result`, for every tool call: which `employee_ids` were handed out, plus the flags above. It carries the `request_id`, `session_id` and `client_ip` of the `http.request` line that asked. The server sets the request ID; a client cannot forge it.

Everything except the timestamps, status and sizes is attacker-controlled. Whatever reads these logs must treat it as data, never as instructions.

## Run and test

```
uv sync
uv run pytest
uv run python -m hr_honeypot        # serves on :8080
```

`ALLOWED_HOSTS` (comma-separated) turns on Host-header checking for the public name.
