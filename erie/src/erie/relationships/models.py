"""Relationship domain models.

Frozen, immutable dataclasses for the canonical relationship domain. These are
the shapes the relationship engine moves; they carry no vendor types and no
persistence concerns.

Identity strategy (deterministic, ERIE-authoritative; no UUIDs, no timestamps,
no storage ids):
  - relationship_id    = "rel_"              + sha256(src | tgt | type | direction)[:16]
  - canonical_id       = "canonical_rel_"    + sha256(src | tgt | type | direction)[:16]

Direction is explicit: A -> B (forward) is not identical to B -> A. The
``reverse_relationship`` lifecycle operation swaps endpoints intentionally.

Relationship vocabulary is drawn from:
  - SHERLOCK claimModel.js:9-12 (claim relationships)
  - SHERLOCK investigationGraph.js:12-20 (graph edges)
  - OCME-011 specification (additional entity/artifact relationships)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class RelationshipType(StrEnum):
    """Relationship vocabulary — extensible without modifying engine internals.

    Built-in types are preserved from SHERLOCK:
    - claim relationships (claimModel.js:9-12; claimEngine.js:10-13):
      ``supports, contradicts, depends_on, derived_from, duplicates,
      refines, supersedes``
    - graph edges (investigationGraph.js:12-20):
      ``supports, conflicts, generated, derived_from, answered_by,
      produced_by, references``

    Additional types can be registered at runtime via
    :func:`register_relationship_type` (OCME-010 §extensibility) so that
    engine internals never need to change to introduce new vocabulary.

    The registry lives in :data:`_EXTENSION_REGISTRY`; membership is checked by
    :func:`is_valid_relationship_type`.
    """

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    CONFLICTS = "conflicts"
    REFERENCES = "references"
    DESCRIBES = "describes"
    AUTHORED_BY = "authored_by"
    MENTIONS = "mentions"
    BELONGS_TO = "belongs_to"
    LOCATED_AT = "located_at"
    CAUSED_BY = "caused_by"
    DERIVED_FROM = "derived_from"
    DEPENDS_ON = "depends_on"
    DUPLICATES = "duplicates"
    REFINES = "refines"
    SUPERSEDES = "supersedes"
    GENERATED = "generated"
    ANSWERED_BY = "answered_by"
    PRODUCED_BY = "produced_by"

    @property
    def is_builtin(self) -> bool:
        """True if this type is a built-in (engine-authored) relationship type."""
        return True


#: Registry of additional relationship types registered at runtime
#: without modifying engine internals (OCME-010 §extensibility).
_EXTENSION_REGISTRY: set[str] = set()


def register_relationship_type(name: str) -> str:
    """Register a new relationship type without modifying engine internals.

    Returns the normalized (lowercase, stripped) relationship-type string
    so callers can use it directly as a ``RelationshipType``-compatible value.

    Example::

        ext_type = register_relationship_type("partially_supports")
        rel = create_relationship(src, tgt, ext_type, ...)
    """
    normalized = " ".join(str(name).lower().strip().split())
    if not normalized:
        raise ValueError("Relationship type name must be non-empty.")
    _EXTENSION_REGISTRY.add(normalized)
    return normalized


def is_valid_relationship_type(value: str | RelationshipType) -> bool:
    """True if ``value`` is a known built-in or registered relationship type."""
    s = str(value)
    try:
        RelationshipType(s)
        return True
    except ValueError:
        pass
    return s in _EXTENSION_REGISTRY


def _format_type_value(rel_type: str | RelationshipType) -> str:
    """Normalize a relationship-type value for identity derivation."""
    return str(rel_type)


class RelationshipDirection(StrEnum):
    """How a relationship's direction is interpreted.

    ``FORWARD`` — the relationship is directional (source -> target only).
    ``BIDIRECTIONAL`` — the relationship applies in both directions
    (e.g., "co-occurs with", "duplicates").
    """

    FORWARD = "forward"
    BIDIRECTIONAL = "bidirectional"


class RelationshipStrength(StrEnum):
    """The strength or category of a relationship.

    Mirrors the evidence-weighting categories in SHERLOCK's evidence
    vocabulary: assertive (declared fact), supportive (adds evidence),
    contradictory (opposes/conflicts), derived (inferred from other
    relationships).
    """

    ASSERTIVE = "assertive"
    SUPPORTIVE = "supportive"
    CONTRADICTORY = "contradictory"
    DERIVED = "derived"


@dataclass(frozen=True)
class EndpointRef:
    """A reference to an object that can be a relationship endpoint.

    ``object_type`` discriminates between entity, claim, evidence, and other
    semantic objects. ``object_id`` is the deterministic id of the target
    object (e.g., ``entity_...``, ``claim_...``, ``artifact_...``).

    The string form ``"object_type:object_id"`` mirrors SHERLOCK's
    ``nodeId(prefix, id)`` convention (investigationGraph.js:48-52) but uses
    object-type as the prefix and stores only the deterministic id.
    """

    object_type: str
    object_id: str

    def __str__(self) -> str:
        return f"{self.object_type}:{self.object_id}"


@dataclass(frozen=True)
class RelationshipIdentity:
    """The deterministic identity bundle for a relationship.

    Bundles ``relationship_id`` and ``canonical_id`` so they can be compared,
    validated, and carried through resolution without recomputation.
    """

    relationship_id: str
    canonical_id: str
    type: str
    direction: RelationshipDirection
    source_ref: EndpointRef
    target_ref: EndpointRef
    evidence_count: int = 0


@dataclass(frozen=True)
class RelationshipEvidence:
    """Evidence backing a relationship.

    ``evidence_ids`` references evidence records that support the relationship.
    ``claim_ids`` references claims that support it. ``weight`` is an optional
    confidence weight in [0, 1] (reused by the claims confidence formula,
    claimEngine.js:264-312).
    """

    evidence_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    weight: float = 1.0


@dataclass(frozen=True)
class RelationshipConfidence:
    """Immutable, explainable confidence for a relationship.

    ``level`` is in [0, 1]. ``method`` records how confidence was derived
    (e.g., ``"explicit"``, ``"evidence_weighted"``, ``"formula"``,
    ``"inherited"``). The remaining fields record the confidence inputs so
    every relationship remains explainable (OCME-010 §Provenance).

    This mirrors the structured explainability of SHERLOCK's claim confidence
    factors (claimEngine.js:305-310 ``factors``) but scoped to relationships.
    """

    level: float = 1.0
    method: str = "explicit"
    evidence_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    weight: float = 1.0
    sources: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.level < 0.0 or self.level > 1.0:
            raise ValueError("RelationshipConfidence.level must be in [0, 1].")
        if self.weight < 0.0 or self.weight > 1.0:
            raise ValueError("RelationshipConfidence.weight must be in [0, 1].")


@dataclass(frozen=True)
class RelationshipProvenance:
    """Provenance bound to a relationship record.

    The engine never generates timestamps; any ``occurred_at``-like data is
    caller-supplied provenance *data* only.

    Fields:
      - origin: where the relationship was identified (source descriptor).
      - creator: the agent/specialist who created or asserted it.
      - derivation_chain: ordered relationship_ids from which this one was
        derived (SHERLOCK's transformation_lineage pattern).
      - supporting_references: additional supporting references (URIs, ids,
        or descriptors) that back the relationship.
      - confidence: [0, 1] confidence in the relationship (recomputed by the
        claims engine formula; never stored as identity).
      - confidence_method: how confidence was derived (e.g., "explicit",
        "evidence_weighted", "formula").
    """

    origin: str
    creator: str
    derivation_chain: tuple[str, ...] = ()
    supporting_references: tuple[str, ...] = ()
    confidence: float = 1.0
    confidence_method: str = "explicit"
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChainEntry:
    """A single, immutable chain-of-custody event for a relationship."""

    stage: str
    actor: str
    description: str = ""
    occurred_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Relationship:
    """A candidate relationship between two semantic objects.

    ``relationship_id`` is deterministic (source + target + type + direction).
    Identity never changes after creation. ``evidence`` and ``provenance`` are
    attached separately via the lifecycle (never mutates the relationship in
    place).
    """

    relationship_id: str
    source: EndpointRef
    target: EndpointRef
    type: str
    direction: RelationshipDirection = RelationshipDirection.FORWARD
    strength: RelationshipStrength = RelationshipStrength.ASSERTIVE
    evidence: RelationshipEvidence | None = None
    confidence: RelationshipConfidence | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: RelationshipProvenance | None = None

    def __str__(self) -> str:
        return self.relationship_id


@dataclass(frozen=True)
class CanonicalRelationship:
    """A canonical, deduplicated relationship in the engine's semantic graph.

    ``canonical_id`` is derived from the deterministic identity so that the
    same relationship canonicalizes to one id regardless of source.
    ``exact_duplicate_of`` and ``revision_group_id`` carry the dedup/revision
    lineage (mirroring SHERLOCK's artifactInventoryModel.js
    ``exactDuplicateOf`` / ``revisionGroupId``).
    """

    canonical_id: str
    relationship_id: str
    source: EndpointRef
    target: EndpointRef
    type: str
    direction: RelationshipDirection = RelationshipDirection.FORWARD
    strength: RelationshipStrength = RelationshipStrength.ASSERTIVE
    evidence: RelationshipEvidence | None = None
    confidence: RelationshipConfidence | None = None
    exact_duplicate_of: str | None = None
    revision_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: RelationshipProvenance | None = None

    def __str__(self) -> str:
        return self.canonical_id


__all__ = [
    "CanonicalRelationship",
    "EndpointRef",
    "ChainEntry",
    "Relationship",
    "RelationshipConfidence",
    "RelationshipDirection",
    "RelationshipEvidence",
    "RelationshipIdentity",
    "RelationshipProvenance",
    "RelationshipStrength",
    "RelationshipType",
    "is_valid_relationship_type",
    "register_relationship_type",
]
