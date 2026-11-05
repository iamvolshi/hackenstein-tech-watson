"""Domain model for Gossip with first-class GRAY unresolved state."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Mapping, Optional, Sequence

from elle._internal import (
    _freeze,
    _now_utc,
    _require_datetime,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
    _sequence,
)
from elle.domain.observation import DevelopmentalObservation


class GossipState(str, Enum):
    """Lifecycle states for Gossip learning objects."""

    GRAY = "GRAY"
    ACTIVE = "ACTIVE"
    RESOLVED = "RESOLVED"
    DISCARDED = "DISCARDED"
    SUSPENDED = "SUSPENDED"


@dataclass(frozen=True)
class Gossip:
    """First-class unresolved learning object in ELLE.

    Represents an emerging hypothesis, developmental question, or unresolved dynamic
    without forcing premature crystallization or schema closure.
    """

    gossip_id: str
    thesis: str
    state: GossipState = GossipState.GRAY
    provenance_references: tuple[str, ...] = field(default_factory=tuple)
    observations: tuple[DevelopmentalObservation, ...] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_now_utc)
    updated_at: datetime = field(default_factory=_now_utc)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.gossip_id, "gossip_id and thesis must be non-empty")
        _require_non_blank_str(self.thesis, "gossip_id and thesis must be non-empty")
        if not isinstance(self.state, GossipState):
            try:
                object.__setattr__(self, "state", GossipState(self.state))
            except ValueError as exc:
                raise ValueError(f"unsupported gossip state: {self.state!r}") from exc
        _require_datetime(self.created_at, "created_at and updated_at must be datetimes")
        _require_datetime(self.updated_at, "created_at and updated_at must be datetimes")
        object.__setattr__(
            self,
            "provenance_references",
            _sequence(self.provenance_references, "provenance_references"),
        )
        object.__setattr__(self, "observations", _sequence(self.observations, "observations"))
        if any(not isinstance(item, DevelopmentalObservation) for item in self.observations):
            raise TypeError("observations must contain only DevelopmentalObservation instances")
        if any(not isinstance(ref, str) or not ref for ref in self.provenance_references):
            raise ValueError("provenance_references must contain non-empty strings")
        if len(set(self.provenance_references)) != len(self.provenance_references):
            raise ValueError("provenance_references cannot contain duplicates")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @property
    def id(self) -> str:
        """Convenience accessor for gossip_id."""
        return self.gossip_id

    @property
    def is_gray(self) -> bool:
        """Return True if the Gossip is currently in the unresolved GRAY state."""
        return self.state == GossipState.GRAY

    @classmethod
    def create(
        cls,
        thesis: str,
        state: GossipState | str = GossipState.GRAY,
        provenance_references: Optional[Sequence[str]] = None,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        gossip_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> Gossip:
        """Factory method to create a new Gossip instance."""
        if gossip_id is not None:
            _require_non_empty_str(gossip_id, "gossip_id must be non-empty when provided")
        now = timestamp if timestamp is not None else _now_utc()
        try:
            resolved_state = GossipState(state)
        except ValueError as exc:
            raise ValueError(f"unsupported gossip state: {state!r}") from exc
        return cls(
            gossip_id=gossip_id if gossip_id is not None else f"gsp-{uuid.uuid4().hex[:12]}",
            thesis=thesis,
            state=resolved_state,
            provenance_references=(
                _sequence(provenance_references, "provenance_references")
                if provenance_references is not None
                else ()
            ),
            observations=tuple(observations) if observations is not None else (),
            metadata=dict(metadata) if metadata is not None else {},
            created_at=now,
            updated_at=now,
        )

    def with_state(
        self, new_state: GossipState | str, timestamp: Optional[datetime] = None
    ) -> Gossip:
        """Transition gossip to a new state."""
        try:
            resolved_state = GossipState(new_state)
        except ValueError as exc:
            raise ValueError(f"unsupported gossip state: {new_state!r}") from exc
        return Gossip(
            gossip_id=self.gossip_id,
            thesis=self.thesis,
            state=resolved_state,
            provenance_references=self.provenance_references,
            observations=self.observations,
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )

    def add_observation(
        self, observation: DevelopmentalObservation, timestamp: Optional[datetime] = None
    ) -> Gossip:
        """Append an attributable observation to this Gossip record."""
        if not isinstance(observation, DevelopmentalObservation):
            raise TypeError("observation must be a DevelopmentalObservation")
        if any(
            existing.observation_id == observation.observation_id for existing in self.observations
        ):
            return self
        return Gossip(
            gossip_id=self.gossip_id,
            thesis=self.thesis,
            state=self.state,
            provenance_references=self.provenance_references,
            observations=(*self.observations, observation),
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )

    def add_provenance_reference(
        self, reference_id: str, timestamp: Optional[datetime] = None
    ) -> Gossip:
        """Append a provenance reference string."""
        if not reference_id:
            raise ValueError("reference_id must be non-empty")
        if reference_id in self.provenance_references:
            return self
        return Gossip(
            gossip_id=self.gossip_id,
            thesis=self.thesis,
            state=self.state,
            provenance_references=(*self.provenance_references, reference_id),
            observations=self.observations,
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )
