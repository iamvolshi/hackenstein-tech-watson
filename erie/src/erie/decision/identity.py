"""Deterministic decision identity.

ERIE-authoritative identity strategy — the decision_id is derived from the
decision type + selected reference + schema version, not from execution state.

  decision_id = "decision_" + sha256(decision_type + "|" + selected_reference + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.decision.exceptions import DecisionIdentityError
from erie.decision.models import DecisionIdentity, DecisionType
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "DECISION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_decision_id",
    "decision_identity",
    "is_decision_id",
    "normalize_reference",
    "DecisionIdentity",
    "DecisionType",
]

IDENTITY_HASH_LENGTH = 16
DECISION_PREFIX = "decision_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_decision_id(did: str | None) -> bool:
    """True if ``did`` looks like a decision id (``decision_`` prefix)."""
    return bool(did) and isinstance(did, str) and did.startswith(DECISION_PREFIX)


def normalize_reference(reference: str | None) -> str:
    """Normalize a reference string for identity derivation."""
    if not reference:
        return ""
    return str(reference).lower().strip()


def canonical_decision_id(
    decision_type: DecisionType,
    selected_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic decision id from type + selected reference + schema version."""
    if not isinstance(decision_type, DecisionType):
        raise DecisionIdentityError(
            f"Decision type is invalid for decision_id derivation: {decision_type!r}."
        )
    normalized = normalize_reference(selected_reference)
    if not normalized:
        raise DecisionIdentityError(
            "Selected reference is required for decision_id derivation."
        )
    payload = f"{decision_type.value}{SEPARATOR}{normalized}{SEPARATOR}{schema_version}"
    return f"{DECISION_PREFIX}{_truncate(_sha256_hex(payload))}"


def decision_identity(
    decision_type: DecisionType,
    selected_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> DecisionIdentity:
    """Compute the deterministic identity bundle for a decision."""
    return DecisionIdentity(
        decision_id=canonical_decision_id(
            decision_type, selected_reference, schema_version=schema_version
        ),
        decision_type=decision_type,
        selected_reference=normalize_reference(selected_reference),
        schema_version=schema_version,
    )
