"""Deterministic entity identity.

ERIE-authoritative identity strategy — every id is a pure function of name and
type. No UUIDs, timestamps, runtime state, storage location, or Firestore ids
participate in any identity.

  normalize_name    = lowercase, strip, collapse whitespace
  normalize_alias   = lowercase, strip, collapse whitespace  (specialistIdentity.js normalizeSpecialistId pattern)
  entity_id         = "entity_"    + sha256(type + ":" + normalized_name)[:16]
  canonical_id      = "canonical_" + sha256(normalized_name + ":" + type)[:16]

References:
  - SHERLOCK normalizeSpecialistId (specialistIdentity.js:124-128): trim+lowercase.
  - SHERLOCK nodeId(prefix, id) (investigationGraph.js:48-52): namespaced identity.
  - claim_id (claimEngine.js:41-43): lowercase+strip SHA-256[:16].
  - canonical_id (evidence identity.py): content-hash derivation.
  - artifactInventoryModel.js:193-198: exactDuplicateOf / revisionGroupId merge semantics.
"""

from __future__ import annotations

from erie.entities.models import (
    EntityIdentity,
    EntityType,
    is_valid_entity_type,
    register_entity_type,
)
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

IDENTITY_HASH_LENGTH = 16

_SOURCE_SEPARATOR = ":"


def normalize_name(name: str | None) -> str:
    """Normalize an entity name for identity derivation.

    Lowercase, strip, and collapse internal whitespace to single spaces so
    cosmetic differences do not fork an identity.
    """
    if not name:
        return ""
    return " ".join(str(name).lower().strip().split())


def normalize_alias(alias: str | None) -> str:
    """Normalize an alias for comparison and deduplication.

    Mirrors SHERLOCK ``normalizeSpecialistId`` (specialistIdentity.js:124-128):
    trim + lowercase. Internal whitespace is also collapsed for robustness.
    """
    if not alias:
        return ""
    return " ".join(str(alias).lower().strip().split())


def is_name_stable(name: str | None) -> bool:
    """True if the name is deterministic (non-empty after trim)."""
    return bool(name and str(name).strip())


def entity_id(name: str | None, entity_type: str | EntityType) -> str:
    """Deterministic entity id from normalized name + type.

    Mirrors SHERLOCK ``nodeId(prefix, id)`` (investigationGraph.js:48-52) which
    creates namespaced ids ``"prefix:id"``; here the "id" is a content-derived
    digest so no runtime/storage id is embedded.

    ``entity_type`` may be a built-in :class:`EntityType` or a registered
    extension string (see :func:`register_entity_type`).
    """
    normalized = normalize_name(name)
    payload = f"{_format_type_value(entity_type)}{_SOURCE_SEPARATOR}{normalized}"
    return f"entity_{_truncate(_sha256_hex(payload))}"


def canonical_entity_id(name: str | None, entity_type: str | EntityType) -> str:
    """Deterministic canonical id from normalized name + type.

    Canonicalization dedups by identity: the same normalized name + type
    produces the same ``canonical_id`` regardless of source, preserving
    SHERLOCK's content-based identity (``computeContentChecksum`` in
    artifactIdentity.js:5-13) and the ``exactDuplicateOf`` /
    ``revisionGroupId`` merge semantics (artifactInventoryModel.js:193-198).

    ``entity_type`` may be a built-in :class:`EntityType` or a registered
    extension string (see :func:`register_entity_type`).
    """
    normalized = normalize_name(name)
    payload = f"{normalized}{_SOURCE_SEPARATOR}{_format_type_value(entity_type)}"
    return f"canonical_{_truncate(_sha256_hex(payload))}"


def entity_identity(
    name: str | None,
    entity_type: str | EntityType,
    alias_count: int = 0,
) -> EntityIdentity:
    """Compute the full deterministic identity bundle for an entity.

    Returns :class:`EntityIdentity` bundling ``entity_id``, ``canonical_id``,
    ``type``, ``normalized_name``, and ``alias_count`` so callers can carry a
    single immutable identity through resolution without recomputation.
    """
    normalized = normalize_name(name)
    return EntityIdentity(
        entity_id=entity_id(name, entity_type),
        canonical_id=canonical_entity_id(name, entity_type),
        type=str(entity_type),
        normalized_name=normalized,
        alias_count=alias_count,
    )


def _format_type_value(ent_type: str | EntityType) -> str:
    """Normalize an entity-type value for identity derivation."""
    return str(ent_type)


__all__ = [
    "IDENTITY_HASH_LENGTH",
    "canonical_entity_id",
    "entity_id",
    "entity_identity",
    "is_name_stable",
    "is_valid_entity_type",
    "normalize_alias",
    "normalize_name",
    "register_entity_type",
]
