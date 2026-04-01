"""Integration tests — require a live Odoo instance.

Run with:
    pytest -m integration
    pytest -m integration --odoo-url http://localhost:17069 --odoo-db devel \
                          --odoo-user admin --odoo-password admin

Connection defaults (can also be set via env vars ODOO_URL, ODOO_DB, etc.):
    --odoo-url      http://localhost:17069
    --odoo-db       devel
    --odoo-user     admin
    --odoo-password admin
    --odoo-version  17

NOTE: A Docker-based Odoo instance will be added for CI in a future iteration.
"""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from odoo_cli.main import cli

pytestmark = pytest.mark.integration


def parse(result):
    data = json.loads(result.output.strip())
    return data


def ok(result):
    data = parse(result)
    assert data["success"] is True, f"Expected success, got: {result.output}"
    return data["data"]


# ── search ────────────────────────────────────────────────────────────────────

def test_search_returns_list(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["search", "res.partner", "--limit", "3"])
    data = ok(result)
    assert isinstance(data, list)
    assert len(data) <= 3


def test_search_with_fields(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + [
        "search", "res.partner", "--fields", "name,email", "--limit", "3"
    ])
    data = ok(result)
    assert len(data) > 0
    for record in data:
        assert "name" in record
        assert "email" in record
        assert "id" in record


def test_search_with_domain(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + [
        "search", "res.partner",
        "--domain", '[["is_company","=",true]]',
        "--fields", "name,is_company",
        "--limit", "5",
    ])
    data = ok(result)
    for record in data:
        assert record["is_company"] is True


def test_search_with_offset(runner, odoo_args, odoo_reachable):
    result_a = runner.invoke(cli, odoo_args + [
        "search", "res.partner", "--fields", "id", "--limit", "2", "--offset", "0"
    ])
    result_b = runner.invoke(cli, odoo_args + [
        "search", "res.partner", "--fields", "id", "--limit", "2", "--offset", "1"
    ])
    data_a = ok(result_a)
    data_b = ok(result_b)
    # Second page starts where first left off
    assert data_a[1]["id"] == data_b[0]["id"]


def test_search_empty_domain(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + [
        "search", "res.partner", "--domain", "[]", "--limit", "1"
    ])
    ok(result)


# ── read ──────────────────────────────────────────────────────────────────────

def test_read_existing_record(runner, odoo_args, odoo_reachable):
    # Get an id from search first
    r = runner.invoke(cli, odoo_args + ["search", "res.partner", "--fields", "id", "--limit", "1"])
    record_id = ok(r)[0]["id"]

    result = runner.invoke(cli, odoo_args + ["read", "res.partner", str(record_id)])
    data = ok(result)
    assert data["id"] == record_id


def test_read_with_fields(runner, odoo_args, odoo_reachable):
    r = runner.invoke(cli, odoo_args + ["search", "res.partner", "--fields", "id", "--limit", "1"])
    record_id = ok(r)[0]["id"]

    result = runner.invoke(cli, odoo_args + [
        "read", "res.partner", str(record_id), "--fields", "name,email"
    ])
    data = ok(result)
    assert "name" in data
    assert "email" in data
    assert "phone" not in data


def test_read_nonexistent_record(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["read", "res.partner", "999999999"])
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "RECORD_NOT_FOUND"


# ── create / write / delete ───────────────────────────────────────────────────

def test_create_returns_id(runner, odoo_args, odoo_reachable, created_partner):
    assert isinstance(created_partner, int)
    assert created_partner > 0


def test_created_record_is_readable(runner, odoo_args, odoo_reachable, created_partner):
    result = runner.invoke(cli, odoo_args + [
        "read", "res.partner", str(created_partner), "--fields", "name,email"
    ])
    data = ok(result)
    assert data["name"] == "__test_odoo_cli__"
    assert data["email"] == "test@odoo-cli.test"


def test_write_updates_record(runner, odoo_args, odoo_reachable, created_partner):
    result = runner.invoke(cli, odoo_args + [
        "write", "res.partner", str(created_partner),
        "--values", '{"phone": "+385911234567"}'
    ])
    data = ok(result)
    assert data["updated"] is True
    assert data["id"] == created_partner

    # Verify the write took effect
    r = runner.invoke(cli, odoo_args + [
        "read", "res.partner", str(created_partner), "--fields", "phone"
    ])
    assert ok(r)["phone"] == "+385911234567"


def test_delete_removes_record(runner, odoo_args, odoo_reachable):
    # Create a dedicated record for this test (not using fixture — we delete it ourselves)
    r = runner.invoke(cli, odoo_args + [
        "create", "res.partner",
        "--values", '{"name": "__test_odoo_cli_delete__"}'
    ])
    partner_id = ok(r)["id"]

    result = runner.invoke(cli, odoo_args + ["delete", "res.partner", str(partner_id)])
    data = ok(result)
    assert data["deleted"] is True
    assert data["id"] == partner_id

    # Confirm it's gone
    r = runner.invoke(cli, odoo_args + ["read", "res.partner", str(partner_id)])
    assert parse(r)["code"] == "RECORD_NOT_FOUND"


# ── fields ────────────────────────────────────────────────────────────────────

def test_fields_returns_field_list(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["fields", "res.partner"])
    data = ok(result)
    assert isinstance(data, list)
    assert len(data) > 0
    field = data[0]
    assert "name" in field
    assert "type" in field
    assert "label" in field
    assert "required" in field
    assert "readonly" in field


def test_fields_filter(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["fields", "res.partner", "--filter", "name,email"])
    data = ok(result)
    names = [f["name"] for f in data]
    assert set(names) == {"name", "email"}


def test_fields_unknown_model(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["fields", "nonexistent.model.xyz"])
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "MODEL_NOT_FOUND"


# ── models ────────────────────────────────────────────────────────────────────

def test_models_returns_list(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["models"])
    data = ok(result)
    assert isinstance(data, list)
    assert len(data) > 0
    assert "model" in data[0]
    assert "name" in data[0]


def test_models_filter(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["models", "--filter", "res.partner"])
    data = ok(result)
    assert any(m["model"] == "res.partner" for m in data)


# ── info ──────────────────────────────────────────────────────────────────────

def test_info_returns_metadata(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["info", "res.partner"])
    data = ok(result)
    assert data["model"] == "res.partner"
    assert "name" in data
    assert "description" in data
    assert "inherited_models" in data
    assert isinstance(data["record_count"], int)


def test_info_unknown_model(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["info", "nonexistent.model.xyz"])
    data = parse(result)
    assert data["success"] is False
    assert data["code"] == "MODEL_NOT_FOUND"


# ── call ──────────────────────────────────────────────────────────────────────

def test_call_no_args(runner, odoo_args, odoo_reachable, created_partner):
    """name_get is a safe read-only method on every model."""
    result = runner.invoke(cli, odoo_args + [
        "call", "res.partner", str(created_partner), "name_get"
    ])
    data = ok(result)
    # name_get returns [[id, display_name]]
    assert isinstance(data, list)
    assert data[0][0] == created_partner


def test_call_with_dict_arg(runner, odoo_args, odoo_reachable, created_partner):
    """write() takes a dict — verify the value is persisted."""
    result = runner.invoke(cli, odoo_args + [
        "call", "res.partner", str(created_partner), "write",
        "--args", '[{"phone": "+385911111111"}]',
    ])
    data = ok(result)
    assert data is True

    # Confirm the write took effect
    r = runner.invoke(cli, odoo_args + [
        "read", "res.partner", str(created_partner), "--fields", "phone"
    ])
    assert ok(r)["phone"] == "+385911111111"


def test_call_action_method_returns_result(runner, odoo_args, odoo_reachable):
    """Action methods (e.g. button_draft on account.move) return an action dict or null."""
    # Find a posted invoice to reset
    r = runner.invoke(cli, odoo_args + [
        "search", "account.move",
        "--domain", '[["move_type","=","out_invoice"],["state","=","posted"]]',
        "--fields", "id,state",
        "--limit", "1",
    ])
    records = ok(r)
    if not records:
        pytest.skip("No posted invoice found to test button_draft")

    invoice_id = records[0]["id"]
    result = runner.invoke(cli, odoo_args + [
        "call", "account.move", str(invoice_id), "button_draft"
    ])
    data = ok(result)
    # button_draft returns None (null) or an action dict — both are valid
    assert data is None or isinstance(data, dict)

    # Restore to posted state
    runner.invoke(cli, odoo_args + [
        "call", "account.move", str(invoice_id), "action_post"
    ])


def test_call_frozendict_result_is_serializable(runner, odoo_args, odoo_reachable, created_partner):
    """Methods that return Odoo action dicts (frozendict) must not crash serialization."""
    result = runner.invoke(cli, odoo_args + [
        "call", "res.partner", str(created_partner), "get_formview_action"
    ])
    # Must not raise or return UNKNOWN_ERROR — result shape may vary by Odoo version
    data = parse(result)
    assert data["success"] is True
    assert "data" in data


def test_call_invalid_method(runner, odoo_args, odoo_reachable, created_partner):
    result = runner.invoke(cli, odoo_args + [
        "call", "res.partner", str(created_partner), "nonexistent_method_xyz"
    ])
    data = parse(result)
    assert data["success"] is False


# ── raw flag ──────────────────────────────────────────────────────────────────

def test_raw_flag_skips_envelope(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + [
        "--raw", "search", "res.partner", "--fields", "id", "--limit", "1"
    ])
    data = parse(result)
    assert isinstance(data, list)
    assert "success" not in data


# ── search --count ────────────────────────────────────────────────────────────

def test_search_count_returns_integer(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + ["search", "res.partner", "--count"])
    data = ok(result)
    assert isinstance(data, int)
    assert data > 0


def test_search_count_with_domain(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + [
        "search", "res.partner",
        "--count",
        "--domain", '[["is_company","=",true]]',
    ])
    data = ok(result)
    assert isinstance(data, int)


def test_search_count_ignores_limit_and_fields(runner, odoo_args, odoo_reachable):
    """--count with --limit / --fields must still return a plain integer, not a list."""
    result = runner.invoke(cli, odoo_args + [
        "search", "res.partner", "--count", "--limit", "1", "--fields", "name"
    ])
    data = ok(result)
    assert isinstance(data, int)


# ── model-level call ──────────────────────────────────────────────────────────

def test_call_model_level_no_record_id(runner, odoo_args, odoo_reachable):
    """call <model> <method> without --id must succeed for class-level methods."""
    result = runner.invoke(cli, odoo_args + [
        "call", "res.partner", "check_access_rights", "--args", '["read", false]'
    ])
    data = ok(result)
    # check_access_rights returns True/False
    assert isinstance(data, bool)


def test_call_record_level_with_id_still_works(runner, odoo_args, odoo_reachable, created_partner):
    """Existing <model> <id> <method> syntax must still function."""
    result = runner.invoke(cli, odoo_args + [
        "call", "res.partner", str(created_partner), "name_get"
    ])
    data = ok(result)
    assert isinstance(data, list)
    assert data[0][0] == created_partner


# ── unicode ───────────────────────────────────────────────────────────────────

def test_non_ascii_names_are_not_escaped(runner, odoo_args, odoo_reachable):
    result = runner.invoke(cli, odoo_args + [
        "search", "res.partner",
        "--domain", '[["name","ilike","Areži"]]',
        "--fields", "name",
        "--limit", "1",
    ])
    # If the record exists, verify it's not \uXXXX escaped
    if parse(result)["success"] and parse(result)["data"]:
        assert "\\u" not in result.output
