"""Deterministic platform identity.

ERIE-authoritative identity strategy — the platform_id is derived from the
platform name + schema version, not from execution state:

  platform_id = "platform_" + sha256(platform_name + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness participate
in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.platform.exceptions import PlatformIdentityError
from erie.platform.models import PlatformIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "PLATFORM_PREFIX",
    "ENGINE_PREFIX",
    "RUNTIME_PREFIX",
    "MESSAGING_PREFIX",
    "DELEGATION_PREFIX",
    "ORCHESTRATION_PREFIX",
    "PERSISTENCE_PREFIX",
    "APPLICATION_PREFIX",
    "ADAPTER_PREFIX",
    "PROVIDER_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_platform_id",
    "platform_identity",
    "is_platform_id",
    "is_engine_id",
    "is_runtime_id",
    "is_messaging_id",
    "is_delegation_id",
    "is_orchestration_id",
    "is_persistence_id",
    "is_application_id",
    "is_adapter_id",
    "is_provider_id",
    "normalize_platform_name",
    "PlatformIdentity",
]

IDENTITY_HASH_LENGTH = 16
PLATFORM_PREFIX = "platform_"
ENGINE_PREFIX = "engine_"
RUNTIME_PREFIX = "runtime_"
MESSAGING_PREFIX = "message_"
DELEGATION_PREFIX = "delegation_"
ORCHESTRATION_PREFIX = "orchestration_"
PERSISTENCE_PREFIX = "persistence_"
APPLICATION_PREFIX = "application_"
ADAPTER_PREFIX = "adapter_"
PROVIDER_PREFIX = "provider_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_platform_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a platform id (``platform_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(PLATFORM_PREFIX)


def is_engine_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an engine id (``engine_``)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith(ENGINE_PREFIX)


def is_runtime_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a runtime id (``runtime_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RUNTIME_PREFIX)


def is_messaging_id(mid: str | None) -> bool:
    """True if ``mid`` looks like a messaging id (``message_`` prefix)."""
    return bool(mid) and isinstance(mid, str) and mid.startswith(MESSAGING_PREFIX)


def is_delegation_id(did: str | None) -> bool:
    """True if ``did`` looks like a delegation id (``delegation_`` prefix)."""
    return bool(did) and isinstance(did, str) and did.startswith(DELEGATION_PREFIX)


def is_orchestration_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an orchestration id (``orchestration_``)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith(ORCHESTRATION_PREFIX)


def is_persistence_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a persistence id (``persistence_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(PERSISTENCE_PREFIX)


def is_application_id(aid: str | None) -> bool:
    """True if ``aid`` looks like an application id (``application_``)."""
    return bool(aid) and isinstance(aid, str) and aid.startswith(APPLICATION_PREFIX)


def is_adapter_id(aid: str | None) -> bool:
    """True if ``aid`` looks like an adapter id (``adapter_``)."""
    return bool(aid) and isinstance(aid, str) and aid.startswith(ADAPTER_PREFIX)


def is_provider_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a provider id (``provider_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(PROVIDER_PREFIX)


def normalize_platform_name(platform_name: str | None) -> str:
    """Normalize a platform name for identity derivation."""
    if not platform_name:
        return ""
    return str(platform_name).strip()


def canonical_platform_id(
    platform_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic platform id from platform name + schema version."""
    normalized_name = normalize_platform_name(platform_name)

    if not normalized_name:
        raise PlatformIdentityError(
            "Platform name is required for platform_id derivation."
        )

    payload = f"{normalized_name}{SEPARATOR}{schema_version}"
    return f"{PLATFORM_PREFIX}{_truncate(_sha256_hex(payload))}"


def platform_identity(
    platform_name: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> PlatformIdentity:
    """Compute the deterministic identity bundle for a platform."""
    return PlatformIdentity(
        platform_id=canonical_platform_id(
            platform_name,
            schema_version=schema_version,
        ),
        platform_name=normalize_platform_name(platform_name),
    )
