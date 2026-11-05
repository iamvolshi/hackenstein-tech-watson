"""Deterministic runtime identity.

ERIE-authoritative identity strategy — the runtime_id is derived from the
session id + schema version, not from execution state.

  runtime_id = "runtime_" + sha256(session_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no runtime-generated
randomness participate in identity. Results are reproducible from identical
inputs.
"""

from __future__ import annotations

from erie.runtime.exceptions import RuntimeIdentityError
from erie.runtime.models import RuntimeIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "RUNTIME_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_runtime_id",
    "runtime_identity",
    "is_runtime_id",
    "normalize_session_id",
    "RuntimeIdentity",
]

IDENTITY_HASH_LENGTH = 16
RUNTIME_PREFIX = "runtime_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_runtime_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a runtime id (``runtime_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RUNTIME_PREFIX)


def normalize_session_id(sid: str | None) -> str:
    """Normalize a session id for identity derivation."""
    if not sid:
        return ""
    return str(sid).lower().strip()


def canonical_runtime_id(
    session_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic runtime id from session id + schema version."""
    normalized = normalize_session_id(session_id)
    if not normalized:
        raise RuntimeIdentityError(
            "Session id is required for runtime_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{RUNTIME_PREFIX}{_truncate(_sha256_hex(payload))}"


def runtime_identity(
    session_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> RuntimeIdentity:
    """Compute the deterministic identity bundle for a runtime."""
    return RuntimeIdentity(
        runtime_id=canonical_runtime_id(session_id, schema_version=schema_version),
        session_id=normalize_session_id(session_id),
    )
