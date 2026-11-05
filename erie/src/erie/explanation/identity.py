"""Deterministic explanation identity.

ERIE-authoritative identity strategy — the explanation_id is derived from the
root reference + schema version, not from execution state.

  explanation_id = "explanation_" + sha256(root_reference + "|" + schema_version)[:16]

No UUIDs, no execution timestamps, no runtime state, no storage ids
participate in identity. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.explanation.exceptions import ExplanationIdentityError
from erie.explanation.models import ExplanationIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "EXPLANATION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_explanation_id",
    "explanation_identity",
    "is_explanation_id",
    "normalize_reference",
    "ExplanationIdentity",
]

IDENTITY_HASH_LENGTH = 16
EXPLANATION_PREFIX = "explanation_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_explanation_id(eid: str | None) -> bool:
    """True if ``eid`` looks like an explanation id (``explanation_`` prefix)."""
    return bool(eid) and isinstance(eid, str) and eid.startswith(EXPLANATION_PREFIX)


def normalize_reference(reference: str | None) -> str:
    """Normalize a root reference for identity derivation."""
    if not reference:
        return ""
    return str(reference).lower().strip()


def canonical_explanation_id(
    root_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic explanation id from root reference + schema version."""
    normalized = normalize_reference(root_reference)
    if not normalized:
        raise ExplanationIdentityError(
            "Root reference is required for explanation_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{EXPLANATION_PREFIX}{_truncate(_sha256_hex(payload))}"


def explanation_identity(
    root_reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> ExplanationIdentity:
    """Compute the deterministic identity bundle for an explanation."""
    return ExplanationIdentity(
        explanation_id=canonical_explanation_id(
            root_reference, schema_version=schema_version
        ),
        root_reference=normalize_reference(root_reference),
        schema_version=schema_version,
    )
