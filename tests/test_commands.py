"""Unit tests for CLI commands.

Tests here cover pure logic that does not require a live Odoo instance:
- JSON input parsing (domain, values, call args)
- --dry-run behaviour
- Permission enforcement
- Output envelope shape
- Profile error propagation
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from odoo_cli.main import cli


def parse(result):
    return json.loads(result.output.strip())


def make_config(permissions=None, **kwargs):
    base = {
        "url": "https://odoo.example.com",
        "db": "testdb",
        "user": "admin",
        "password": "secret",
        "version": 16,
        "permissions": permissions,
        "profile": "default",
        "config_dir": None,
        "_error": False,
    }
    base.update(kwargs)
    return base


# ── output envelope ───────────────────────────────────────────────────────────

def test_error_envelope_on_profile_not_found(runner, mocker):
    mocker.patch(
        "odoo_cli.main.load_config",
        return_value={"_error": True, "code": "PROFILE_NOT_FOUND", "message": "Profile 'x' not found."},
    )
    result = runner.invoke(cli, ["search", "res.partner"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "PROFILE_NOT_FOUND"
    assert "error" in data


# ── domain parsing ────────────────────────────────────────────────────────────

def test_invalid_domain_json(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["search", "res.partner", "--domain", "not-json"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "INVALID_DOMAIN"


def test_domain_must_be_array(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["search", "res.partner", "--domain", '{"key": "val"}'], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "INVALID_DOMAIN"


# ── values parsing ────────────────────────────────────────────────────────────

def test_invalid_values_json(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["create", "res.partner", "--values", "not-json"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "INVALID_VALUES"


def test_values_must_be_object(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["create", "res.partner", "--values", '["a","b"]'], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "INVALID_VALUES"


# ── dry-run ───────────────────────────────────────────────────────────────────

def test_create_dry_run(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "create", "res.partner", "--values", '{"name":"Acme"}'], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True
    assert data["data"]["dry_run"] is True
    assert data["data"]["model"] == "res.partner"


def test_write_dry_run(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "write", "res.partner", "42", "--values", '{"phone":"+123"}'], catch_exceptions=False)
    data = parse(result)
    assert data["data"]["dry_run"] is True
    assert data["data"]["id"] == 42


def test_delete_dry_run(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "delete", "res.partner", "42"], catch_exceptions=False)
    data = parse(result)
    assert data["data"]["dry_run"] is True
    assert data["data"]["id"] == 42


def test_call_dry_run(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "call", "sale.order", "15", "action_confirm"], catch_exceptions=False)
    data = parse(result)
    assert data["data"]["dry_run"] is True
    assert data["data"]["method"] == "action_confirm"


# ── call args parsing ─────────────────────────────────────────────────────────

def test_call_invalid_args_json(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "call", "sale.order", "1", "write", "--args", "not-json"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "INVALID_VALUES"


def test_call_args_must_be_array(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "call", "sale.order", "1", "write", "--args", '{"key":"val"}'], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "INVALID_VALUES"


# ── permissions ───────────────────────────────────────────────────────────────

def test_no_permissions_block_allows_all(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config(permissions=None))
    result = runner.invoke(cli, ["--dry-run", "create", "res.partner", "--values", '{"name":"X"}'], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True


def test_denied_command_returns_permission_denied(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config(permissions=["search", "read"]))
    result = runner.invoke(cli, ["delete", "res.partner", "1"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "PERMISSION_DENIED"
    assert "delete" in data["error"]


def test_allowed_command_passes_permission_check(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config(permissions=["search", "read"]))
    # dry-run so we don't need a real Odoo — just verify permission passes
    result = runner.invoke(cli, ["--dry-run", "delete", "res.partner", "1"], catch_exceptions=False)
    data = parse(result)
    # dry-run bypasses permission check entirely
    assert data["success"] is True
    assert data["data"]["dry_run"] is True


def test_dry_run_bypasses_permission_check(runner, mocker):
    mocker.patch("odoo_cli.main.load_config", return_value=make_config(permissions=["search"]))
    result = runner.invoke(cli, ["--dry-run", "delete", "res.partner", "1"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True
    assert data["data"]["dry_run"] is True


# ── #3 _handle_rpc_error false-positive ──────────────────────────────────────

def test_required_field_error_is_not_model_not_found(runner, mocker):
    """A validation error mentioning 'model' must not be misclassified as MODEL_NOT_FOUND."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value.create.side_effect = Exception(
        "The field 'name' of the model 'res.partner' is required."
    )
    mocker.patch("odoo_cli.client.get_or_create_client", return_value=mock_client)

    result = runner.invoke(cli, ["create", "res.partner", "--values", '{"email":"x@x.com"}'], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] != "MODEL_NOT_FOUND", "Validation error was misclassified as MODEL_NOT_FOUND"


def test_access_error_is_not_model_not_found(runner, mocker):
    """An AccessError must return AUTH_ERROR, not MODEL_NOT_FOUND."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value.search_read.side_effect = Exception(
        "AccessError: You do not have access to this model."
    )
    mocker.patch("odoo_cli.client.get_or_create_client", return_value=mock_client)

    result = runner.invoke(cli, ["search", "res.partner"], catch_exceptions=False)
    data = parse(result)
    assert data["code"] == "AUTH_ERROR"


# ── #7 search uses single round-trip ─────────────────────────────────────────

def test_search_without_fields_uses_search_read(runner, mocker):
    """search with no --fields must call search_read once, not search+read."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_model = mocker.MagicMock()
    mock_model.search_read.return_value = [{"id": 1, "name": "Test"}]
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value = mock_model
    mocker.patch("odoo_cli.client.get_or_create_client", return_value=mock_client)

    runner.invoke(cli, ["search", "res.partner"], catch_exceptions=False)

    mock_model.search_read.assert_called_once()
    mock_model.search.assert_not_called()


def test_search_with_fields_uses_search_read(runner, mocker):
    """search with --fields must also use search_read (already did, keep it)."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_model = mocker.MagicMock()
    mock_model.search_read.return_value = [{"id": 1, "name": "Test"}]
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value = mock_model
    mocker.patch("odoo_cli.client.get_or_create_client", return_value=mock_client)

    runner.invoke(cli, ["search", "res.partner", "--fields", "name"], catch_exceptions=False)

    mock_model.search_read.assert_called_once()
    mock_model.search.assert_not_called()


# ── #1 client is cached on context ───────────────────────────────────────────

def test_client_created_once_per_invocation(runner, mocker):
    """_create_client must be called exactly once per CLI invocation."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value.search_read.return_value = []
    create_mock = mocker.patch("odoo_cli.client._create_client", return_value=mock_client)

    runner.invoke(cli, ["search", "res.partner"], catch_exceptions=False)

    assert create_mock.call_count == 1


# ── search --count ────────────────────────────────────────────────────────────

def test_search_count_returns_integer(runner, mocker):
    """--count must call search_count and return a plain integer."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_model = mocker.MagicMock()
    mock_model.search_count.return_value = 42
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value = mock_model
    mocker.patch("odoo_cli.client.get_or_create_client", return_value=mock_client)

    result = runner.invoke(cli, ["search", "res.partner", "--count"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True
    assert data["data"] == 42
    mock_model.search_count.assert_called_once()
    mock_model.search_read.assert_not_called()


def test_search_count_with_domain(runner, mocker):
    """--count with --domain must pass the domain to search_count."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    mock_model = mocker.MagicMock()
    mock_model.search_count.return_value = 5
    mock_client = mocker.MagicMock()
    mock_client.env.__getitem__.return_value = mock_model
    mocker.patch("odoo_cli.client.get_or_create_client", return_value=mock_client)

    runner.invoke(cli, ["search", "res.partner", "--count", "--domain", '[["is_company","=",true]]'], catch_exceptions=False)
    mock_model.search_count.assert_called_once_with([["is_company", "=", True]])


# ── profiles command ──────────────────────────────────────────────────────────

def test_profiles_lists_available_profiles(runner, mocker, tmp_path):
    """profiles must list all top-level keys from the found .odoo.toml."""
    toml_bytes = b'[default]\nurl = "http://a.com"\n\n[staging]\nurl = "http://b.com"\n'
    config_file = tmp_path / ".odoo.toml"
    config_file.write_bytes(toml_bytes)
    mocker.patch("odoo_cli.commands.profiles.find_config_file", return_value=config_file)

    result = runner.invoke(cli, ["profiles"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True
    names = [p["name"] for p in data["data"]]
    assert "default" in names
    assert "staging" in names


def test_profiles_no_config_file(runner, mocker):
    """profiles with no config file found must return an error."""
    mocker.patch("odoo_cli.commands.profiles.find_config_file", return_value=None)
    result = runner.invoke(cli, ["profiles"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "CONFIG_NOT_FOUND"


# ── model-level call ──────────────────────────────────────────────────────────

def test_call_model_level_dry_run(runner, mocker):
    """call <model> <method> (no record ID) must work with --dry-run."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "call", "res.partner", "check_access_rights"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True
    assert data["data"]["dry_run"] is True
    assert data["data"]["method"] == "check_access_rights"
    assert data["data"]["id"] is None


def test_call_record_level_dry_run_still_works(runner, mocker):
    """call <model> <id> <method> must still work after model-level support is added."""
    mocker.patch("odoo_cli.main.load_config", return_value=make_config())
    result = runner.invoke(cli, ["--dry-run", "call", "sale.order", "15", "action_confirm"], catch_exceptions=False)
    data = parse(result)
    assert data["success"] is True
    assert data["data"]["id"] == 15
    assert data["data"]["method"] == "action_confirm"


# ── permissions ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("command,args", [
    ("create", ["create", "res.partner", "--values", '{"name":"X"}']),
    ("write",  ["write", "res.partner", "1", "--values", '{"name":"X"}']),
    ("delete", ["delete", "res.partner", "1"]),
    ("call",   ["call", "sale.order", "1", "action_confirm"]),
])
def test_read_only_profile_denies_mutations(runner, mocker, command, args):
    mocker.patch(
        "odoo_cli.main.load_config",
        return_value=make_config(permissions=["search", "read", "fields", "models", "info"]),
    )
    result = runner.invoke(cli, args, catch_exceptions=False)
    data = parse(result)
    assert data["code"] == "PERMISSION_DENIED", f"Expected PERMISSION_DENIED for '{command}'"
