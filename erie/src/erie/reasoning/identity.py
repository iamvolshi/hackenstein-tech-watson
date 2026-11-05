"""Deterministic reasoning identity.

ERIE-authoritative identity strategy — the reasoning_id is derived from
the investigation's canonical id + schema version, not from execution state.

  reasoning_id = "reasoning_" + sha256(investigation_canonical_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.reasoning.exceptions import ReasoningIdentityError
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "REASONING_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_reasoning_id",
    "reasoning_identity",
    "is_reasoning_id",
    "normalize_investigation_canonical_id",
    "Investigation",
    "CanonicalInvestigation",
]

IDENTITY_HASH_LENGTH = 16
REASONING_PREFIX = "reasoning_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_reasoning_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a reasoning id (``reasoning_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(REASONING_PREFIX)


def normalize_investigation_canonical_id(cid: str | None) -> str:
    """Normalize an investigation canonical id for identity derivation."""
    if not cid:
        return ""
    return str(cid).lower().strip()


def canonical_reasoning_id(
    investigation_canonical_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic reasoning id from investigation canonical id + schema version."""
    normalized = normalize_investigation_canonical_id(investigation_canonical_id)
    if not normalized:
        raise ReasoningIdentityError(
            "Investigation canonical id is required for reasoning_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{REASONING_PREFIX}{_truncate(_sha256_hex(payload))}"


def reasoning_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> tuple[str, str]:
    """Compute the deterministic reasoning identity for an investigation.

    Returns ``(reasoning_id, canonical_id)`` where both are derived from the
    investigation's canonical id + schema version.
    """
    canonical_id = normalize_investigation_canonical_id(investigation.canonical_id)
    if not canonical_id:
        raise ReasoningIdentityError(
            "Investigation canonical id is required for reasoning identity."
        )
    reasoning_id = canonical_reasoning_id(investigation.canonical_id, schema_version=schema_version)
    return reasoning_id, canonical_id
