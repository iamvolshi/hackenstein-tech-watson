"""Deterministic relationship identity.

ERIE-authoritative identity strategy — every id is a pure function of the
endpoints, type, and direction. No UUIDs, timestamps, runtime state, storage
location, or Firestore ids participate in any identity.

  normalize_endpoint_id = lowercase, strip, collapse whitespace
  relationship_id       = "rel_"          + sha256(src|tgt|type|dir)[:16]
  canonical_id          = "canonical_rel_" + sha256(src|tgt|type|dir)[:16]

References:
  - SHERLOCK nodeId(prefix, id) (investigationGraph.js:48-52): namespaced
    identity.
  - claimEngine.js:41-43: deterministic content-addressed ids (sha256[:16]).
  - artifactInventoryModel.js:193-198: exactDuplicateOf / revisionGroupId
    merge semantics.
  - evidence identity.py: canonical_id_from_hash pattern.
"""

from __future__ import annotations

from erie.relationships.models import (
    EndpointRef,
    RelationshipDirection,
    RelationshipIdentity,
    RelationshipType,
    is_valid_relationship_type,
    register_relationship_type,
)
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

IDENTITY_HASH_LENGTH = 16
CANONICAL_PREFIX = "canonical_rel_"
ENTITY_PREFIX = "rel_"
SEPARATOR = "|"


def normalize_endpoint_id(value: str | None) -> str:
    """Normalize an endpoint id for identity derivation.

    Lowercase, strip, collapse internal whitespace.
    """
    if not value:
        return ""
    return " ".join(str(value).lower().strip().split())


def is_endpoint_stable(ref: EndpointRef | None) -> bool:
    """True if an endpoint reference is valid (non-empty type + id)."""
    if ref is None:
        return False
    return bool(ref.object_type and str(ref.object_type).strip()) and bool(
        ref.object_id and str(ref.object_id).strip()
    )


def _endpoint_key(ref: EndpointRef) -> str:
    """Canonical string key for an endpoint in identity derivation."""
    return f"{ref.object_type.lower().strip()}{SEPARATOR}{normalize_endpoint_id(ref.object_id)}"


def _identity_payload(
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str | RelationshipType,
    direction: RelationshipDirection,
) -> str:
    """Build the deterministic identity payload.

    For ``BIDIRECTIONAL`` relationships, endpoints are sorted so that
    ``A→B`` and ``B→A`` produce the *same* identity (the relationship applies
    in both directions).
    """
    src_key = _endpoint_key(source)
    tgt_key = _endpoint_key(target)
    if direction == RelationshipDirection.BIDIRECTIONAL:
        src_key, tgt_key = sorted((src_key, tgt_key))
    return (
        f"{src_key}{SEPARATOR}"
        f"{tgt_key}{SEPARATOR}"
        f"{str(rel_type)}{SEPARATOR}"
        f"{direction.value}"
    )


def relationship_id(
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str | RelationshipType,
    direction: RelationshipDirection,
) -> str:
    """Deterministic relationship id from endpoints + type + direction.

    Mirrors SHERLOCK ``nodeId(prefix, id)`` (investigationGraph.js:48-52)
    but derives the id from content rather than embedding a runtime/storage id.

    ``rel_type`` may be a built-in :class:`RelationshipType` or a registered
    extension string (see :func:`register_relationship_type`).
    """
    if not is_endpoint_stable(source):
        raise ValueError("Relationship source endpoint must be valid.")
    if not is_endpoint_stable(target):
        raise ValueError("Relationship target endpoint must be valid.")
    if not is_valid_relationship_type(rel_type):
        raise ValueError(
            f"Unknown relationship type {rel_type!r}. "
            "Register it with register_relationship_type first."
        )
    payload = _identity_payload(source, target, rel_type, direction)
    return f"{ENTITY_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_relationship_id(
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str | RelationshipType,
    direction: RelationshipDirection,
) -> str:
    """Deterministic canonical id from endpoints + type + direction.

    Canonicalization dedups by identity: identical relationships canonicalize
    to one id regardless of source, preserving SHERLOCK's content-based
    identity and the ``exactDuplicateOf`` / ``revisionGroupId`` merge semantics.
    """
    if not is_endpoint_stable(source):
        raise ValueError("Canonical relationship source endpoint must be valid.")
    if not is_endpoint_stable(target):
        raise ValueError("Canonical relationship target endpoint must be valid.")
    if not is_valid_relationship_type(rel_type):
        raise ValueError(
            f"Unknown relationship type {rel_type!r}. "
            "Register it with register_relationship_type first."
        )
    payload = _identity_payload(source, target, rel_type, direction)
    return f"{CANONICAL_PREFIX}{_truncate(_sha256_hex(payload))}"


def relationship_identity(
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str | RelationshipType,
    direction: RelationshipDirection,
    evidence_count: int = 0,
) -> RelationshipIdentity:
    """Compute the full deterministic identity bundle for a relationship.

    Returns :class:`RelationshipIdentity` bundling ``relationship_id``,
    ``canonical_id``, ``type``, ``direction``, ``source_ref``, ``target_ref``,
    and ``evidence_count``.
    """
    rid = relationship_id(source, target, rel_type, direction)
    canonical_id = canonical_relationship_id(source, target, rel_type, direction)
    return RelationshipIdentity(
        relationship_id=rid,
        canonical_id=canonical_id,
        type=str(rel_type),
        direction=direction,
        source_ref=source,
        target_ref=target,
        evidence_count=evidence_count,
    )


__all__ = [
    "IDENTITY_HASH_LENGTH",
    "canonical_relationship_id",
    "is_endpoint_stable",
    "is_valid_relationship_type",
    "normalize_endpoint_id",
    "relationship_id",
    "relationship_identity",
    "register_relationship_type",
]
