"""odoo-cli entry point.

Global options are resolved here and stored in Click's context object (obj)
so every sub-command can access them via @click.pass_obj.
"""

from __future__ import annotations

import os

import click

from odoo_cli import output
from odoo_cli.config import load_config
from odoo_cli.utils import check_permission  # re-exported for convenience


@click.group()
@click.option("--profile", default=None, help="Config profile to use (default: 'default').")
@click.option("--url", default=None, help="Odoo base URL.")
@click.option("--db", default=None, help="Database name.")
@click.option("--user", default=None, help="Username.")
@click.option("--password", default=None, help="Password.")
@click.option("--version", default=None, type=int, help="Odoo version integer (default: 16).")
@click.option("--timeout", default=None, type=int, help="RPC timeout in seconds (default: 30).")
@click.option("--raw", is_flag=True, default=False, help="Skip envelope, dump raw RPC response.")
@click.option("--dry-run", is_flag=True, default=False, help="Validate inputs without executing.")
@click.pass_context
def cli(ctx: click.Context, profile, url, db, user, password, version, timeout, raw, dry_run):
    """Machine-readable Odoo RPC CLI."""
    ctx.ensure_object(dict)

    # Profile resolution: flag > ODOO_PROFILE env var > "default"
    resolved_profile = profile or os.environ.get("ODOO_PROFILE", "default")

    cli_overrides = {k: v for k, v in {
        "url": url,
        "db": db,
        "user": user,
        "password": password,
        "version": version,
        "timeout": timeout,
    }.items() if v is not None}

    config = load_config(resolved_profile, cli_overrides=cli_overrides)

    if config.get("_error"):
        output.error(config["message"], config["code"])

    ctx.obj["config"] = config
    ctx.obj["raw"] = raw
    ctx.obj["dry_run"] = dry_run


# Register commands after cli is defined to avoid circular imports
from odoo_cli.commands.records import search_cmd, read_cmd, create_cmd, write_cmd, delete_cmd
from odoo_cli.commands.schema import fields_cmd, models_cmd, info_cmd
from odoo_cli.commands.rpc import call_cmd
from odoo_cli.commands.profiles import profiles_cmd

cli.add_command(search_cmd)
cli.add_command(read_cmd)
cli.add_command(create_cmd)
cli.add_command(write_cmd)
cli.add_command(delete_cmd)
cli.add_command(fields_cmd)
cli.add_command(models_cmd)
cli.add_command(info_cmd)
cli.add_command(call_cmd)
cli.add_command(profiles_cmd)
