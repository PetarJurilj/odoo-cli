# odoo-cli

Machine-readable CLI for interacting with Odoo ERP via RPC.
Designed for AI agents — all output is JSON.

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)

## Install

```bash
uv tool install .
```

This adds the `odoo-cli` command to your PATH.

## Quickstart

**1. Create `.odoo.toml`** in your project directory:

```toml
[default]
url = "https://myodoo.example.com"
db = "mydb"
version = 16
```

**2. Create `.env`** (never commit this):

```
ODOO_USER=admin
ODOO_PASSWORD=secret
```

**3. Run:**

```bash
odoo-cli search res.partner --limit 5
odoo-cli read res.partner 1 --fields name,email
odoo-cli create res.partner --values '{"name":"Acme","is_company":true}'
odoo-cli write res.partner 1 --values '{"phone":"+1234567890"}'
odoo-cli delete res.partner 99
odoo-cli fields res.partner --filter name,email
odoo-cli models --filter sale
odoo-cli info sale.order
odoo-cli call sale.order 15 action_confirm
```

## Multiple Environments

```toml
# .odoo.toml
[default]
url = "http://localhost:8069"
db = "dev"
version = 16

[staging]
url = "https://staging.example.com"
db = "staging_db"
version = 16

[production]
url = "https://prod.example.com"
db = "prod_db"
version = 17

[production.permissions]
allow = ["search", "read", "fields", "models", "info"]
```

```bash
odoo-cli --profile staging search res.partner
odoo-cli --profile production info sale.order
```

## Development

```bash
uv sync
uv run pytest
```

## Documentation

See [AGENTS.md](AGENTS.md) for the full command reference, chaining examples, and agent system prompt.
