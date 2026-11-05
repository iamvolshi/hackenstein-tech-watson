"""Deterministic execution identity.

ERIE-authoritative identity strategy — the execution_id is derived from the
plan id + schema version, not from execution state.

  execution_id = "execution_" + sha256(plan_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.execution.exceptions import ExecutionIdentityError
from erie.execution.models import ExecutionIdentity
from erie.planning.models import Plan
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "EXECUTION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_execution_id",
    "execution_identity",
    "is_execution_id",
    "normalize_plan_id",
    "ExecutionIdentity",
    "Plan",
]

IDENTITY_HASH_LENGTH = 16
EXECUTION_PREFIX = "execution_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_execution_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an execution id (``execution_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith(EXECUTION_PREFIX)


def normalize_plan_id(pid: str | None) -> str:
    """Normalize a plan id for identity derivation."""
    if not pid:
        return ""
    return str(pid).lower().strip()


def canonical_execution_id(
    plan_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic execution id from plan id + schema version."""
    normalized = normalize_plan_id(plan_id)
    if not normalized:
        raise ExecutionIdentityError(
            "Plan id is required for execution_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{EXECUTION_PREFIX}{_truncate(_sha256_hex(payload))}"


def execution_identity(
    plan: Plan,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> ExecutionIdentity:
    """Compute the deterministic identity bundle for an execution.

    Returns an :class:`ExecutionIdentity` bundling the ``execution_id``, the
    plan id, and the investigation ids carried by the plan.
    """
    normalized = normalize_plan_id(plan.plan_id)
    if not normalized:
        raise ExecutionIdentityError(
            "Plan id is required for execution identity."
        )
    return ExecutionIdentity(
        execution_id=canonical_execution_id(plan.plan_id, schema_version=schema_version),
        plan_id=plan.plan_id,
        investigation_id=plan.investigation_id,
        investigation_canonical_id=plan.investigation_canonical_id,
        schema_version=schema_version,
    )
