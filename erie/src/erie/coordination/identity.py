"""Deterministic coordination identity.

ERIE-authoritative identity strategy — the coordination_id is derived from the
objective id + schema version, not from execution state.

  coordination_id = "coordination_" + sha256(objective_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.coordination.exceptions import CoordinationIdentityError
from erie.coordination.models import CoordinationIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "COORDINATION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_coordination_id",
    "coordination_identity",
    "is_coordination_id",
    "normalize_objective_id",
    "CoordinationIdentity",
]

IDENTITY_HASH_LENGTH = 16
COORDINATION_PREFIX = "coordination_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_coordination_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a coordination id (``coordination_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(COORDINATION_PREFIX)


def normalize_objective_id(objective_id: str | None) -> str:
    """Normalize an objective id for identity derivation."""
    if not objective_id:
        return ""
    return str(objective_id).lower().strip()


def canonical_coordination_id(
    objective_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic coordination id from objective id + schema version."""
    normalized = normalize_objective_id(objective_id)
    if not normalized:
        raise CoordinationIdentityError(
            "Objective id is required for coordination_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{COORDINATION_PREFIX}{_truncate(_sha256_hex(payload))}"


def coordination_identity(
    objective_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> CoordinationIdentity:
    """Compute the deterministic identity bundle for a coordination."""
    return CoordinationIdentity(
        coordination_id=canonical_coordination_id(
            objective_id, schema_version=schema_version
        ),
        objective_id=normalize_objective_id(objective_id),
        schema_version=schema_version,
    )
