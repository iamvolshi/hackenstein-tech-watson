"""Knowledge domain model.

The durable, structured representation ERIE builds from evidence: analyzed
artifacts, claims, canonical claims, claim resolution, relationships between
claims, and per-claim provenance.

All data types here are immutable records. There are no extraction heuristics
and no vendor types; these are the shapes the knowledge pipeline moves.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

from erie.api.evidence import EvidenceReference


@dataclass(frozen=True)
class AnalyzedArtifact:
    """The analyzed form of a piece of evidence."""

    artifact_id: str
    source: EvidenceReference
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Claim:
    """A proposition extracted from an analyzed artifact."""

    text: str
    artifact_id: str
    source: EvidenceReference


@dataclass(frozen=True)
class CanonicalClaim:
    """A resolved claim stored in the engine's knowledge."""

    claim_id: str
    text: str


class ResolutionKind(StrEnum):
    """How a candidate claim relates to existing knowledge."""

    DUPLICATE = "duplicate"
    REFINED = "refined"
    SUPERSEDED = "superseded"
    CONTRADICTORY = "contradictory"
    INDEPENDENT = "independent"


@dataclass(frozen=True)
class ResolutionOutcome:
    """The classification of a single candidate claim."""

    kind: ResolutionKind
    candidate_id: str
    canonical_id: str | None = None


@dataclass(frozen=True)
class ClaimResolution:
    """The result of resolving candidate claims into canonical claims."""

    canonical: tuple[CanonicalClaim, ...] = ()
    outcomes: tuple[ResolutionOutcome, ...] = ()


class RelationshipType(StrEnum):
    """Relationship vocabulary between claims. Preserved from Sherlock."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DEPENDS_ON = "depends_on"
    DERIVED_FROM = "derived_from"
    DUPLICATES = "duplicates"
    REFINES = "refines"
    SUPERSEDES = "supersedes"


@dataclass(frozen=True)
class Relationship:
    """A typed relationship between two claims."""

    source_id: str
    kind: RelationshipType
    target_id: str


@dataclass(frozen=True)
class Provenance:
    """The provenance associated with a canonical claim."""

    sources: tuple[EvidenceReference, ...] = ()
    supporting: tuple[EvidenceReference, ...] = ()
    conflicting: tuple[EvidenceReference, ...] = ()
    confidence: float = 1.0
    acquired_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ClaimProvenance:
    """A provenance record bound to a claim id."""

    claim_id: str
    provenance: Provenance
