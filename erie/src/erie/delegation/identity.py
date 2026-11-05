"""Deterministic delegation identity.

ERIE-authoritative identity strategy — the delegation_id is derived from the
assigning participant + receiving participant + assignment reference + schema
version, not from execution state.

  delegation_id = "delegation_" + sha256(source_id + "|" + target_id + "|" + assignment_reference + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness participate
in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.delegation.exceptions import DelegationIdentityError
from erie.delegation.models import DelegationIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "DELEGATION_PREFIX",
    "AGENT_PREFIX",
    "SPECIALIST_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_delegation_id",
    "delegation_identity",
    "is_delegation_id",
    "is_participant_id",
    "normalize_participant_id",
    "DelegationIdentity",
]

IDENTITY_HASH_LENGTH = 16
DELEGATION_PREFIX = "delegation_"
AGENT_PREFIX = "agent_"
SPECIALIST_PREFIX = "specialist_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_delegation_id(did: str | None) -> bool:
    """True if ``did`` looks like a delegation id (``delegation_`` prefix)."""
    return bool(did) and isinstance(did, str) and did.startswith(DELEGATION_PREFIX)


def is_participant_id(pid: str | None) -> bool:
    """True if ``pid`` references a runtime participant (Agent or Specialist)."""
    return bool(pid) and isinstance(pid, str) and (
        pid.startswith(AGENT_PREFIX) or pid.startswith(SPECIALIST_PREFIX)
    )


def normalize_participant_id(pid: str | None) -> str:
    """Normalize a participant id for identity derivation."""
    if not pid:
        return ""
    return str(pid).lower().strip()


def canonical_delegation_id(
    source_id: str,
    target_id: str,
    assignment_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic delegation id from source + target + reference + version."""
    normalized_source = normalize_participant_id(source_id)
    normalized_target = normalize_participant_id(target_id)
    normalized_reference = str(assignment_reference).strip()

    if not normalized_source:
        raise DelegationIdentityError(
            "Source id is required for delegation_id derivation."
        )
    if not normalized_target:
        raise DelegationIdentityError(
            "Target id is required for delegation_id derivation."
        )
    if not normalized_reference:
        raise DelegationIdentityError(
            "Assignment reference is required for delegation_id derivation."
        )

    payload = (
        f"{normalized_source}{SEPARATOR}{normalized_target}{SEPARATOR}"
        f"{normalized_reference}{SEPARATOR}{schema_version}"
    )
    return f"{DELEGATION_PREFIX}{_truncate(_sha256_hex(payload))}"


def delegation_identity(
    source_id: str,
    target_id: str,
    assignment_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> DelegationIdentity:
    """Compute the deterministic identity bundle for a delegation."""
    return DelegationIdentity(
        delegation_id=canonical_delegation_id(
            source_id,
            target_id,
            assignment_reference,
            schema_version=schema_version,
        ),
        source_id=normalize_participant_id(source_id),
        target_id=normalize_participant_id(target_id),
        assignment_reference=normalize_participant_id(assignment_reference)
        or str(assignment_reference).strip(),
        schema_version=schema_version,
    )
