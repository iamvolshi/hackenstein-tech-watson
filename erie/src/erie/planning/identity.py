"""Deterministic planning identity.

ERIE-authoritative identity strategy — the plan_id is derived from the
investigation's canonical id + schema version, not from execution state.

  plan_id = "plan_" + sha256(investigation_canonical_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.planning.exceptions import PlanningIdentityError
from erie.planning.models import PlanIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "PLAN_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_plan_id",
    "plan_identity",
    "is_plan_id",
    "normalize_investigation_canonical_id",
    "PlanIdentity",
    "Investigation",
    "CanonicalInvestigation",
]

IDENTITY_HASH_LENGTH = 16
PLAN_PREFIX = "plan_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_plan_id(pid: str | None) -> bool:
    """True if ``pid`` looks like a plan id (``plan_`` prefix)."""
    return bool(pid) and isinstance(pid, str) and pid.startswith(PLAN_PREFIX)


def normalize_investigation_canonical_id(cid: str | None) -> str:
    """Normalize an investigation canonical id for identity derivation."""
    if not cid:
        return ""
    return str(cid).lower().strip()


def canonical_plan_id(
    investigation_canonical_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic plan id from investigation canonical id + schema version."""
    normalized = normalize_investigation_canonical_id(investigation_canonical_id)
    if not normalized:
        raise PlanningIdentityError(
            "Investigation canonical id is required for plan_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{PLAN_PREFIX}{_truncate(_sha256_hex(payload))}"


def plan_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> PlanIdentity:
    """Compute the deterministic identity bundle for a plan.

    Returns a :class:`PlanIdentity` bundling the ``plan_id``, the investigation
    id, and the investigation canonical id.
    """
    canonical_id = normalize_investigation_canonical_id(investigation.canonical_id)
    if not canonical_id:
        raise PlanningIdentityError(
            "Investigation canonical id is required for plan identity."
        )
    return PlanIdentity(
        plan_id=canonical_plan_id(
            investigation.canonical_id, schema_version=schema_version
        ),
        investigation_id=investigation.investigation_id,
        investigation_canonical_id=canonical_id,
        schema_version=schema_version,
    )
