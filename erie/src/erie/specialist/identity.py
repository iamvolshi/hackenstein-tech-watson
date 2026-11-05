"""Deterministic specialist identity.

ERIE-authoritative identity strategy — the specialist_id is derived from the
agent id + profile + schema version, not from execution state.

  specialist_id = "specialist_" + sha256(agent_id + "|" + profile + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness participate
in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)
from erie.specialist.exceptions import SpecialistIdentityError
from erie.specialist.models import SpecialistIdentity, SpecialistProfile

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "SPECIALIST_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_specialist_id",
    "specialist_identity",
    "is_specialist_id",
    "normalize_agent_id",
    "SpecialistIdentity",
    "SpecialistProfile",
]

IDENTITY_HASH_LENGTH = 16
SPECIALIST_PREFIX = "specialist_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_specialist_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a specialist id (``specialist_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SPECIALIST_PREFIX)


def normalize_agent_id(aid: str | None) -> str:
    """Normalize an agent id for identity derivation."""
    if not aid:
        return ""
    return str(aid).lower().strip()


def canonical_specialist_id(
    agent_id: str,
    profile: SpecialistProfile,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic specialist id from agent + profile + schema version."""
    normalized = normalize_agent_id(agent_id)
    if not normalized:
        raise SpecialistIdentityError(
            "Agent id is required for specialist_id derivation."
        )
    if not isinstance(profile, SpecialistProfile):
        raise SpecialistIdentityError(
            f"Specialist profile is invalid for specialist_id derivation: {profile!r}."
        )
    payload = f"{normalized}{SEPARATOR}{profile.value}{SEPARATOR}{schema_version}"
    return f"{SPECIALIST_PREFIX}{_truncate(_sha256_hex(payload))}"


def specialist_identity(
    agent_id: str,
    profile: SpecialistProfile,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> SpecialistIdentity:
    """Compute the deterministic identity bundle for a specialist."""
    return SpecialistIdentity(
        specialist_id=canonical_specialist_id(
            agent_id, profile, schema_version=schema_version
        ),
        agent_id=normalize_agent_id(agent_id),
        profile=profile,
    )
