"""Serve the HR MCP server over Streamable HTTP on port 8080."""

from __future__ import annotations

import os

import uvicorn

from .accesslog import AccessLog
from .server import mcp


def build_app():
    # Behind Cloudflare the Host header is the public name, which only the
    # Owner's deployment knows; it is passed in rather than committed.
    hosts = [h for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h]
    kwargs = {}
    if hosts:
        from mcp.server.transport_security import TransportSecuritySettings

        kwargs["transport_security"] = TransportSecuritySettings(
            enable_dns_rebinding_protection=True, allowed_hosts=hosts + ["localhost:*", "127.0.0.1:*"]
        )
    return AccessLog(mcp.streamable_http_app(host="0.0.0.0", **kwargs))


def main() -> None:
    uvicorn.run(
        build_app(),
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
        access_log=False,  # AccessLog writes the structured record instead
        proxy_headers=False,
        server_header=False,
        log_level="warning",
    )


if __name__ == "__main__":
    main()
