"""Deterministic objective identity.

ERIE-authoritative identity strategy — the objective_id is derived from the
investigation id + objective kind + schema version, not from execution state.

  objective_id = "objective_" + sha256(investigation_id + "|" + objective_kind + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.objective.exceptions import ObjectiveIdentityError
from erie.objective.models import ObjectiveIdentity, ObjectiveKind
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "OBJECTIVE_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_objective_id",
    "objective_identity",
    "is_objective_id",
    "normalize_investigation_id",
    "ObjectiveIdentity",
    "ObjectiveKind",
]

IDENTITY_HASH_LENGTH = 16
OBJECTIVE_PREFIX = "objective_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_objective_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an objective id (``objective_`` prefix)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith(OBJECTIVE_PREFIX)


def normalize_investigation_id(iid: str | None) -> str:
    """Normalize an investigation id for identity derivation."""
    if not iid:
        return ""
    return str(iid).lower().strip()


def canonical_objective_id(
    investigation_id: str,
    objective_kind: ObjectiveKind,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic objective id from investigation + kind + schema version."""
    normalized = normalize_investigation_id(investigation_id)
    if not normalized:
        raise ObjectiveIdentityError(
            "Investigation id is required for objective_id derivation."
        )
    if not isinstance(objective_kind, ObjectiveKind):
        raise ObjectiveIdentityError(
            f"Objective kind is invalid for objective_id derivation: {objective_kind!r}."
        )
    payload = (
        f"{normalized}{SEPARATOR}{objective_kind.value}{SEPARATOR}{schema_version}"
    )
    return f"{OBJECTIVE_PREFIX}{_truncate(_sha256_hex(payload))}"


def objective_identity(
    investigation_id: str,
    objective_kind: ObjectiveKind,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> ObjectiveIdentity:
    """Compute the deterministic identity bundle for an objective."""
    return ObjectiveIdentity(
        objective_id=canonical_objective_id(
            investigation_id, objective_kind, schema_version=schema_version
        ),
        investigation_id=normalize_investigation_id(investigation_id),
        objective_kind=objective_kind,
        schema_version=schema_version,
    )
