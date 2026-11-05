"""Deterministic context identity.

ERIE-authoritative identity strategy — the context_id is derived from the
investigation id + window kind + schema version, not from execution state.

  context_id = "context_" + sha256(investigation_id + "|" + window + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.context.exceptions import ContextIdentityError
from erie.context.models import ContextIdentity, ContextWindowKind
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "CONTEXT_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_context_id",
    "context_identity",
    "is_context_id",
    "normalize_investigation_id",
    "ContextIdentity",
    "ContextWindowKind",
]

IDENTITY_HASH_LENGTH = 16
CONTEXT_PREFIX = "context_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_context_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a context id (``context_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CONTEXT_PREFIX)


def normalize_investigation_id(iid: str | None) -> str:
    """Normalize an investigation id for identity derivation."""
    if not iid:
        return ""
    return str(iid).lower().strip()


def canonical_context_id(
    investigation_id: str,
    window_kind: ContextWindowKind,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic context id from investigation + window + schema version."""
    normalized = normalize_investigation_id(investigation_id)
    if not normalized:
        raise ContextIdentityError(
            "Investigation id is required for context_id derivation."
        )
    if not isinstance(window_kind, ContextWindowKind):
        raise ContextIdentityError(
            f"Context window kind is invalid for context_id derivation: {window_kind!r}."
        )
    payload = f"{normalized}{SEPARATOR}{window_kind.value}{SEPARATOR}{schema_version}"
    return f"{CONTEXT_PREFIX}{_truncate(_sha256_hex(payload))}"


def context_identity(
    investigation_id: str,
    window_kind: ContextWindowKind,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> ContextIdentity:
    """Compute the deterministic identity bundle for a context."""
    return ContextIdentity(
        context_id=canonical_context_id(
            investigation_id, window_kind, schema_version=schema_version
        ),
        investigation_id=normalize_investigation_id(investigation_id),
        window_kind=window_kind,
        schema_version=schema_version,
    )
