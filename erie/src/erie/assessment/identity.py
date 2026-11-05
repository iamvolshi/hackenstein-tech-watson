"""Deterministic assessment identity.

ERIE-authoritative identity strategy — the assessment_id is derived from the
investigation's canonical id + schema version, not from execution state.

  assessment_id = "assessment_" + sha256(investigation_canonical_id + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.assessment.exceptions import AssessmentIdentityError
from erie.assessment.models import AssessmentIdentity
from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "ASSESSMENT_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_assessment_id",
    "assessment_identity",
    "is_assessment_id",
    "normalize_investigation_canonical_id",
    "AssessmentIdentity",
    "Investigation",
    "CanonicalInvestigation",
]

IDENTITY_HASH_LENGTH = 16
ASSESSMENT_PREFIX = "assessment_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_assessment_id(aid: str | None) -> bool:
    """True if ``aid`` looks like an assessment id (``assessment_`` prefix)."""
    return bool(aid) and isinstance(aid, str) and aid.startswith(ASSESSMENT_PREFIX)


def normalize_investigation_canonical_id(cid: str | None) -> str:
    """Normalize an investigation canonical id for identity derivation."""
    if not cid:
        return ""
    return str(cid).lower().strip()


def canonical_assessment_id(
    investigation_canonical_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic assessment id from investigation canonical id + schema version."""
    normalized = normalize_investigation_canonical_id(investigation_canonical_id)
    if not normalized:
        raise AssessmentIdentityError(
            "Investigation canonical id is required for assessment_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{ASSESSMENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def assessment_identity(
    investigation: Investigation | CanonicalInvestigation,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> AssessmentIdentity:
    """Compute the deterministic identity bundle for an assessment.

    Returns an :class:`AssessmentIdentity` bundling the ``assessment_id``, the
    investigation id, and the investigation canonical id.
    """
    canonical_id = normalize_investigation_canonical_id(investigation.canonical_id)
    if not canonical_id:
        raise AssessmentIdentityError(
            "Investigation canonical id is required for assessment identity."
        )
    return AssessmentIdentity(
        assessment_id=canonical_assessment_id(
            investigation.canonical_id, schema_version=schema_version
        ),
        investigation_id=investigation.investigation_id,
        investigation_canonical_id=canonical_id,
        schema_version=schema_version,
    )
