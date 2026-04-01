# odoo-cli — Agent Reference

## Overview

`odoo-cli` is a machine-readable CLI for Odoo ERP via RPC.
Every command outputs a single line of JSON to stdout — either a success envelope or an error envelope.
No exceptions are raised; all errors are captured and returned as JSON.

---

## Configuration

### Files

| File | Purpose | Commit? |
|------|---------|---------|
| `.odoo.toml` | Connection profiles (non-secret) | Yes |
| `.env` | Credentials | **No** |

### `.odoo.toml` — multiple profiles

```toml
[default]
url = "https://myodoo.example.com"
db = "mydb"
version = 16

[default.permissions]
allow = ["search", "read", "fields", "models", "info"]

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

File discovery: walks up from the current directory (like git) until `.odoo.toml` is found.

### `.env` — credentials

```
# Shared fallback
ODOO_USER=admin
ODOO_PASSWORD=secret

# Profile-specific (takes precedence over shared)
STAGING_ODOO_USER=staging_admin
STAGING_ODOO_PASSWORD=staging_secret
PRODUCTION_ODOO_USER=prod_readonly
PRODUCTION_ODOO_PASSWORD=prod_secret
```

### Resolution order (last wins)

1. `.odoo.toml` profile section
2. `.env` shared variables (`ODOO_*`)
3. `.env` profile-prefixed variables (`<PROFILE>_ODOO_*`)
4. OS environment variables (same naming)
5. CLI flags (`--url`, `--db`, `--user`, `--password`, `--version`)

### Selecting a profile

```bash
odoo-cli --profile staging search res.partner
ODOO_PROFILE=production odoo-cli search res.partner
```

---

## Global Flags

These flags apply to every command and must come **before** the command name.

| Flag | Description | Default |
|------|-------------|---------|
| `--profile NAME` | Connection profile to use | `default` |
| `--url URL` | Odoo base URL | from config |
| `--db NAME` | Database name | from config |
| `--user NAME` | Username | from config |
| `--password PWD` | Password | from config |
| `--version INT` | Odoo version (12–17+) | `16` |
| `--raw` | Skip success/error envelope | false |
| `--dry-run` | Validate inputs, skip RPC call | false |

---

## Output Format

### Success

```json
{"success": true, "data": <result>}
```

### Error

```json
{"success": false, "error": "Human readable message", "code": "ERROR_CODE"}
```

### Error codes

| Code | Meaning |
|------|---------|
| `CONNECTION_ERROR` | Cannot reach Odoo server |
| `AUTH_ERROR` | Login failed or access denied |
| `MODEL_NOT_FOUND` | Model does not exist in this Odoo instance |
| `RECORD_NOT_FOUND` | Record ID does not exist |
| `INVALID_DOMAIN` | Domain is not valid JSON or not a list |
| `INVALID_VALUES` | Values is not valid JSON or not an object |
| `METHOD_NOT_FOUND` | Method does not exist on the model |
| `VERSION_NOT_SUPPORTED` | Feature not available in this Odoo version |
| `PERMISSION_DENIED` | Command not in the allowed list for this profile |
| `PROFILE_NOT_FOUND` | Named profile not in `.odoo.toml` |
| `UNKNOWN_ERROR` | Unexpected RPC or server error |

**Important for agents:** If you receive `PERMISSION_DENIED` or `PROFILE_NOT_FOUND`, do not retry — these are configuration errors, not transient failures.

---

## Commands

### `odoo-cli search <model>`

Search records using a domain filter.

```bash
odoo-cli search res.partner
odoo-cli search res.partner --domain '[["is_company","=",true]]' --fields name,email --limit 10 --offset 0
```

| Flag | Default | Description |
|------|---------|-------------|
| `--domain` | `[]` | JSON array domain filter |
| `--fields` | all | Comma-separated field names to return |
| `--limit` | `10` | Max records |
| `--offset` | `0` | Pagination offset |

**Output:**
```json
{"success": true, "data": [{"id": 1, "name": "Acme Corp", "email": "info@acme.com"}]}
```

---

### `odoo-cli read <model> <id>`

Read a single record by ID.

```bash
odoo-cli read res.partner 42
odoo-cli read res.partner 42 --fields name,email,phone
```

**Output:**
```json
{"success": true, "data": {"id": 42, "name": "Acme Corp", "email": "info@acme.com"}}
```

---

### `odoo-cli create <model>`

Create a new record.

```bash
odoo-cli create res.partner --values '{"name":"Acme Corp","is_company":true}'
```

**Output:**
```json
{"success": true, "data": {"id": 99}}
```

---

### `odoo-cli write <model> <id>`

Update fields on an existing record.

```bash
odoo-cli write res.partner 42 --values '{"phone":"+1234567890"}'
```

**Output:**
```json
{"success": true, "data": {"id": 42, "updated": true}}
```

---

### `odoo-cli delete <model> <id>`

Delete a record.

```bash
odoo-cli delete res.partner 42
```

**Output:**
```json
{"success": true, "data": {"id": 42, "deleted": true}}
```

---

### `odoo-cli call <model> <id> <method>`

Call an arbitrary method on a record.

```bash
# No arguments — action/button methods
odoo-cli call sale.order 15 action_confirm
odoo-cli call account.move 28 button_draft

