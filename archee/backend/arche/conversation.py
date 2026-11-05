"""
Conversation primitives for ARCHEngine.

Conversation owns turns. It does not own workspace state, memory placement,
archive policy, retrieval, or model execution.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4


CONVERSATION_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for conversation records."""
    return datetime.now(UTC).isoformat()


@dataclass(slots=True)
class TurnRecord:
    """One role/content event in a conversation."""

    turn_id: str = field(default_factory=lambda: str(uuid4()))
    role: str = "user"
    content: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable turn snapshot."""
        return asdict(self)


@dataclass(slots=True)
class Conversation:
    """Turn-owning conversation boundary.

    Conversation owns the ordered turn log. It may reference a session id later,
    but it does not own paper content, focus, context routing, memory placement,
    archive writes, or model calls.
    """

    conversation_id: str = field(default_factory=lambda: str(uuid4()))
    turns: list[TurnRecord] = field(default_factory=list)
    summary: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    modified_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable conversation snapshot."""
        return asdict(self)

    def append_turn(
        self,
        role: str,
        content: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> TurnRecord:
        """Append a turn without deciding memory placement."""
        turn = TurnRecord(role=role, content=content, metadata=dict(metadata or {}))
        self.turns.append(turn)
        self.touch()
        return turn

    def latest_turn(self) -> TurnRecord | None:
        """Return the most recent turn, if any."""
        if not self.turns:
            return None
        return self.turns[-1]

    def turn_count(self) -> int:
        """Return the number of turns in the conversation."""
        return len(self.turns)

    def clear_summary(self) -> None:
        """Clear compressed summary without touching raw turns."""
        self.summary = None
        self.touch()

    def touch(self) -> None:
        """Mark the conversation as changed."""
        self.modified_at = now_utc_iso()


def create_turn_record(
    role: str,
    content: str,
    *,
    metadata: dict[str, Any] | None = None,
) -> TurnRecord:
    """Create a turn record without appending it to a conversation."""
    return TurnRecord(role=role, content=content, metadata=dict(metadata or {}))


def create_conversation(
    *,
    turns: list[TurnRecord] | None = None,
    summary: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Conversation:
    """Create an inert conversation boundary."""
    return Conversation(
        turns=list(turns or []),
        summary=summary,
        metadata=dict(metadata or {}),
    )
