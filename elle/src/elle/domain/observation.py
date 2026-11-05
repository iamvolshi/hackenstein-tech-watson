"""Immutable developmental observation and event models with append-only semantics."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Iterator, Mapping, Optional, Sequence

from elle._internal import (
    _freeze,
    _require_datetime,
    _require_instance,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
    _require_non_negative_int,
    _sequence,
)
from elle.domain.ancestry import ProvenanceTrace
from elle.domain.scope import RuleScope


@dataclass(frozen=True, kw_only=True)
class DevelopmentalObservation:
    """An immutable discrete observation recorded during engine experience."""

    observation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str
    scope: RuleScope
    payload: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    provenance: Optional[ProvenanceTrace] = None
    sequence_number: int = 0
    recorded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        _require_non_blank_str(
            self.event_type, "observation_id and event_type must be non-empty"
        )
        _require_non_empty_str(
            self.observation_id, "observation_id and event_type must be non-empty"
        )
        _require_non_negative_int(
            self.sequence_number, "sequence_number must be a non-negative integer"
        )
        _require_instance(self.scope, RuleScope, "scope must be a RuleScope")
        _require_mapping(self.payload, "payload must be a mapping")
        if self.provenance is not None:
            _require_instance(
                self.provenance, ProvenanceTrace, "provenance must be a ProvenanceTrace or None"
            )
        _require_datetime(self.recorded_at, "recorded_at must be a datetime")
        if not isinstance(self.payload, MappingProxyType):
            object.__setattr__(self, "payload", _freeze(self.payload))


@dataclass(frozen=True, kw_only=True)
class ObservationLog:
    """Immutable append-only log of developmental observations."""

    entries: tuple[DevelopmentalObservation, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "entries", _sequence(self.entries, "entries"))
        if any(not isinstance(entry, DevelopmentalObservation) for entry in self.entries):
            raise TypeError("entries must contain only DevelopmentalObservation instances")
        ids = [entry.observation_id for entry in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("ObservationLog cannot contain duplicate observation ids")
        if any(entry.sequence_number != index for index, entry in enumerate(self.entries)):
            raise ValueError("ObservationLog sequence numbers must be contiguous from zero")

    def __len__(self) -> int:
        return len(self.entries)

    def __iter__(self) -> Iterator[DevelopmentalObservation]:
        return iter(self.entries)

    def append(self, observation: DevelopmentalObservation) -> ObservationLog:
        """Return a new ObservationLog with the appended observation."""
        if not isinstance(observation, DevelopmentalObservation):
            raise TypeError("observation must be a DevelopmentalObservation")
        if any(entry.observation_id == observation.observation_id for entry in self.entries):
            raise ValueError(f"duplicate observation id: {observation.observation_id}")
        expected_seq = len(self.entries)
        if observation.sequence_number != expected_seq:
            raise ValueError(
                f"observation sequence_number must be {expected_seq}, "
                f"got {observation.sequence_number}"
            )
        return ObservationLog(entries=(*self.entries, observation))

    @classmethod
    def from_observations(cls, observations: Sequence[DevelopmentalObservation]) -> ObservationLog:
        """Build a correctly sequenced log while preserving every observation ID."""
        log = cls()
        for observation in observations:
            log = log.append(
                DevelopmentalObservation(
                    observation_id=observation.observation_id,
                    event_type=observation.event_type,
                    scope=observation.scope,
                    payload=observation.payload,
                    provenance=observation.provenance,
                    sequence_number=len(log.entries),
                    recorded_at=observation.recorded_at,
                )
            )
        return log

    def filter_by_scope(self, scope: RuleScope) -> tuple[DevelopmentalObservation, ...]:
        """Extract observations matching given scope criteria without cross-scope leakage."""
        return tuple(obs for obs in self.entries if obs.scope == scope)
