"""Tests for config resolution, walk-up discovery, and profile system."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from odoo_cli.config import find_config_file, load_config


# ── find_config_file walk-up ───────────────────────────────────────────────────

def test_find_config_file_in_same_dir(tmp_path):
    config = tmp_path / ".odoo.toml"
    config.write_text("[default]\nurl = 'http://localhost'\n")
    result = find_config_file(tmp_path)
    assert result == config


def test_find_config_file_walks_up(tmp_path):
    config = tmp_path / ".odoo.toml"
    config.write_text("[default]\nurl = 'http://localhost'\n")
    nested = tmp_path / "a" / "b" / "c"
    nested.mkdir(parents=True)
    result = find_config_file(nested)
    assert result == config


def test_find_config_file_not_found(tmp_path):
    result = find_config_file(tmp_path)
    assert result is None


def test_find_config_file_stops_at_root(tmp_path):
    # No .odoo.toml anywhere — should return None without infinite loop
    result = find_config_file(Path("/"))
    assert result is None


# #5 — odoo.toml (no dot) should be found as fallback
def test_find_config_file_without_dot_prefix(tmp_path):
    config = tmp_path / "odoo.toml"
    config.write_text("[default]\nurl = 'http://localhost'\n")
    result = find_config_file(tmp_path)
    assert result == config


def test_find_config_file_prefers_dotfile_over_plain(tmp_path):
    dotfile = tmp_path / ".odoo.toml"
    plain = tmp_path / "odoo.toml"
    dotfile.write_text("[default]\nurl = 'http://dotfile'\n")
    plain.write_text("[default]\nurl = 'http://plain'\n")
    result = find_config_file(tmp_path)
    assert result == dotfile


def test_find_config_file_without_dot_walks_up(tmp_path):
    config = tmp_path / "odoo.toml"
    config.write_text("[default]\nurl = 'http://localhost'\n")
    nested = tmp_path / "sub" / "dir"
    nested.mkdir(parents=True)
    result = find_config_file(nested)
    assert result == config


# ── profile selection ──────────────────────────────────────────────────────────

def test_load_config_default_profile(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / ".odoo.toml"
    config_file.write_text(
        '[default]\nurl = "http://default.example.com"\ndb = "defaultdb"\nversion = 16\n'
    )
    cfg = load_config("default")
    assert cfg["url"] == "http://default.example.com"
    assert cfg["db"] == "defaultdb"
    assert cfg["version"] == 16
    assert cfg["_error"] is False


def test_load_config_named_profile(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / ".odoo.toml"
    config_file.write_text(
        '[default]\nurl = "http://default.example.com"\n'
        '[staging]\nurl = "http://staging.example.com"\ndb = "stagingdb"\nversion = 17\n'
    )
    cfg = load_config("staging")
    assert cfg["url"] == "http://staging.example.com"
    assert cfg["db"] == "stagingdb"
    assert cfg["version"] == 17


def test_load_config_missing_profile(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config_file = tmp_path / ".odoo.toml"
    config_file.write_text('[default]\nurl = "http://localhost"\n')
    cfg = load_config("nonexistent")
    assert cfg["_error"] is True
    assert cfg["code"] == "PROFILE_NOT_FOUND"
    assert "nonexistent" in cfg["message"]


# ── resolution order ───────────────────────────────────────────────────────────

def test_toml_values_used(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text(
        '[default]\nurl = "http://toml.example.com"\ndb = "tomldb"\n'
    )
    cfg = load_config("default")
    assert cfg["url"] == "http://toml.example.com"
    assert cfg["db"] == "tomldb"


def test_env_file_overrides_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text(
        '[default]\nurl = "http://toml.example.com"\ndb = "tomldb"\n'
    )
    (tmp_path / ".env").write_text("ODOO_URL=http://env.example.com\n")
    cfg = load_config("default")
    assert cfg["url"] == "http://env.example.com"


def test_profile_prefixed_env_overrides_generic_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://toml.example.com"\n')
    (tmp_path / ".env").write_text(
        "ODOO_USER=generic_user\n"
        "DEFAULT_ODOO_USER=profile_user\n"
    )
    cfg = load_config("default")
    assert cfg["user"] == "profile_user"


def test_os_env_overrides_dotenv(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://toml.example.com"\n')
    (tmp_path / ".env").write_text("ODOO_DB=envfile_db\n")
    monkeypatch.setenv("ODOO_DB", "os_db")
    cfg = load_config("default")
    assert cfg["db"] == "os_db"


def test_cli_overrides_win(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://toml.example.com"\ndb = "tomldb"\n')
    (tmp_path / ".env").write_text("ODOO_DB=envdb\n")
    monkeypatch.setenv("ODOO_DB", "osdb")
    cfg = load_config("default", cli_overrides={"db": "clidb"})
    assert cfg["db"] == "clidb"


# #4 — cli_overrides uses `or` which silently drops falsy values like 0 or ""
def test_cli_override_does_not_use_falsy_check(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://toml.example.com"\ndb = "tomldb"\n')
    # version=0 is falsy but should override the toml value
    cfg = load_config("default", cli_overrides={"version": 0})
    assert cfg["version"] == 0


# ── version coercion ───────────────────────────────────────────────────────────

def test_version_defaults_to_16_when_missing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\n')
    cfg = load_config("default")
    assert cfg["version"] == 16


def test_version_from_env_string(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\n')
    monkeypatch.setenv("ODOO_VERSION", "17")
    cfg = load_config("default")
    assert cfg["version"] == 17


# #11 — invalid version string should return an error, not silently default to 16
def test_invalid_version_string_returns_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\nversion = "seventeen"\n')
    cfg = load_config("default")
    assert cfg["_error"] is True
    assert cfg["code"] == "INVALID_CONFIG"


def test_invalid_version_in_env_returns_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\n')
    monkeypatch.setenv("ODOO_VERSION", "latest")
    cfg = load_config("default")
    assert cfg["_error"] is True
    assert cfg["code"] == "INVALID_CONFIG"


# ── timeout ───────────────────────────────────────────────────────────────────

def test_timeout_defaults_to_30(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\n')
    cfg = load_config("default")
    assert cfg["timeout"] == 30


def test_timeout_from_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\ntimeout = 60\n')
    cfg = load_config("default")
    assert cfg["timeout"] == 60


def test_timeout_from_cli_override(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\n')
    cfg = load_config("default", cli_overrides={"timeout": 10})
    assert cfg["timeout"] == 10


# ── permissions ────────────────────────────────────────────────────────────────

def test_permissions_none_when_no_block(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text('[default]\nurl = "http://localhost"\n')
    cfg = load_config("default")
    assert cfg["permissions"] is None


def test_permissions_loaded_from_toml(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text(
        '[default]\nurl = "http://localhost"\n'
        '[default.permissions]\nallow = ["search", "read", "fields"]\n'
    )
    cfg = load_config("default")
    assert cfg["permissions"] == ["search", "read", "fields"]


def test_per_profile_permissions(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".odoo.toml").write_text(
        '[default]\nurl = "http://localhost"\n'
        '[production]\nurl = "http://prod.example.com"\n'
        '[production.permissions]\nallow = ["search", "read"]\n'
    )
    default_cfg = load_config("default")
    prod_cfg = load_config("production")
    assert default_cfg["permissions"] is None
    assert prod_cfg["permissions"] == ["search", "read"]
