"""Investigation-domain models.

Frozen, immutable dataclasses for the canonical composition of an investigation.
The Investigation Domain composes the existing engine domains (claims, evidence,
entities, relationships, canon) into a single immutable object.

Identity is NOT deterministic from content alone — investigations are authored
units with a human-assigned identifier. The InvestigationIdentity bundle
carries the investigation_id and derives a deterministic canonical_id from
it + a schema version for reproducibility.

Identity strategy:
  - investigation_id = caller-supplied canonical identifier (deterministic input)
  - canonical_id     = "investigation_" + sha256(investigation_id + schema_version)[:16]

The investigation_id is never a UUID or storage id — it is a content-derived
or human-assigned canonical identifier. The canonical_id is derived from it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class InvestigationStatus(StrEnum):
    """Descriptive lifecycle state of an investigation.

    State is descriptive only — it does not control orchestration.
    """

    EMPTY = "empty"
    BUILDING = "building"
    COMPLETE = "complete"
    ARCHIVED = "archived"


class ReferenceKind(StrEnum):
    """Kind of domain reference held by an investigation."""

    EVIDENCE = "evidence"
    CLAIM = "claim"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    CANON = "canon"


@dataclass(frozen=True)
class InvestigationReference:
    """A reference to a domain object within an investigation.

    The Investigation holds references (by id) to the underlying domain
    objects — it does not duplicate their full models. Each reference records
    the id, the kind of domain object, and the canonical id (if applicable).
    """

    reference_id: str
    kind: ReferenceKind
    canonical_id: str | None = None
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.reference_id or not str(self.reference_id).strip():
            raise ValueError("InvestigationReference.reference_id is required.")


@dataclass(frozen=True)
class InvestigationStatistics:
    """Immutable, derived statistics about an investigation's composition.

    Statistics are computed from the investigation's references. They must
    never become authoritative data — the references are the source of truth.
    """

    evidence_count: int = 0
    claim_count: int = 0
    entity_count: int = 0
    relationship_count: int = 0
    canon_event_count: int = 0
    total_references: int = 0

    def __post_init__(self) -> None:
        for name in (
            "evidence_count",
            "claim_count",
            "entity_count",
            "relationship_count",
            "canon_event_count",
            "total_references",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(f"InvestigationStatistics.{name} must be non-negative, got {val}.")


@dataclass(frozen=True)
class InvestigationSummary:
    """Immutable summary metadata for an investigation.

    The summary contains metadata only — it must never duplicate engine state.
    """

    title: str = ""
    description: str = ""
    status: InvestigationStatus = InvestigationStatus.EMPTY
    confidence: float = 1.0
    version: int = 1
    updated_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.confidence < 0.0 or self.confidence > 1.0:
            raise ValueError(
                f"InvestigationSummary.confidence must be in [0, 1], got {self.confidence}."
            )
        if self.version < 1:
            raise ValueError(
                f"InvestigationSummary.version must be >= 1, got {self.version}."
            )


@dataclass(frozen=True)
class InvestigationIdentity:
    """The identity bundle for an investigation.

    ``investigation_id`` is the human-assigned or content-derived canonical
    identifier. ``canonical_id`` is derived deterministically from it +
    schema version.
    """

    investigation_id: str
    canonical_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Investigation:
    """An immutable composition of all engine domains into a single investigation.

    The Investigation holds references to domain objects (by id) and a summary.
    It does not duplicate the full domain models — those remain in their
    respective domains. The investigation_id is deterministic from its
    content, never a UUID or storage id.
    """

    investigation_id: str
    canonical_id: str
    references: tuple[InvestigationReference, ...] = ()
    statistics: InvestigationStatistics = field(default_factory=InvestigationStatistics)
    summary: InvestigationSummary = field(default_factory=InvestigationSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.investigation_id


@dataclass(frozen=True)
class CanonicalInvestigation:
    """A canonical, validated investigation in the engine's knowledge graph.

    Adds ``exact_duplicate_of`` and ``revision_group_id`` for dedup/revision
    lineage, mirroring SHERLOCK's artifactInventoryModel.js semantics.
    """

    canonical_id: str
    investigation_id: str
    references: tuple[InvestigationReference, ...] = ()
    statistics: InvestigationStatistics = field(default_factory=InvestigationStatistics)
    summary: InvestigationSummary = field(default_factory=InvestigationSummary)
    exact_duplicate_of: str | None = None
    revision_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.canonical_id


__all__ = [
    "CanonicalInvestigation",
    "Investigation",
    "InvestigationIdentity",
    "InvestigationStatistics",
    "InvestigationStatus",
    "InvestigationSummary",
    "InvestigationSummary",
    "InvestigationReference",
    "ReferenceKind",
]
