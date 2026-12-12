"""Test helpers shared by unit and integration tests (no fixtures here)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
FRONTEND_TYPES = BACKEND_DIR.parent / "frontend" / "src" / "types" / "index.ts"

_INTERFACE_RE = re.compile(
    r"export interface (\w+)(?:<[^>]*>)?(?:\s+extends\s+([\w<>, ]+?))?\s*\{(.*?)\n\}", re.S
)
_FIELD_RE = re.compile(r"^\s*(\w+)(\?)?\s*:", re.M)


def alembic_config() -> Any:
    """An Alembic Config that does not re-run ``fileConfig`` (keeps pytest logging intact)."""
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return cfg


def make_auth_headers(user: Any) -> dict[str, str]:
    """``Authorization`` header with a fresh access token for ``user``."""
    from app.auth.security import create_access_token

    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def utc(year: int, month: int, day: int, hour: int = 12) -> datetime:
    """Aware UTC datetime helper for controlled ``created_at`` values."""
    return datetime(year, month, day, hour, tzinfo=UTC)


@cache
def _parse_ts_interfaces() -> dict[str, tuple[set[str], set[str], list[str]]]:
    """Parse ``frontend/src/types/index.ts`` -> {name: (required, optional, extends)}."""
    source = FRONTEND_TYPES.read_text(encoding="utf-8")
    # Drop /** ... */ and // comments so commented text never looks like a field.
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    source = re.sub(r"//[^\n]*", "", source)
    result: dict[str, tuple[set[str], set[str], list[str]]] = {}
    for name, extends, body in _INTERFACE_RE.findall(source):
        required: set[str] = set()
        optional: set[str] = set()
        for field, opt in _FIELD_RE.findall(body):
            (optional if opt else required).add(field)
        parents = [p.strip() for p in extends.split(",") if p.strip()] if extends else []
        result[name] = (required, optional, parents)
    return result


def ts_fields(interface: str) -> tuple[set[str], set[str]]:
    """(required, optional) field names of a TS interface, including inherited ones.

    Skips the calling test when the frontend sources are not available (e.g. a backend-only
    checkout or Docker build context).
    """
    if not FRONTEND_TYPES.exists():
        pytest.skip(f"frontend types not found at {FRONTEND_TYPES}")
    interfaces = _parse_ts_interfaces()
    if interface not in interfaces:
        raise KeyError(f"interface {interface!r} not found in {FRONTEND_TYPES}")
    required, optional, parents = interfaces[interface]
    required, optional = set(required), set(optional)
    for parent in parents:
        parent_name = parent.split("<")[0]
        if parent_name in interfaces:
            p_req, p_opt = ts_fields(parent_name)
            required |= p_req
            optional |= p_opt
    return required, optional


def assert_matches_ts(payload: dict[str, object], interface: str) -> None:
    """Assert a JSON object has exactly the fields of the given frontend TS interface.

    Every required TS field must be present; no key may be absent from the interface.
    """
    required, optional = ts_fields(interface)
    keys = set(payload)
    missing = required - keys
    unexpected = keys - required - optional
    assert not missing, f"{interface}: response is missing {sorted(missing)}"
    assert not unexpected, f"{interface}: response has unknown keys {sorted(unexpected)}"
