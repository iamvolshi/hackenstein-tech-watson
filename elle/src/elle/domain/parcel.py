"""Domain model for Parcel, ELLE's traveling developmental work object."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping, Optional, Sequence, Union

from elle._internal import (
    _freeze,
    _now_utc,
    _require_datetime,
    _require_instance,
    _require_mapping,
    _require_non_empty_str,
    _sequence,
)
from elle.domain.ancestry import ProvenanceTrace
from elle.domain.assessment import Assessment
from elle.domain.event import Event
from elle.domain.observation import DevelopmentalObservation


@dataclass(frozen=True)
class Parcel:
    """Traveling developmental work object carrying an immutable Event.

    Accumulates attributable developmental material (assessments, observations,
    gossip references, provenance traces) while preserving the underlying Event's immutability.
    """

    parcel_id: str
    event: Event
    assessments: tuple[Assessment, ...] = field(default_factory=tuple)
    observations: tuple[DevelopmentalObservation, ...] = field(default_factory=tuple)
    gossip_references: tuple[str, ...] = field(default_factory=tuple)
    provenance_traces: tuple[ProvenanceTrace, ...] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_now_utc)
    updated_at: datetime = field(default_factory=_now_utc)

    def __post_init__(self) -> None:
        for field_name in (
            "assessments",
            "observations",
            "gossip_references",
            "provenance_traces",
        ):
            object.__setattr__(self, field_name, _sequence(getattr(self, field_name), field_name))
        _require_non_empty_str(self.parcel_id, "parcel_id must be a non-empty string")
        _require_instance(self.event, Event, "event must be an Event")
        _require_datetime(self.created_at, "created_at and updated_at must be datetimes")
        _require_datetime(self.updated_at, "created_at and updated_at must be datetimes")
        if any(not isinstance(item, Assessment) for item in self.assessments):
            raise TypeError("assessments must contain only Assessment instances")
        if any(not isinstance(item, DevelopmentalObservation) for item in self.observations):
            raise TypeError("observations must contain only DevelopmentalObservation instances")
        if any(not isinstance(item, ProvenanceTrace) for item in self.provenance_traces):
            raise TypeError("provenance_traces must contain only ProvenanceTrace instances")
        if any(not isinstance(ref, str) or not ref for ref in self.gossip_references):
            raise ValueError("gossip_references must contain non-empty strings")
        if len(set(self.gossip_references)) != len(self.gossip_references):
            raise ValueError("gossip_references cannot contain duplicates")
        _require_mapping(self.metadata, "metadata must be a mapping")
        object.__setattr__(self, "metadata", _freeze(self.metadata))

    @property
    def id(self) -> str:
        """Convenience accessor for parcel_id."""
        return self.parcel_id

    @classmethod
    def create(
        cls,
        event: Event,
        assessments: Optional[Sequence[Assessment]] = None,
        observations: Optional[Sequence[DevelopmentalObservation]] = None,
        gossip_references: Optional[Sequence[str]] = None,
        provenance_traces: Optional[Sequence[ProvenanceTrace]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        parcel_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> Parcel:
        """Factory method to create a new Parcel with an immutable initial event."""
        if parcel_id is not None:
            _require_non_empty_str(parcel_id, "parcel_id must be non-empty when provided")
        now = timestamp if timestamp is not None else _now_utc()
        return cls(
            parcel_id=parcel_id if parcel_id is not None else f"pcl-{uuid.uuid4().hex[:12]}",
            event=event,
            assessments=tuple(assessments) if assessments is not None else (),
            observations=tuple(observations) if observations is not None else (),
            gossip_references=(
                _sequence(gossip_references, "gossip_references")
                if gossip_references is not None
                else ()
            ),
            provenance_traces=(tuple(provenance_traces) if provenance_traces is not None else ()),
            metadata=dict(metadata) if metadata is not None else {},
            created_at=now,
            updated_at=now,
        )

    def add_assessment(
        self, assessment: Assessment, timestamp: Optional[datetime] = None
    ) -> Parcel:
        """Return a new Parcel with the appended assessment."""
        if not isinstance(assessment, Assessment):
            raise TypeError("assessment must be an Assessment")
        if any(existing.assessment_id == assessment.assessment_id for existing in self.assessments):
            return self
        return Parcel(
            parcel_id=self.parcel_id,
            event=self.event,
            assessments=(*self.assessments, assessment),
            observations=self.observations,
            gossip_references=self.gossip_references,
            provenance_traces=self.provenance_traces,
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )

    def add_observation(
        self, observation: DevelopmentalObservation, timestamp: Optional[datetime] = None
    ) -> Parcel:
        """Return a new Parcel with the appended observation."""
        if not isinstance(observation, DevelopmentalObservation):
            raise TypeError("observation must be a DevelopmentalObservation")
        if any(
            existing.observation_id == observation.observation_id for existing in self.observations
        ):
            return self
        return Parcel(
            parcel_id=self.parcel_id,
            event=self.event,
            assessments=self.assessments,
            observations=(*self.observations, observation),
            gossip_references=self.gossip_references,
            provenance_traces=self.provenance_traces,
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )

    def attach_gossip(
        self, gossip: Union[str, Any], timestamp: Optional[datetime] = None
    ) -> Parcel:
        """Attach a gossip identifier or Gossip instance reference."""
        gossip_id = gossip.gossip_id if hasattr(gossip, "gossip_id") else str(gossip)
        if gossip_id in self.gossip_references:
            return self
        return Parcel(
            parcel_id=self.parcel_id,
            event=self.event,
            assessments=self.assessments,
            observations=self.observations,
            gossip_references=(*self.gossip_references, gossip_id),
            provenance_traces=self.provenance_traces,
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )

    def add_provenance_trace(
        self, trace: ProvenanceTrace, timestamp: Optional[datetime] = None
    ) -> Parcel:
        """Return a new Parcel with the appended provenance trace."""
        return Parcel(
            parcel_id=self.parcel_id,
            event=self.event,
            assessments=self.assessments,
            observations=self.observations,
            gossip_references=self.gossip_references,
            provenance_traces=(*self.provenance_traces, trace),
            metadata=dict(self.metadata),
            created_at=self.created_at,
            updated_at=timestamp if timestamp is not None else _now_utc(),
        )
