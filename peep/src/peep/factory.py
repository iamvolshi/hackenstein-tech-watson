from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from peep.events import PeepEvent, validate_event


class EventFactory:
    def __init__(
        self,
        session_id: str,
        source_type: str,
        source_id: str,
        starting_sequence: int = 0,
    ) -> None:
        if not session_id:
            raise ValueError("session_id must not be empty")
        if not source_type:
            raise ValueError("source_type must not be empty")
        if not source_id:
            raise ValueError("source_id must not be empty")
        if starting_sequence < 0:
            raise ValueError("starting_sequence must be greater than or equal to 0")
        self._session_id = session_id
        self._source_type = source_type
        self._source_id = source_id
        self._next_sequence = starting_sequence

    @property
    def session_id(self) -> str:
        return self._session_id

    def create(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PeepEvent:
        event = PeepEvent(
            event_id=str(uuid4()),
            event_type=event_type,
            occurred_at=datetime.now(UTC),
            source_type=self._source_type,
            source_id=self._source_id,
            session_id=self._session_id,
            sequence=self._next_sequence,
            payload=dict(payload) if payload is not None else {},
            metadata=dict(metadata) if metadata is not None else {},
            schema_version=1,
        )
        validate_event(event)
        self._next_sequence += 1
        return event


__all__ = ["EventFactory"]