# With a dict argument — write or any method that takes a mapping
odoo-cli call account.move 28 write --args '[{"ref": "INV-REF-001"}]'

# With multiple positional arguments
odoo-cli call res.partner 1 some_method --args '["string_arg", 42]'
```

| Flag | Default | Description |
|------|---------|-------------|
| `--args` | none | JSON array where each element is one positional argument |

`--args` is always a JSON **array**. Each element maps to one positional argument after the record ID. For methods that take a single dict (like `write`), wrap it in an array: `'[{"key": "value"}]'`.

**Output — action-less method (returns true/null):**
```json
{"success": true, "data": true}
```

**Output — action method (returns an Odoo action dict):**
```json
{"success": true, "data": {"type": "ir.actions.act_window", "res_model": "sale.order", ...}}
```

**Note:** Odoo 17 returns `frozendict` objects in action results. `odoo-cli` automatically normalises these to plain JSON dicts.

---

### `odoo-cli fields <model>`

List fields of a model.

```bash
odoo-cli fields res.partner
odoo-cli fields res.partner --filter name,email,phone
```

**Output:**
```json
{
  "success": true,
  "data": [
    {"name": "email", "type": "char", "label": "Email", "required": false, "readonly": false},
    {"name": "name",  "type": "char", "label": "Name",  "required": true,  "readonly": false}
  ]
}
```

---

### `odoo-cli models`

List all available models.

```bash
odoo-cli models
odoo-cli models --filter sale
```

**Output:**
```json
{"success": true, "data": [{"model": "sale.order", "name": "Sales Order"}]}
```

---

### `odoo-cli info <model>`

Show metadata about a model.

```bash
odoo-cli info sale.order
```

**Output:**
```json
{
  "success": true,
  "data": {
    "model": "sale.order",
    "name": "Sales Order",
    "description": "",
    "inherited_models": ["mail.thread", "mail.activity.mixin"],
    "record_count": 142
  }
}
```

---

## Chaining Commands (example)

Find all confirmed sales orders, read the first one, then update its note:

```bash
# 1. Search for confirmed orders
odoo-cli search sale.order \
  --domain '[["state","=","sale"]]' \
  --fields name,state \
  --limit 1

# Output: {"success": true, "data": [{"id": 15, "name": "S00015", "state": "sale"}]}

# 2. Read full details of order 15
odoo-cli read sale.order 15 --fields name,partner_id,amount_total,note

# 3. Update the internal note
odoo-cli write sale.order 15 --values '{"note":"Reviewed by agent"}'
```

---

## Permission System

Permissions are defined per profile in `.odoo.toml`:

```toml
[production.permissions]
allow = ["search", "read", "fields", "models", "info"]
```

- If `[permissions]` is **omitted**, all commands are allowed.
- If `allow` is defined, only listed commands run — everything else returns `PERMISSION_DENIED`.
- `--dry-run` always bypasses permission checks (it makes no mutations).

### Suggested permission groupings

| Group | Commands |
|-------|----------|
| **read-only** | `search`, `read`, `fields`, `models`, `info` |
| **read-write** | above + `create`, `write` |
| **full** | above + `delete`, `call` |

**For agents:** If a command returns `PERMISSION_DENIED`, do not retry with different arguments. The environment is configured to disallow that operation. Report the restriction to the user.

---

## System Prompt Snippet

Paste this into your agent's system prompt to give it full context:

```
You have access to `odoo-cli`, a JSON-output CLI for Odoo ERP.

Usage: odoo-cli [--profile PROFILE] [--raw] [--dry-run] <command> [options]

Commands:
  search <model>           Search records (--domain, --fields, --limit, --offset)
  read <model> <id>        Read one record (--fields)
  create <model>           Create record (--values JSON object)
  write <model> <id>       Update record (--values JSON object)
  delete <model> <id>      Delete record
  call <model> <id> <fn>   Call model method (--args JSON array)
  fields <model>           List fields (--filter)
  models                   List models (--filter)
  info <model>             Model metadata + record count

All output: {"success": true, "data": ...} or {"success": false, "error": "...", "code": "..."}

Rules:
- Parse stdout as JSON before using values.
- On PERMISSION_DENIED or PROFILE_NOT_FOUND: do NOT retry — report to user.
- Use --dry-run to validate create/write/delete inputs before executing.
- Use --profile <name> to target staging/production environments.
- Domain filters are JSON arrays: '[["field","operator","value"]]'
- Values are JSON objects: '{"field": "value"}'
```
