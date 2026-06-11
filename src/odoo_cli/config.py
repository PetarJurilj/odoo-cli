"""Config resolution for odoo-cli.

Resolution order (last wins):
  1. .odoo.toml profile section
  2. .env shared credentials  (ODOO_*)
  3. .env per-profile credentials  (<PROFILE>_ODOO_*)
  4. Environment variables (same naming as above)
  5. CLI flags
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from dotenv import dotenv_values


def find_config_file(start: Path | None = None) -> Path | None:
    """Walk up from *start* (default: cwd) to find .odoo.toml or odoo.toml.

    Dotfile (.odoo.toml) takes precedence when both exist in the same directory.
    """
    current = (start or Path.cwd()).resolve()
    while True:
        for name in (".odoo.toml", "odoo.toml"):
            candidate = current / name
            if candidate.is_file():
                return candidate
        parent = current.parent
        if parent == current:
            return None
        current = parent


def _env_key(profile: str, name: str) -> str:
    """Return the profile-prefixed env var name, e.g. STAGING_ODOO_URL."""
    return f"{profile.upper()}_ODOO_{name.upper()}"


def _generic_key(name: str) -> str:
    """Return the generic env var name, e.g. ODOO_URL."""
    return f"ODOO_{name.upper()}"


def load_config(
    profile: str = "default",
    *,
    cli_overrides: dict | None = None,
) -> dict:
    """Return a resolved config dict for *profile*.

    Keys: url, db, user, password, version, permissions, profile, config_dir.
    Raises SystemExit via output.error() on missing profile.
    Returns a plain dict; callers handle missing keys.
    """
    config_file = find_config_file()
    toml_data: dict = {}
    env_dir: Path | None = None

    if config_file:
        with config_file.open("rb") as f:
            raw = tomllib.load(f)
        env_dir = config_file.parent
        if profile not in raw:
            return {
                "_error": True,
                "code": "PROFILE_NOT_FOUND",
                "message": f"Profile '{profile}' not found in {config_file}. "
                f"Available profiles: {', '.join(raw.keys())}",
            }
        toml_data = raw[profile]

    # Load .env from config dir (if found)
    env_values: dict[str, str | None] = {}
    if env_dir:
        env_file = env_dir / ".env"
        if env_file.is_file():
            env_values = dotenv_values(env_file)
        # Also honour a profile-specific .env.<profile> if it exists
        profile_env_file = env_dir / f".env.{profile}"
        if profile_env_file.is_file():
            env_values.update(dotenv_values(profile_env_file))

    def resolve(name: str) -> str | None:
        """Resolve a single config key through the priority chain."""
        # 1. toml
        value = toml_data.get(name)
        # 2. generic env var from .env
        generic = _generic_key(name)
        if env_values.get(generic) is not None:
            value = env_values[generic]
        # 3. profile-prefixed env var from .env
        prefixed = _env_key(profile, name)
        if env_values.get(prefixed) is not None:
            value = env_values[prefixed]
        # 4. generic OS env var
        if os.environ.get(generic) is not None:
            value = os.environ[generic]
        # 5. profile-prefixed OS env var
        if os.environ.get(prefixed) is not None:
            value = os.environ[prefixed]
        return value

    overrides = cli_overrides or {}

    def override(key: str):
        """Return CLI override if present, else resolved value."""
        return overrides[key] if key in overrides else resolve(key)

    url = override("url")
    db = override("db")
    user = override("user")
    password = override("password")

    raw_version = override("version")
    if raw_version is None:
        version = 16
    else:
        try:
            version = int(raw_version)
        except (ValueError, TypeError):
            return {
                "_error": True,
                "code": "INVALID_CONFIG",
                "message": f"Invalid version value '{raw_version}': must be an integer (e.g. 16, 17).",
            }

    raw_timeout = override("timeout")
    try:
        timeout = int(raw_timeout) if raw_timeout is not None else 30
    except (ValueError, TypeError):
        timeout = 30

    # Permissions: read from toml profile sub-table
    permissions: list[str] | None = None
    if "permissions" in toml_data:
        allow = toml_data["permissions"].get("allow")
        if isinstance(allow, list):
            permissions = [str(c) for c in allow]

    return {
        "url": url,
        "db": db,
        "user": user,
        "password": password,
        "version": version,
        "timeout": timeout,
        "protocol": override("protocol"),
        "permissions": permissions,  # None = all allowed
        "profile": profile,
        "config_dir": str(env_dir) if env_dir else None,
        "_error": False,
    }
