"""Deterministic policy identity.

ERIE-authoritative identity strategy — the policy_id is a content-derived
or human-assigned canonical identifier. The canonical_id is derived from
it + schema version via sha256, enabling reproducible identity.

  canonical_id = "policy_" + sha256(normalized_policy_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.policy.models import Policy, PolicySet
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "POLICY_PREFIX",
    "SET_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_policy_id",
    "canonical_set_id",
    "policy_identity",
    "set_identity",
    "is_policy_id",
    "is_set_id",
    "normalize_policy_id",
    "Policy",
    "PolicySet",
]

IDENTITY_HASH_LENGTH = 16
POLICY_PREFIX = "policy_"
SET_PREFIX = "policy_set_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_policy_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a policy id (``policy_`` prefix but not ``policy_set_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(POLICY_PREFIX) and not pid.startswith(SET_PREFIX)


def is_set_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a policy set id (``policy_set_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SET_PREFIX)


def normalize_policy_id(pid: str | None) -> str:
    """Normalize a policy id for identity derivation.

    Lowercase, strip, and collapse internal whitespace.
    """
    if not pid:
        return ""
    return " ".join(str(pid).lower().strip().split())


def canonical_policy_id(
    policy_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic canonical id for a policy."""
    normalized = normalize_policy_id(policy_id)
    if not normalized:
        raise ValueError("Policy id is required for canonical_id derivation.")
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{POLICY_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_set_id(
    set_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic canonical id for a policy set."""
    normalized = normalize_policy_id(set_id)
    if not normalized:
        raise ValueError("Policy set id is required for canonical_id derivation.")
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{SET_PREFIX}{_truncate(_sha256_hex(payload))}"


def policy_identity(
    policy: Policy,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> tuple[str, str]:
    """Compute the deterministic identity bundle for a policy.

    Returns ``(policy_id, canonical_id)``.
    """
    cid = canonical_policy_id(policy.policy_id, schema_version=schema_version)
    return normalize_policy_id(policy.policy_id), cid


def set_identity(
    policy_set: PolicySet,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> tuple[str, str]:
    """Compute the deterministic identity bundle for a policy set.

    Returns ``(set_id, canonical_id)``.
    """
    cid = canonical_set_id(policy_set.set_id, schema_version=schema_version)
    return normalize_policy_id(policy_set.set_id), cid