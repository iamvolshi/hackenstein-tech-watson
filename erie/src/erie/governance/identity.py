"""Deterministic governance identity.

ERIE-authoritative identity strategy — the governance_id is derived from
the runtime id + policy name + schema version, not from execution state:

  governance_id = "governance_" + sha256(runtime_id + "|" + policy_name + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness participate
in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.governance.exceptions import GovernanceIdentityError
from erie.governance.models import GovernanceIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "GOVERNANCE_PREFIX",
    "RUNTIME_PREFIX",
    "SESSION_PREFIX",
    "CAPABILITY_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_governance_id",
    "governance_identity",
    "is_governance_id",
    "is_runtime_id",
    "is_session_id",
    "is_capability_id",
    "normalize_runtime_id",
    "normalize_policy_name",
    "GovernanceIdentity",
]

IDENTITY_HASH_LENGTH = 16
GOVERNANCE_PREFIX = "governance_"
RUNTIME_PREFIX = "runtime_"
SESSION_PREFIX = "session_"
CAPABILITY_PREFIX = "capability_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_governance_id(gid: str | None) -> bool:
    """True if ``gid`` looks like a governance id (``governance_``)."""
    return bool(gid) and isinstance(gid, str) and gid.startswith(GOVERNANCE_PREFIX)


def is_runtime_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a runtime id (``runtime_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RUNTIME_PREFIX)


def is_session_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a session id (``session_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SESSION_PREFIX)


def is_capability_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a capability id (``capability_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CAPABILITY_PREFIX)


def normalize_runtime_id(rid: str | None) -> str:
    """Normalize a runtime id for identity derivation."""
    if not rid:
        return ""
    return str(rid).lower().strip()


def normalize_policy_name(policy_name: str | None) -> str:
    """Normalize a policy name for identity derivation."""
    if not policy_name:
        return ""
    return str(policy_name).strip()


def canonical_governance_id(
    runtime_id: str,
    policy_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic governance id from runtime + policy name + version."""
    normalized_runtime = normalize_runtime_id(runtime_id)
    normalized_policy = normalize_policy_name(policy_name)

    if not normalized_runtime:
        raise GovernanceIdentityError(
            "Runtime id is required for governance_id derivation."
        )
    if not normalized_policy:
        raise GovernanceIdentityError(
            "Policy name is required for governance_id derivation."
        )

    payload = (
        f"{normalized_runtime}{SEPARATOR}{normalized_policy}{SEPARATOR}"
        f"{schema_version}"
    )
    return f"{GOVERNANCE_PREFIX}{_truncate(_sha256_hex(payload))}"


def governance_identity(
    runtime_id: str,
    policy_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> GovernanceIdentity:
    """Compute the deterministic identity bundle for a governance model."""
    return GovernanceIdentity(
        governance_id=canonical_governance_id(
            runtime_id,
            policy_name,
            schema_version=schema_version,
        ),
        runtime_id=normalize_runtime_id(runtime_id),
        policy_name=normalize_policy_name(policy_name),
    )
