"""Deterministic workflow identity.

ERIE-authoritative identity strategy — the workflow_id is derived from the
plan id + schema version, not from execution state.

  workflow_id = "workflow_" + sha256(plan_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.planning.models import Plan
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)
from erie.workflow.exceptions import WorkflowIdentityError
from erie.workflow.models import WorkflowIdentity

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "WORKFLOW_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_workflow_id",
    "workflow_identity",
    "is_workflow_id",
    "normalize_plan_id",
    "WorkflowIdentity",
    "Plan",
]

IDENTITY_HASH_LENGTH = 16
WORKFLOW_PREFIX = "workflow_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_workflow_id(wid: str | None) -> bool:
    """True if ``wid`` looks like a workflow id (``workflow_`` prefix)."""
    return bool(wid) and isinstance(wid, str) and wid.startswith(WORKFLOW_PREFIX)


def normalize_plan_id(pid: str | None) -> str:
    """Normalize a plan id for identity derivation."""
    if not pid:
        return ""
    return str(pid).lower().strip()


def canonical_workflow_id(
    plan_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic workflow id from plan id + schema version."""
    normalized = normalize_plan_id(plan_id)
    if not normalized:
        raise WorkflowIdentityError(
            "Plan id is required for workflow_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{WORKFLOW_PREFIX}{_truncate(_sha256_hex(payload))}"


def workflow_identity(
    plan: Plan,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> WorkflowIdentity:
    """Compute the deterministic identity bundle for a workflow.

    Returns a :class:`WorkflowIdentity` bundling the ``workflow_id``, the plan
    id, and the investigation ids carried by the plan.
    """
    normalized = normalize_plan_id(plan.plan_id)
    if not normalized:
        raise WorkflowIdentityError(
            "Plan id is required for workflow identity."
        )
    return WorkflowIdentity(
        workflow_id=canonical_workflow_id(plan.plan_id, schema_version=schema_version),
        plan_id=plan.plan_id,
        investigation_id=plan.investigation_id,
        investigation_canonical_id=plan.investigation_canonical_id,
    )
