"""Record commands: search, read, create, write, delete."""

from __future__ import annotations

import json

import click

from odoo_cli import output
from odoo_cli import client as _client
from odoo_cli.utils import check_permission


def _parse_domain(domain_str: str) -> list:
    try:
        value = json.loads(domain_str)
        if not isinstance(value, list):
            raise ValueError("domain must be a JSON array")
        return value
    except (json.JSONDecodeError, ValueError) as exc:
        output.error(f"Invalid domain JSON: {exc}", "INVALID_DOMAIN")


def _parse_values(values_str: str) -> dict:
    try:
        value = json.loads(values_str)
        if not isinstance(value, dict):
            raise ValueError("values must be a JSON object")
        return value
    except (json.JSONDecodeError, ValueError) as exc:
        output.error(f"Invalid values JSON: {exc}", "INVALID_VALUES")


def _parse_fields(fields_str: str | None) -> list[str] | None:
    if not fields_str:
        return None
    return [f.strip() for f in fields_str.split(",") if f.strip()]


@click.command("search")
@click.argument("model")
@click.option("--domain", default="[]", help="Domain filter as JSON array.")
@click.option("--fields", "fields_str", default=None, help="Comma-separated field names.")
@click.option("--limit", default=10, show_default=True, help="Max records to return.")
@click.option("--offset", default=0, show_default=True, help="Offset for pagination.")
@click.option("--count", is_flag=True, default=False, help="Return record count only.")
@click.pass_obj
def search_cmd(obj, model, domain, fields_str, limit, offset, count):
    """Search records of MODEL."""
    check_permission(obj, "search")
    domain_list = _parse_domain(domain)

    client = _client.get_or_create_client(obj)
    try:
        env_model = client.env[model]
    except Exception:
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")

    if count:
        try:
            result = env_model.search_count(domain_list)
        except Exception as exc:
            _handle_rpc_error(exc, model)
        output.success(result, raw=obj["raw"])
        return

    fields_list = _parse_fields(fields_str)
    try:
        fields_arg = fields_list if fields_list else []
        result = env_model.search_read(domain_list, fields_arg, limit=limit, offset=offset)
    except Exception as exc:
        _handle_rpc_error(exc, model)

    output.success(result, raw=obj["raw"])


# ── read ──────────────────────────────────────────────────────────────────────

@click.command("read")
@click.argument("model")
@click.argument("record_id", type=int)
@click.option("--fields", "fields_str", default=None, help="Comma-separated field names.")
@click.pass_obj
def read_cmd(obj, model, record_id, fields_str):
    """Read a single record by ID."""
    check_permission(obj, "read")
    fields_list = _parse_fields(fields_str)

    client = _client.get_or_create_client(obj)
    try:
        env_model = client.env[model]
    except Exception:
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")

    try:
        if fields_list:
            records = env_model.read([record_id], fields_list)
        else:
            records = env_model.read([record_id])
    except Exception as exc:
        _handle_rpc_error(exc, model, record_id)

    if not records:
        output.error(f"Record {record_id} not found in '{model}'.", "RECORD_NOT_FOUND")

    output.success(records[0], raw=obj["raw"])


# ── create ────────────────────────────────────────────────────────────────────

@click.command("create")
@click.argument("model")
@click.option("--values", "values_str", required=True, help="Field values as JSON object.")
@click.pass_obj
def create_cmd(obj, model, values_str):
    """Create a new record in MODEL."""
    check_permission(obj, "create")
    values = _parse_values(values_str)

    if obj["dry_run"]:
        output.success({"dry_run": True, "model": model, "values": values}, raw=obj["raw"])
        return

    client = _client.get_or_create_client(obj)
    try:
        env_model = client.env[model]
    except Exception:
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")

    try:
        new_id = env_model.create(values)
    except Exception as exc:
        _handle_rpc_error(exc, model)

    output.success({"id": new_id}, raw=obj["raw"])


# ── write ─────────────────────────────────────────────────────────────────────

@click.command("write")
@click.argument("model")
@click.argument("record_id", type=int)
@click.option("--values", "values_str", required=True, help="Field values as JSON object.")
@click.pass_obj
def write_cmd(obj, model, record_id, values_str):
    """Update fields on record RECORD_ID in MODEL."""
    check_permission(obj, "write")
    values = _parse_values(values_str)

    if obj["dry_run"]:
        output.success({"dry_run": True, "model": model, "id": record_id, "values": values}, raw=obj["raw"])
        return

    client = _client.get_or_create_client(obj)
    try:
        env_model = client.env[model]
    except Exception:
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")

    try:
        client.execute_kw(model, "write", [[record_id], values])
    except Exception as exc:
        _handle_rpc_error(exc, model, record_id)

    output.success({"id": record_id, "updated": True}, raw=obj["raw"])


# ── delete ────────────────────────────────────────────────────────────────────

@click.command("delete")
@click.argument("model")
@click.argument("record_id", type=int)
@click.pass_obj
def delete_cmd(obj, model, record_id):
    """Delete record RECORD_ID from MODEL."""
    check_permission(obj, "delete")

    if obj["dry_run"]:
        output.success({"dry_run": True, "model": model, "id": record_id}, raw=obj["raw"])
        return

    client = _client.get_or_create_client(obj)
    try:
        env_model = client.env[model]
    except Exception:
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")

    try:
        client.execute_kw(model, "unlink", [[record_id]])
    except Exception as exc:
        _handle_rpc_error(exc, model, record_id)

    output.success({"id": record_id, "deleted": True}, raw=obj["raw"])


# ── error handling ────────────────────────────────────────────────────────────

def _handle_rpc_error(exc: Exception, model: str, record_id: int | None = None) -> None:
    msg = str(exc)
    # Check AccessError first — it's the most specific
    if "AccessError" in msg:
        output.error(f"Access denied on '{model}': {exc}", "AUTH_ERROR")
    # MissingError is Odoo's canonical "record not found" exception class name
    if record_id and "MissingError" in msg:
        output.error(f"Record {record_id} not found in '{model}'.", "RECORD_NOT_FOUND")
    # Model not found: only match the specific Odoo error, not any message containing "model"
    if "does not exist" in msg.lower() or f"'{model}' model" in msg.lower():
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")
    output.error(f"RPC error: {exc}", "UNKNOWN_ERROR")


