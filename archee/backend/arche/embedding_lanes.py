"""
Embedding lane primitives for ARCHEngine.

Embedding lanes record separate retrieval spaces for facts, episodes,
relationships, myths, lessons, and culture.

They do not own memory, meaning, archive policy, retrieval judgment, or
behavior. Multiple embedding spaces may coexist. No single embedding space owns
memory.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4


EMBEDDING_LANES_VERSION = "0.1.0"


class EmbeddingLaneKind(str, Enum):
    """Canonical embedding lanes."""

    FACTS = "facts"
    EPISODES = "episodes"
    RELATIONSHIPS = "relationships"
    MYTHS = "myths"
    LESSONS = "lessons"
    CULTURE = "culture"
    CUSTOM = "custom"


@dataclass(slots=True)
class EmbeddingLane:
    """A named embedding space."""

    lane_id: str = field(default_factory=lambda: str(uuid4()))
    kind: EmbeddingLaneKind = EmbeddingLaneKind.CUSTOM
    name: str = ""
    owner: str | None = None
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable lane snapshot."""
        return asdict(self)


@dataclass(slots=True)
class LaneRecord:
    """A record assigned to an embedding lane."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    lane_id: str = ""
    item_id: str = ""
    source: str | None = None
    embedding_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable lane record."""
        return asdict(self)


@dataclass(slots=True)
class EmbeddingSurface:
    """Inert embedding lane registry."""

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    lanes: dict[str, EmbeddingLane] = field(default_factory=dict)
    records: list[LaneRecord] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable surface snapshot."""
        return {
            "surface_id": self.surface_id,
            "lane_count": len(self.lanes),
            "record_count": len(self.records),
            "metadata": dict(self.metadata),
        }

    def register_lane(self, lane: EmbeddingLane) -> EmbeddingLane:
        """Register a lane without embedding content."""
        self.lanes[lane.lane_id] = lane
        return lane

    def lane_by_kind(self, kind: EmbeddingLaneKind) -> EmbeddingLane | None:
        """Return the first lane matching a kind."""
        for lane in self.lanes.values():
            if lane.kind == kind:
                return lane
        return None

    def assign_record(self, record: LaneRecord) -> LaneRecord:
        """Assign an item to a lane without creating embeddings."""
        if record.lane_id not in self.lanes:
            raise KeyError(f"unknown lane: {record.lane_id}")
        self.records.append(record)
        return record

    def records_for_lane(self, lane_id: str) -> list[LaneRecord]:
        """Return records assigned to one lane."""
        return [record for record in self.records if record.lane_id == lane_id]

    def get_lanes(self) -> list[dict[str, Any]]:
        """Return lanes for operator-visible diagnostics."""
        return [lane.as_dict() for lane in self.lanes.values()]

    def get_records(self) -> list[dict[str, Any]]:
        """Return lane records for operator-visible diagnostics."""
        return [record.as_dict() for record in self.records]


def create_embedding_lane(
    kind: EmbeddingLaneKind,
    *,
    name: str = "",
    owner: str | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> EmbeddingLane:
    """Create an embedding lane record."""
    return EmbeddingLane(
        kind=kind,
        name=name or kind.value,
        owner=owner,
        description=description,
        metadata=dict(metadata or {}),
    )


def create_lane_record(
    lane_id: str,
    item_id: str,
    *,
    source: str | None = None,
    embedding_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> LaneRecord:
    """Create a lane assignment record."""
    return LaneRecord(
        lane_id=lane_id,
        item_id=item_id,
        source=source,
        embedding_id=embedding_id,
        metadata=dict(metadata or {}),
    )


def create_embedding_surface(*, metadata: dict[str, Any] | None = None) -> EmbeddingSurface:
    """Create an inert embedding surface."""
    return EmbeddingSurface(metadata=dict(metadata or {}))


def default_embedding_lanes(*, owner: str | None = None) -> list[EmbeddingLane]:
    """Return canonical ARCHE embedding lanes."""
    return [
        create_embedding_lane(EmbeddingLaneKind.FACTS, owner=owner),
        create_embedding_lane(EmbeddingLaneKind.EPISODES, owner=owner),
        create_embedding_lane(EmbeddingLaneKind.RELATIONSHIPS, owner=owner),
        create_embedding_lane(EmbeddingLaneKind.MYTHS, owner=owner),
        create_embedding_lane(EmbeddingLaneKind.LESSONS, owner=owner),
        create_embedding_lane(EmbeddingLaneKind.CULTURE, owner=owner),
    ]
