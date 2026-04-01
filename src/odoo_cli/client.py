"""Odoo RPC client factory.

Protocol selection:
  - Odoo 12–13: xmlrpc / xmlrpc+ssl
  - Odoo 14+:   jsonrpc / jsonrpc+ssl
"""

from __future__ import annotations

from urllib.parse import urlparse

import odoorpc

from odoo_cli import output


def _parse_host_port(url: str) -> tuple[str, int, bool]:
    """Return (host, port, use_ssl) from a URL string."""
    parsed = urlparse(url)
    scheme = parsed.scheme or "https"
    use_ssl = scheme == "https"
    host = parsed.hostname or url
    if parsed.port:
        port = parsed.port
    else:
        port = 443 if use_ssl else 8069
    return host, port, use_ssl


def get_client(config: dict) -> odoorpc.ODOO:
    """Return an authenticated odoorpc.ODOO instance.

    Commands should call this via get_or_create_client(obj) to get caching.
    """
    return _create_client(config)


def get_or_create_client(ctx_obj: dict) -> odoorpc.ODOO:
    """Return a cached client from the Click context, creating it on first call.

    Caches on ctx_obj['_client'] so a single TCP connection + login is reused
    across all commands in one CLI invocation.
    """
    if "_client" not in ctx_obj:
        ctx_obj["_client"] = _create_client(ctx_obj["config"])
    return ctx_obj["_client"]


def _create_client(config: dict) -> odoorpc.ODOO:
    """Create and return an authenticated odoorpc.ODOO instance."""
    url = config.get("url")
    if not url:
        output.error("No Odoo URL configured.", "CONNECTION_ERROR")

    db = config.get("db")
    if not db:
        output.error("No database configured.", "CONNECTION_ERROR")

    user = config.get("user")
    password = config.get("password")
    if not user or not password:
        output.error("No credentials configured (user/password).", "AUTH_ERROR")

    version = config.get("version", 16)
    timeout = config.get("timeout", 30)
    base_protocol = "xmlrpc" if version <= 13 else "jsonrpc"

    host, port, use_ssl = _parse_host_port(url)
    protocol = f"{base_protocol}+ssl" if use_ssl else base_protocol

    try:
        client = odoorpc.ODOO(host, protocol=protocol, port=port, timeout=timeout)
    except Exception as exc:
        output.error(f"Cannot connect to {url}: {exc}", "CONNECTION_ERROR")

    try:
        client.login(db, user, password)
    except odoorpc.error.RPCError as exc:
        output.error(f"Authentication failed: {exc}", "AUTH_ERROR")
    except Exception as exc:
        output.error(f"Connection error during login: {exc}", "CONNECTION_ERROR")

    return client
