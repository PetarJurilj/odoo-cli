"""Profiles command — list available profiles in the found .odoo.toml."""

from __future__ import annotations

import tomllib

import click

from odoo_cli import output
from odoo_cli.config import find_config_file


@click.command("profiles")
@click.pass_obj
def profiles_cmd(obj):
    """List all profiles defined in the nearest .odoo.toml."""
    config_file = find_config_file()
    if config_file is None:
        output.error(
            "No .odoo.toml config file found in this directory or any parent.",
            "CONFIG_NOT_FOUND",
        )

    with config_file.open("rb") as f:
        raw = tomllib.load(f)

    profiles = []
    for name, section in raw.items():
        entry = {"name": name}
        if isinstance(section, dict):
            if "url" in section:
                entry["url"] = section["url"]
            if "db" in section:
                entry["db"] = section["db"]
            if "version" in section:
                entry["version"] = section["version"]
        profiles.append(entry)

    output.success(profiles, raw=obj["raw"])
