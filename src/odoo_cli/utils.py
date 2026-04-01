"""Shared utilities for command modules."""

from __future__ import annotations

from odoo_cli import output


def check_permission(ctx_obj: dict, command: str) -> None:
    """Exit with PERMISSION_DENIED if the command is not allowed.

    Dry-run bypasses all permission checks.
    If the permissions list is None (no [permissions] block), all commands pass.
    """
    if ctx_obj.get("dry_run"):
        return
    permissions: list[str] | None = ctx_obj["config"].get("permissions")
    if permissions is None:
        return
    if command not in permissions:
        output.error(
            f"Command '{command}' is not permitted in this environment.",
            "PERMISSION_DENIED",
        )
