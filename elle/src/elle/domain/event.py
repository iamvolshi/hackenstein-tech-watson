"""Immutable developmental Event domain model.

Events record historical occurrences within ELLE's learning surface.
Events are strictly append-only and historically immutable.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Mapping, Optional

from elle._internal import (
    _freeze,
    _now_utc,
    _require_datetime,
    _require_mapping,
    _require_non_blank_str,
    _require_non_empty_str,
)


@dataclass(frozen=True, slots=True)
class Event:
    """Immutable record of an occurrence in the developmental lifecycle.

    Once instantiated, an Event cannot be mutated, ensuring historical
    fidelity for downstream learning, replay, and provenance tracking.
    """

    event_id: str
    event_type: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=_now_utc)

    def __post_init__(self) -> None:
        _require_non_empty_str(self.event_id, "event_id and event_type must be non-empty")
        _require_non_blank_str(self.event_type, "event_id and event_type must be non-empty")
        _require_mapping(self.payload, "payload and metadata must be mappings")
        _require_mapping(self.metadata, "payload and metadata must be mappings")
        _require_datetime(self.timestamp, "timestamp must be a datetime")
        # Ensure immutable mappings are used internally
        if not isinstance(self.payload, MappingProxyType):
            object.__setattr__(self, "payload", _freeze(self.payload))
        if not isinstance(self.metadata, MappingProxyType):
            object.__setattr__(self, "metadata", _freeze(self.metadata))

    @property
    def id(self) -> str:
        """Alias for event_id for consistent identifier access."""
        return self.event_id

    @classmethod
    def create(
        cls,
        event_type: str,
        payload: Optional[Mapping[str, Any]] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        event_id: Optional[str] = None,
        timestamp: Optional[datetime] = None,
    ) -> Event:
        """Factory method to construct an immutable Event with default identifiers."""
        if event_id is not None:
            _require_non_empty_str(event_id, "event_id must be non-empty when provided")
        return cls(
            event_id=event_id if event_id is not None else str(uuid.uuid4()),
            event_type=event_type,
            payload=dict(payload) if payload is not None else {},
            metadata=dict(metadata) if metadata is not None else {},
            timestamp=timestamp if timestamp is not None else _now_utc(),
        )
