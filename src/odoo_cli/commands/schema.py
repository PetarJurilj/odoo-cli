"""Schema commands: fields, models, info."""

from __future__ import annotations

import click

from odoo_cli import output
from odoo_cli import client as _client
from odoo_cli.utils import check_permission


@click.command("fields")
@click.argument("model")
@click.option("--filter", "filter_str", default=None, help="Comma-separated field names to include.")
@click.pass_obj
def fields_cmd(obj, model, filter_str):
    """List fields of MODEL."""
    check_permission(obj, "fields")

    client = _client.get_or_create_client(obj)
    try:
        raw_fields = client.env[model].fields_get(
            attributes=["string", "type", "required", "readonly"]
        )
    except Exception as exc:
        msg = str(exc)
        if "does not exist" in msg.lower() or "model" in msg.lower():
            output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")
        output.error(f"RPC error: {exc}", "UNKNOWN_ERROR")

    requested = {f.strip() for f in filter_str.split(",")} if filter_str else None

    result = []
    for name, meta in raw_fields.items():
        if requested and name not in requested:
            continue
        result.append({
            "name": name,
            "type": meta.get("type"),
            "label": meta.get("string"),
            "required": meta.get("required", False),
            "readonly": meta.get("readonly", False),
        })

    result.sort(key=lambda f: f["name"])
    output.success(result, raw=obj["raw"])


# ── models ────────────────────────────────────────────────────────────────────

@click.command("models")
@click.option("--filter", "filter_str", default=None, help="Keyword to filter model names.")
@click.pass_obj
def models_cmd(obj, filter_str):
    """List available Odoo models."""
    check_permission(obj, "models")

    client = _client.get_or_create_client(obj)
    try:
        domain = [["model", "ilike", filter_str]] if filter_str else []
        records = client.env["ir.model"].search_read(
            domain, ["model", "name"], order="model asc"
        )
    except Exception as exc:
        output.error(f"RPC error: {exc}", "UNKNOWN_ERROR")

    result = [{"model": r["model"], "name": r["name"]} for r in records]
    output.success(result, raw=obj["raw"])


# ── info ──────────────────────────────────────────────────────────────────────

@click.command("info")
@click.argument("model")
@click.pass_obj
def info_cmd(obj, model):
    """Show metadata about MODEL."""
    check_permission(obj, "info")

    client = _client.get_or_create_client(obj)
    try:
        records = client.env["ir.model"].search_read(
            [["model", "=", model]],
            ["model", "name", "info", "inherited_model_ids"],
        )
    except Exception as exc:
        output.error(f"RPC error: {exc}", "UNKNOWN_ERROR")

    if not records:
        output.error(f"Model '{model}' not found.", "MODEL_NOT_FOUND")

    rec = records[0]

    # Count records
    try:
        count = client.env[model].search_count([])
    except Exception:
        count = None

    # Resolve inherited model names
    inherited = []
    if rec.get("inherited_model_ids"):
        try:
            inh_records = client.env["ir.model"].read(
                rec["inherited_model_ids"], ["model"]
            )
            inherited = [r["model"] for r in inh_records]
        except Exception:
            inherited = []

    output.success({
        "model": rec["model"],
        "name": rec["name"],
        "description": rec.get("info") or "",
        "inherited_models": inherited,
        "record_count": count,
    }, raw=obj["raw"])


