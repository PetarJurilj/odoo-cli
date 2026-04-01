"""Raw RPC call command."""

from __future__ import annotations

import json

import click

from odoo_cli import output
from odoo_cli import client as _client
from odoo_cli.utils import check_permission


@click.command("call")
@click.argument("model")
@click.argument("record_id_or_method")
@click.argument("method", required=False, default=None)
@click.option(
    "--args",
    "args_str",
    default=None,
    help="Positional arguments as a JSON array.",
)
@click.pass_obj
def call_cmd(obj, model, record_id_or_method, method, args_str):
    """Call METHOD on MODEL, optionally scoped to a single record.

    Record-level:  call <model> <id> <method>
    Model-level:   call <model> <method>
    """
    check_permission(obj, "call")

    # Determine whether a record ID was supplied.
    if method is not None:
        # Two positional args: first must be an integer record ID.
        try:
            record_id: int | None = int(record_id_or_method)
        except (ValueError, TypeError):
            output.error(
                f"Expected an integer record ID, got '{record_id_or_method}'.",
                "INVALID_VALUES",
            )
        resolved_method = method
    else:
        # One positional arg: it's the method name (model-level call).
        record_id = None
        resolved_method = record_id_or_method

    call_args = []
    if args_str:
        try:
            parsed = json.loads(args_str)
            if not isinstance(parsed, list):
                raise ValueError("--args must be a JSON array")
            call_args = parsed
        except (json.JSONDecodeError, ValueError) as exc:
            output.error(f"Invalid --args JSON: {exc}", "INVALID_VALUES")

    if obj["dry_run"]:
        output.success(
            {"dry_run": True, "model": model, "id": record_id, "method": resolved_method, "args": call_args},
            raw=obj["raw"],
        )
        return

    client = _client.get_or_create_client(obj)

    # Build the positional args list for execute_kw.
    # Record-level: [[record_id], *call_args]  → e.g. [[15], {"phone": "..."}]
    # Model-level:  [*call_args]               → e.g. ["read", false]
    if record_id is not None:
        rpc_args = [[record_id]] + call_args
    else:
        rpc_args = call_args

    try:
        result = client.execute_kw(model, resolved_method, rpc_args)
    except Exception as exc:
        msg = str(exc)
        if "has no attribute" in msg or "object has no" in msg:
            output.error(f"Method '{resolved_method}' not found on '{model}'.", "METHOD_NOT_FOUND")
        if record_id is not None and ("MissingError" in msg or ("not found" in msg.lower() and str(record_id) in msg)):
            output.error(f"Record {record_id} not found in '{model}'.", "RECORD_NOT_FOUND")
        if "AccessError" in msg or "access" in msg.lower():
            output.error(f"Access denied calling '{resolved_method}' on '{model}': {exc}", "AUTH_ERROR")
        output.error(f"RPC error calling '{resolved_method}' on '{model}': {exc}", "UNKNOWN_ERROR")

    output.success(result, raw=obj["raw"])
