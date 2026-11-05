"""Deterministic capability identity.

ERIE-authoritative identity strategy — the capability_id is derived from the
capability name + schema version, not from execution state.

  capability_id = "capability_" + sha256(capability_name + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.capability.exceptions import CapabilityIdentityError
from erie.capability.models import CapabilityIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "CAPABILITY_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_capability_id",
    "capability_identity",
    "is_capability_id",
    "normalize_capability_name",
    "CapabilityIdentity",
]

IDENTITY_HASH_LENGTH = 16
CAPABILITY_PREFIX = "capability_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_capability_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a capability id (``capability_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CAPABILITY_PREFIX)


def normalize_capability_name(name: str | None) -> str:
    """Normalize a capability name for identity derivation."""
    if not name:
        return ""
    return str(name).lower().strip()


def canonical_capability_id(
    capability_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic capability id from name + schema version."""
    normalized = normalize_capability_name(capability_name)
    if not normalized:
        raise CapabilityIdentityError(
            "Capability name is required for capability_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{CAPABILITY_PREFIX}{_truncate(_sha256_hex(payload))}"


def capability_identity(
    capability_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> CapabilityIdentity:
    """Compute the deterministic identity bundle for a capability."""
    return CapabilityIdentity(
        capability_id=canonical_capability_id(
            capability_name, schema_version=schema_version
        ),
        capability_name=normalize_capability_name(capability_name),
        schema_version=schema_version,
    )
