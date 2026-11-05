"""Deterministic orchestration identity.

ERIE-authoritative identity strategy — the orchestration_id is derived from
the runtime id + workflow id + schema version, not from execution state:

  orchestration_id = "orchestration_" + sha256(runtime_id + "|" + workflow_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no randomness participate
in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.orchestration.exceptions import OrchestrationIdentityError
from erie.orchestration.models import OrchestrationIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "ORCHESTRATION_PREFIX",
    "RUNTIME_PREFIX",
    "WORKFLOW_PREFIX",
    "SESSION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_orchestration_id",
    "orchestration_identity",
    "is_orchestration_id",
    "is_runtime_id",
    "is_workflow_id",
    "is_session_id",
    "normalize_runtime_id",
    "OrchestrationIdentity",
]

IDENTITY_HASH_LENGTH = 16
ORCHESTRATION_PREFIX = "orchestration_"
RUNTIME_PREFIX = "runtime_"
WORKFLOW_PREFIX = "workflow_"
SESSION_PREFIX = "session_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_orchestration_id(oid: str | None) -> bool:
    """True if ``oid`` looks like an orchestration id (``orchestration_``)."""
    return bool(oid) and isinstance(oid, str) and oid.startswith(ORCHESTRATION_PREFIX)


def is_runtime_id(rid: str | None) -> bool:
    """True if ``rid`` looks like a runtime id (``runtime_`` prefix)."""
    return bool(rid) and isinstance(rid, str) and rid.startswith(RUNTIME_PREFIX)


def is_workflow_id(wid: str | None) -> bool:
    """True if ``wid`` looks like a workflow id (``workflow_`` prefix)."""
    return bool(wid) and isinstance(wid, str) and wid.startswith(WORKFLOW_PREFIX)


def is_session_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a session id (``session_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith(SESSION_PREFIX)


def normalize_runtime_id(rid: str | None) -> str:
    """Normalize a runtime id for identity derivation."""
    if not rid:
        return ""
    return str(rid).lower().strip()


def canonical_orchestration_id(
    runtime_id: str,
    workflow_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic orchestration id from runtime + workflow + version."""
    normalized_runtime = normalize_runtime_id(runtime_id)
    normalized_workflow = str(workflow_id).strip()

    if not normalized_runtime:
        raise OrchestrationIdentityError(
            "Runtime id is required for orchestration_id derivation."
        )
    if not normalized_workflow:
        raise OrchestrationIdentityError(
            "Workflow id is required for orchestration_id derivation."
        )

    payload = (
        f"{normalized_runtime}{SEPARATOR}{normalized_workflow}{SEPARATOR}"
        f"{schema_version}"
    )
    return f"{ORCHESTRATION_PREFIX}{_truncate(_sha256_hex(payload))}"


def orchestration_identity(
    runtime_id: str,
    workflow_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> OrchestrationIdentity:
    """Compute the deterministic identity bundle for an orchestration."""
    return OrchestrationIdentity(
        orchestration_id=canonical_orchestration_id(
            runtime_id,
            workflow_id,
            schema_version=schema_version,
        ),
        runtime_id=normalize_runtime_id(runtime_id),
        workflow_id=str(workflow_id).strip(),
    )
