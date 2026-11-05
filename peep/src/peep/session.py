from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

SESSION_STATE_CREATED = "created"
SESSION_STATE_ACTIVE = "active"
SESSION_STATE_ENDED = "ended"
SESSION_STATE_FAILED = "failed"

_VALID_STATES: frozenset[str] = frozenset(
    {
        SESSION_STATE_CREATED,
        SESSION_STATE_ACTIVE,
        SESSION_STATE_ENDED,
        SESSION_STATE_FAILED,
    }
)


@dataclass(frozen=True, slots=True)
class PeepSession:
    session_id: str
    created_at: datetime
    last_activity_at: datetime
    state: str
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1


def validate_session(session: PeepSession) -> None:
    if not session.session_id:
        raise ValueError("session_id must not be empty")
    if not session.state:
        raise ValueError("state must not be empty")
    if session.state not in _VALID_STATES:
        raise ValueError("invalid session state")
    if session.schema_version != 1:
        raise ValueError("schema_version must equal 1")


__all__ = [
    "PeepSession",
    "validate_session",
    "SESSION_STATE_CREATED",
    "SESSION_STATE_ACTIVE",
    "SESSION_STATE_ENDED",
    "SESSION_STATE_FAILED",
]
