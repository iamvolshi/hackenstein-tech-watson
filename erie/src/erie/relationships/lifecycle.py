"""Relationship lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no timestamps generated
by the engine (any caller-supplied timestamps on provenance data never
participate in identity derivation).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.relationships.exceptions import (
    CanonicalizationError,
    InvalidEndpointError,
    RelationshipIdentityError,
    RelationshipValidationError,
)
from erie.relationships.identity import (
    canonical_relationship_id,
    normalize_endpoint_id,
    relationship_id,
)
from erie.relationships.models import (
    CanonicalRelationship,
    EndpointRef,
    Relationship,
    RelationshipConfidence,
    RelationshipDirection,
    RelationshipEvidence,
    RelationshipProvenance,
    RelationshipStrength,
)
from erie.relationships.validation import (
    validate_canonical_relationship,
    validate_endpoint,
    validate_relationship,
    validate_relationship_provenance,
)

__all__ = [
    "attach_evidence",
    "attach_provenance",
    "canonicalize_relationship",
    "create_relationship",
    "create_relationship_identity",
    "reverse_relationship",
    "update_confidence",
]


def create_relationship_identity(
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str,
    direction: RelationshipDirection,
) -> str:
    """Compute the deterministic ``relationship_id`` for a relationship."""
    try:
        return relationship_id(source, target, rel_type, direction)
    except ValueError as exc:
        raise RelationshipIdentityError(str(exc)) from exc


def create_relationship(
    source: EndpointRef,
    target: EndpointRef,
    rel_type: str,
    *,
    direction: RelationshipDirection = RelationshipDirection.FORWARD,
    strength: RelationshipStrength = RelationshipStrength.ASSERTIVE,
    allow_self_loop: bool = False,
    evidence_ids: tuple[str, ...] = (),
    claim_ids: tuple[str, ...] = (),
    weight: float = 1.0,
    confidence: RelationshipConfidence | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: RelationshipProvenance | None = None,
) -> Relationship:
    """Create a deterministic :class:`Relationship` from endpoints + type + direction.

    ``relationship_id`` is derived from source + target + type + direction
    (never a UUID, timestamp, or storage id). Self-loops are rejected unless
    ``allow_self_loop`` is True.
    """
    source_result = validate_endpoint(source)
    if not source_result.valid:
        raise InvalidEndpointError(
            "; ".join(i.message for i in source_result.issues)
        )
    target_result = validate_endpoint(target)
    if not target_result.valid:
        raise InvalidEndpointError(
            "; ".join(i.message for i in target_result.issues)
        )

    is_self_loop = (
        source.object_type == target.object_type
        and normalize_endpoint_id(source.object_id) == normalize_endpoint_id(target.object_id)
    )
    if is_self_loop and not allow_self_loop:
        raise InvalidEndpointError(
            "Relationship source and target must differ (self-loop) unless "
            "allow_self_loop is True."
        )

    try:
        rid = relationship_id(source, target, rel_type, direction)
    except ValueError as exc:
        raise RelationshipValidationError(str(exc)) from exc

    evidence = RelationshipEvidence(
        evidence_ids=tuple(evidence_ids),
        claim_ids=tuple(claim_ids),
        weight=weight,
    )

    rel = Relationship(
        relationship_id=rid,
        source=source,
        target=target,
        type=rel_type,
        direction=direction,
        strength=strength,
        evidence=evidence,
        confidence=confidence,
        metadata=deepcopy(metadata or {}),
        provenance=provenance,
    )

    result = validate_relationship(rel, allow_self_loop=allow_self_loop)
    if not result.valid:
        raise RelationshipValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return rel


def reverse_relationship(rel: Relationship) -> Relationship:
    """Return a new :class:`Relationship` with source and target swapped (immutable).

    The relationship type and strength are preserved. Direction remains ``FORWARD``
    because the relationship is now expressed in the reverse endpoint order — the
    caller determines if the type is semantically valid in the reversed direction.
    For bidirectional relationships, swapping produces an equivalent relationship
    (same id after recomputation) because the identity payload sorts endpoints.
    """
    if rel is None:
        raise RelationshipValidationError("Cannot reverse a None relationship.")

    rid = relationship_id(rel.target, rel.source, rel.type, rel.direction)

    reversed_rel = Relationship(
        relationship_id=rid,
        source=rel.target,
        target=rel.source,
        type=rel.type,
        direction=rel.direction,
        strength=rel.strength,
        evidence=rel.evidence,
        confidence=rel.confidence,
        metadata=deepcopy(rel.metadata),
        provenance=rel.provenance,
    )

    result = validate_relationship(reversed_rel, allow_self_loop=True)
    if not result.valid:
        raise RelationshipValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return reversed_rel


def canonicalize_relationship(
    rel: Relationship,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: RelationshipProvenance | None = None,
) -> CanonicalRelationship:
    """Canonicalize a :class:`Relationship` into a :class:`CanonicalRelationship`.

    ``canonical_id`` is derived from the deterministic identity so that the
    same relationship canonicalizes to one id regardless of source.
    """
    if rel is None:
        raise CanonicalizationError("Cannot canonicalize a None relationship.")

    validation_result = validate_relationship(rel)
    if not validation_result.valid:
        raise CanonicalizationError(
            "Cannot canonicalize an invalid relationship: "
            + "; ".join(i.message for i in validation_result.issues)
        )

    canonical_id_value = canonical_relationship_id(
        rel.source, rel.target, rel.type, rel.direction
    )

    if is_duplicate_of == canonical_id_value:
        raise CanonicalizationError(
            "Canonical relationship must not be an exact duplicate of itself."
        )

    if is_duplicate_of is not None and not is_duplicate_of.startswith("canonical_rel_"):
        raise CanonicalizationError("is_duplicate_of must be a 'canonical_rel_' id.")

    merged_metadata = deepcopy(dict(metadata) if metadata is not None else dict(rel.metadata))

    canonical = CanonicalRelationship(
        canonical_id=canonical_id_value,
        relationship_id=rel.relationship_id,
        source=rel.source,
        target=rel.target,
        type=rel.type,
        direction=rel.direction,
        strength=rel.strength,
        evidence=rel.evidence,
        confidence=rel.confidence,
        exact_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=merged_metadata,
        provenance=provenance or rel.provenance,
    )

    result = validate_canonical_relationship(canonical)
    if not result.valid:
        raise CanonicalizationError("; ".join(i.message for i in result.issues))
    return canonical


def attach_provenance(
    rel: Relationship,
    provenance: RelationshipProvenance,
) -> Relationship:
    """Return a new :class:`Relationship` with provenance attached (immutable)."""
    result = validate_relationship_provenance(provenance)
    if not result.valid:
        raise RelationshipValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return Relationship(
        relationship_id=rel.relationship_id,
        source=rel.source,
        target=rel.target,
        type=rel.type,
        direction=rel.direction,
        strength=rel.strength,
        evidence=rel.evidence,
        confidence=rel.confidence,
        metadata=deepcopy(rel.metadata),
        provenance=provenance,
    )


def attach_evidence(
    rel: Relationship,
    evidence_ids: tuple[str, ...] = (),
    claim_ids: tuple[str, ...] = (),
    weight: float | None = None,
) -> Relationship:
    """Return a new :class:`Relationship` with evidence attached (immutable).

    If the relationship already has evidence, the new evidence IDs are merged
    (deduplicated). If ``weight`` is provided, it replaces the existing weight.
    """
    existing_evidence = rel.evidence
    existing_eids = existing_evidence.evidence_ids if existing_evidence else ()
    existing_cids = existing_evidence.claim_ids if existing_evidence else ()
    existing_weight = existing_evidence.weight if existing_evidence else 1.0

    merged_eids = tuple(dict.fromkeys((*existing_eids, *evidence_ids)))
    merged_cids = tuple(dict.fromkeys((*existing_cids, *claim_ids)))
    merged_weight = weight if weight is not None else existing_weight

    new_evidence = RelationshipEvidence(
        evidence_ids=merged_eids,
        claim_ids=merged_cids,
        weight=merged_weight,
    )

    new_rel = Relationship(
        relationship_id=rel.relationship_id,
        source=rel.source,
        target=rel.target,
        type=rel.type,
        direction=rel.direction,
        strength=rel.strength,
        evidence=new_evidence,
        confidence=rel.confidence,
        metadata=deepcopy(rel.metadata),
        provenance=rel.provenance,
    )

    result = validate_relationship(new_rel)
    if not result.valid:
        raise RelationshipValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return new_rel


def update_confidence(
    rel: Relationship,
    level: float,
    *,
    method: str = "explicit",
    evidence_ids: tuple[str, ...] | None = None,
    claim_ids: tuple[str, ...] | None = None,
    weight: float | None = None,
    sources: tuple[str, ...] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Relationship:
    """Return a new :class:`Relationship` with updated confidence (immutable).

    Replaces the relationship's ``confidence`` with a new
    :class:`RelationshipConfidence`. When ``evidence_ids``, ``claim_ids``,
    ``weight``, or ``sources`` are ``None``, they inherit from the existing
    confidence (or defaults). ``metadata`` replaces the existing metadata
    entirely when provided.
    """
    existing = rel.confidence
    base = existing if existing is not None else RelationshipConfidence()

    if level < 0.0 or level > 1.0:
        raise ValueError(
            f"Confidence level must be in [0, 1], got {level}."
        )

    new_confidence = RelationshipConfidence(
        level=level,
        method=method,
        evidence_ids=tuple(evidence_ids) if evidence_ids is not None else base.evidence_ids,
        claim_ids=tuple(claim_ids) if claim_ids is not None else base.claim_ids,
        weight=weight if weight is not None else base.weight,
        sources=tuple(sources) if sources is not None else base.sources,
        metadata=deepcopy(dict(metadata) if metadata is not None else dict(base.metadata)),
    )

    new_rel = Relationship(
        relationship_id=rel.relationship_id,
        source=rel.source,
        target=rel.target,
        type=rel.type,
        direction=rel.direction,
        strength=rel.strength,
        evidence=rel.evidence,
        confidence=new_confidence,
        metadata=deepcopy(rel.metadata),
        provenance=rel.provenance,
    )

    result = validate_relationship(new_rel)
    if not result.valid:
        raise RelationshipValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return new_rel
