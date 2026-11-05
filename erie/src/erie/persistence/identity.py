"""Deterministic persistence identity.

ERIE-authoritative identity strategy — ids are derived from references and
schema version, not from execution state:

  persistence_id = "persistence_" + sha256(runtime_id + "|" + schema_version)[:16]
  snapshot_id    = "snapshot_" + sha256(runtime_snapshot_id + "|" + schema_version)[:16]
  checkpoint_id  = "checkpoint_" + sha256(snapshot_id + "|" + schema_version)[:16]
  recovery_id    = "recovery_" + sha256(kind + "|" + target + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness participate
in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.persistence.exceptions import PersistenceIdentityError
from erie.persistence.models import PersistenceIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "PERSISTENCE_PREFIX",
    "SNAPSHOT_PREFIX",
    "CHECKPOINT_PREFIX",
    "RECOVERY_PREFIX",
    "RUNTIME_PREFIX",
    "SESSION_PREFIX",
    "CONTEXT_PREFIX",
    "ORCHESTRATION_PREFIX",
    "WORKFLOW_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_persistence_id",
    "canonical_snapshot_id",
    "canonical_checkpoint_id",
    "canonical_recovery_id",
    "persistence_identity",
    "is_persistence_id",
    "is_snapshot_id",
    "is_checkpoint_id",
    "is_recovery_id",
    "is_runtime_id",
    "is_session_id",
    "is_context_id",
    "is_orchestration_id",
    "is_workflow_id",
    "normalize_runtime_id",
    "PersistenceIdentity",
]

IDENTITY_HASH_LENGTH = 16
PERSISTENCE_PREFIX = "persistence_"
SNAPSHOT_PREFIX = "snapshot_"
CHECKPOINT_PREFIX = "checkpoint_"
RECOVERY_PREFIX = "recovery_"
RUNTIME_PREFIX = "runtime_"
SESSION_PREFIX = "session_"
CONTEXT_PREFIX = "context_"
ORCHESTRATION_PREFIX = "orchestration_"
WORKFLOW_PREFIX = "workflow_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_persistence_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a persistence id (``persistence_``)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(PERSISTENCE_PREFIX)


def is_snapshot_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a snapshot id (``snapshot_``)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SNAPSHOT_PREFIX)


def is_checkpoint_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a checkpoint id (``checkpoint_``)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CHECKPOINT_PREFIX)


def is_recovery_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a recovery id (``recovery_``)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RECOVERY_PREFIX)


def is_runtime_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a runtime id (``runtime_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RUNTIME_PREFIX)


def is_session_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a session id (``session_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SESSION_PREFIX)


def is_context_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a context id (``context_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CONTEXT_PREFIX)


def is_orchestration_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an orchestration id (``orchestration_``)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith(ORCHESTRATION_PREFIX)


def is_workflow_id(wid: str | None) -> bool:
    """True if ``wid`` looks like a workflow id (``workflow_`` prefix)."""
    return bool(wid) and isinstance(wid, str) and wid.startswith(WORKFLOW_PREFIX)


def normalize_runtime_id(rid: str | None) -> str:
    """Normalize a runtime id for identity derivation."""
    if not rid:
        return ""
    return str(rid).lower().strip()


def canonical_persistence_id(
    runtime_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic persistence id from runtime + schema version."""
    normalized_runtime = normalize_runtime_id(runtime_id)

    if not normalized_runtime:
        raise PersistenceIdentityError(
            "Runtime id is required for persistence_id derivation."
        )

    payload = f"{normalized_runtime}{SEPARATOR}{schema_version}"
    return f"{PERSISTENCE_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_snapshot_id(
    runtime_snapshot_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic persistence snapshot id from a runtime snapshot id."""
    if not runtime_snapshot_id or not str(runtime_snapshot_id).strip():
        raise PersistenceIdentityError(
            "Runtime snapshot id is required for snapshot_id derivation."
        )
    normalized = str(runtime_snapshot_id).strip()
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{SNAPSHOT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_checkpoint_id(
    snapshot_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic checkpoint id from a persistence snapshot id."""
    if not snapshot_id or not str(snapshot_id).strip():
        raise PersistenceIdentityError(
            "Snapshot id is required for checkpoint_id derivation."
        )
    normalized = str(snapshot_id).strip()
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{CHECKPOINT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_recovery_id(
    kind: str,
    target: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic recovery id from kind + target + schema version."""
    normalized_kind = str(kind).strip().lower()
    normalized_target = str(target).strip()

    if not normalized_kind:
        raise PersistenceIdentityError(
            "Recovery kind is required for recovery_id derivation."
        )
    if not normalized_target:
        raise PersistenceIdentityError(
            "Recovery target is required for recovery_id derivation."
        )

    payload = (
        f"{normalized_kind}{SEPARATOR}{normalized_target}{SEPARATOR}"
        f"{schema_version}"
    )
    return f"{RECOVERY_PREFIX}{_truncate(_sha256_hex(payload))}"


def persistence_identity(
    runtime_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> PersistenceIdentity:
    """Compute the deterministic identity bundle for a persistence model."""
    return PersistenceIdentity(
        persistence_id=canonical_persistence_id(
            runtime_id,
            schema_version=schema_version,
        ),
        runtime_id=normalize_runtime_id(runtime_id),
        schema_version=schema_version,
    )
