"""JSON output helpers.

All output goes to stdout as a single JSON line.
Never raises — callers use sys.exit() after error() if needed.
"""

from __future__ import annotations

import json
import sys

CODES = frozenset({
    "CONNECTION_ERROR",
    "AUTH_ERROR",
    "MODEL_NOT_FOUND",
    "RECORD_NOT_FOUND",
    "INVALID_DOMAIN",
    "INVALID_VALUES",
    "METHOD_NOT_FOUND",
    "VERSION_NOT_SUPPORTED",
    "PERMISSION_DENIED",
    "PROFILE_NOT_FOUND",
    "INVALID_CONFIG",
    "CONFIG_NOT_FOUND",
    "UNKNOWN_ERROR",
})


def _sanitize(obj: object) -> object:
    """Recursively convert non-JSON-serializable Odoo types to plain Python.

    Odoo 17 returns frozendict in many places (contexts, actions, etc.).
    json.dumps chokes on frozendict keys, so we normalise the entire result
    before serialising.
    """
    if isinstance(obj, dict):
        return {_sanitize(k): _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(i) for i in obj]
    # frozendict and any other dict-like objects
    try:
        return {_sanitize(k): _sanitize(v) for k, v in dict(obj).items()}
    except (TypeError, ValueError):
        pass
    # Fallback: convert to string so we never crash
    if not isinstance(obj, (str, int, float, bool, type(None))):
        return str(obj)
    return obj


def success(data: object, *, raw: bool = False) -> None:
    data = _sanitize(data)
    if raw:
        print(json.dumps(data, ensure_ascii=False))
    else:
        print(json.dumps({"success": True, "data": data}, ensure_ascii=False))


def error(message: str, code: str, *, exit_code: int = 1) -> None:
    if code not in CODES:
        code = "UNKNOWN_ERROR"
    print(json.dumps({"success": False, "error": message, "code": code}, ensure_ascii=False))
    sys.exit(exit_code)
