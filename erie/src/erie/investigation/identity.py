"""Deterministic investigation identity.

ERIE-authoritative identity strategy — the investigation_id is a
content-derived or human-assigned canonical identifier. The canonical_id is
derived from investigation_id + schema version via sha256, enabling
reproducible identity across re-processing.

  canonical_id = "investigation_" + sha256(investigation_id + "|" + schema_version)[:16]

No UUIDs, no timestamps of creation, no runtime state, no Firestore ids
participate in identity.

The ``investigation_id`` itself is a deterministic input (content-derived
or canonical identifier) provided by the caller. It is never a storage id
or insertion-order value.
"""

from __future__ import annotations

from erie.investigation.models import (
    InvestigationIdentity,
)
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "CANONICAL_INVESTIGATION_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_investigation_id",
    "investigation_identity",
    "is_investigation_id",
    "is_canonical_investigation_id",
    "normalize_investigation_id",
    "InvestigationIdentity",
]

IDENTITY_HASH_LENGTH = 16
CANONICAL_INVESTIGATION_PREFIX = "investigation_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_investigation_id(iid: str | None) -> bool:
    """True if ``iid`` is a non-empty investigation identifier string."""
    return bool(iid) and isinstance(iid, str) and bool(str(iid).strip())


def is_canonical_investigation_id(cid: str | None) -> bool:
    """True if ``cid`` looks like a canonical investigation id (``investigation_`` prefix)."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(CANONICAL_INVESTIGATION_PREFIX)


def normalize_investigation_id(iid: str | None) -> str:
    """Normalize an investigation id for identity derivation.

    Lowercase, strip, and collapse internal whitespace, mirroring SHERLOCK's
    ``normalizeSpecialistId`` (specialistIdentity.js:124-128) and the deterministic
    identity pattern of ``claim_id`` (claimEngine.js:41-43).
    """
    if not iid:
        return ""
    return " ".join(str(iid).lower().strip().split())


def canonical_investigation_id(
    investigation_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic canonical id for an investigation.

    The canonical_id is derived from the normalized investigation_id + schema
    version, ensuring reproducible identity across re-processing.
    """
    normalized = normalize_investigation_id(investigation_id)
    if not normalized:
        raise ValueError("Investigation id must be non-empty for canonical_id derivation.")
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{CANONICAL_INVESTIGATION_PREFIX}{_truncate(_sha256_hex(payload))}"


def investigation_identity(
    investigation_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> InvestigationIdentity:
    """Compute the full deterministic identity bundle for an investigation.

    Returns an :class:`InvestigationIdentity` bundling ``investigation_id``
    and ``canonical_id``.
    """
    cid = canonical_investigation_id(investigation_id, schema_version=schema_version)
    return InvestigationIdentity(
        investigation_id=normalize_investigation_id(investigation_id),
        canonical_id=cid,
        schema_version=schema_version,
    )
