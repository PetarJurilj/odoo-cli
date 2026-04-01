"""Shared fixtures for odoo-cli tests."""

from __future__ import annotations

import pytest
from click.testing import CliRunner


# ── pytest CLI options for integration tests ──────────────────────────────────

def pytest_addoption(parser):
    parser.addoption("--odoo-url", default="http://localhost:17069", help="Odoo URL for integration tests")
    parser.addoption("--odoo-db", default="devel", help="Odoo database for integration tests")
    parser.addoption("--odoo-user", default="admin", help="Odoo user for integration tests")
    parser.addoption("--odoo-password", default="admin", help="Odoo password for integration tests")
    parser.addoption("--odoo-version", default="17", help="Odoo version for integration tests")


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: requires a live Odoo instance")


# ── shared fixtures ───────────────────────────────────────────────────────────

@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def base_config():
    """Minimal resolved config dict (no live Odoo needed)."""
    return {
        "url": "https://odoo.example.com",
        "db": "testdb",
        "user": "admin",
        "password": "secret",
        "version": 16,
        "permissions": None,
        "profile": "default",
        "config_dir": "/tmp",
        "_error": False,
    }


@pytest.fixture
def mock_client(mocker):
    """Return a MagicMock that quacks like an odoorpc.ODOO instance."""
    client = mocker.MagicMock()
    mocker.patch("odoo_cli.client.get_client", return_value=client)
    return client


# ── integration fixtures ──────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def odoo_opts(request):
    """Connection options read from CLI flags or environment."""
    import os
    return {
        "url": request.config.getoption("--odoo-url") or os.getenv("ODOO_URL", "http://localhost:17069"),
        "db": request.config.getoption("--odoo-db") or os.getenv("ODOO_DB", "devel"),
        "user": request.config.getoption("--odoo-user") or os.getenv("ODOO_USER", "admin"),
        "password": request.config.getoption("--odoo-password") or os.getenv("ODOO_PASSWORD", "admin"),
        "version": request.config.getoption("--odoo-version") or os.getenv("ODOO_VERSION", "17"),
    }


@pytest.fixture(scope="session")
def odoo_args(odoo_opts):
    """Flat list of global CLI flags for use in runner.invoke()."""
    return [
        "--url", odoo_opts["url"],
        "--db", odoo_opts["db"],
        "--user", odoo_opts["user"],
        "--password", odoo_opts["password"],
        "--version", odoo_opts["version"],
    ]


@pytest.fixture(scope="session")
def odoo_reachable(odoo_opts):
    """Skip the test if Odoo is not reachable."""
    import socket
    from urllib.parse import urlparse
    parsed = urlparse(odoo_opts["url"])
    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 8069)
    try:
        socket.setdefaulttimeout(3)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
    except OSError:
        pytest.skip(f"Odoo not reachable at {odoo_opts['url']}")


@pytest.fixture
def created_partner(runner, odoo_args, odoo_reachable):
    """Create a test partner and delete it after the test."""
    from odoo_cli.main import cli
    import json

    result = runner.invoke(cli, odoo_args + [
        "create", "res.partner",
        "--values", '{"name": "__test_odoo_cli__", "email": "test@odoo-cli.test"}'
    ])
    data = json.loads(result.output)
    assert data["success"], f"Failed to create test partner: {data}"
    partner_id = data["data"]["id"]

    yield partner_id

    # Cleanup
    runner.invoke(cli, odoo_args + ["delete", "res.partner", str(partner_id)])
