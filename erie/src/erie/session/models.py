"""Session-domain models.

The Session Domain answers one question:

  "What bounded engine activity is currently occurring?"

A Session is an engine concept — not a chat session, browser session, user
session, or authentication session. It represents one bounded investigation
lifecycle. A Session owns references to one Investigation, zero or more
Workflows, zero or one Strategy, zero or more Decisions, and zero or one
Context. It owns no copies — only references.

Session references the engine domains (investigation, workflow, strategy,
decision, context, memory) but owns none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
States are semantic — they never trigger behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class SessionState(StrEnum):
    """Semantic state of a session.

    State never triggers behavior.
    """

    CREATED = "created"
    ACTIVE = "active"
    WAITING = "waiting"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SessionScope(StrEnum):
    """Semantic boundary of a session.

    Scope is semantic only.
    """

    INVESTIGATION = "investigation"
    CASE = "case"
    PROJECT = "project"
    ORGANIZATION = "organization"


class SessionParticipantKind(StrEnum):
    """Kind of engine object a session participant references."""

    INVESTIGATION = "investigation"
    WORKFLOW = "workflow"
    STRATEGY = "strategy"
    DECISION = "decision"
    CONTEXT = "context"


@dataclass(frozen=True)
class SessionParticipant:
    """A reference to a single engine object participating in a session.

    Participants are references only.
    """

    participant_id: str
    kind: SessionParticipantKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.participant_id or not str(self.participant_id).strip():
            raise ValueError("SessionParticipant.participant_id is required.")
        if not isinstance(self.kind, SessionParticipantKind):
            raise ValueError(
                f"SessionParticipant.kind is invalid: {self.kind!r}."
            )
        if not self.reference or not str(self.reference).strip():
            raise ValueError("SessionParticipant.reference is required.")


@dataclass(frozen=True)
class SessionSummary:
    """Immutable, derived summary of a session.

    Contains only derived session information.
    """

    session_id: str = ""
    scope: SessionScope = SessionScope.INVESTIGATION
    current_state: SessionState = SessionState.CREATED
    active_investigation: str = ""
    workflow_count: int = 0
    strategy_count: int = 0
    decision_count: int = 0
    context_count: int = 0
    participant_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.scope, SessionScope):
            raise ValueError(f"SessionSummary.scope is invalid: {self.scope!r}.")
        if not isinstance(self.current_state, SessionState):
            raise ValueError(
                f"SessionSummary.current_state is invalid: {self.current_state!r}."
            )
        for name in (
            "workflow_count",
            "strategy_count",
            "decision_count",
            "context_count",
            "participant_count",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"SessionSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class SessionIdentity:
    """The deterministic identity bundle for a session.

    ``session_id`` is derived from the investigation id + schema version.
    Never a UUID, timestamp, runtime state, or storage id.
    """

    session_id: str
    investigation_id: str
    investigation_canonical_id: str
    schema_version: int = 1


@dataclass(frozen=True)
class Session:
    """A complete, immutable bounded engine activity.

    Composes references to one Investigation, zero or more Workflows, zero or
    one Strategy, zero or more Decisions, and zero or one Context. Session
    represents bounded engine activity only — it never authenticates, stores,
    orchestrates, or executes.
    """

    session_id: str
    investigation_id: str
    investigation_canonical_id: str
    scope: SessionScope
    state: SessionState = SessionState.CREATED
    participants: tuple[SessionParticipant, ...] = ()
    summary: SessionSummary = field(default_factory=SessionSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.session_id


__all__ = [
    "Session",
    "SessionIdentity",
    "SessionParticipant",
    "SessionParticipantKind",
    "SessionScope",
    "SessionState",
    "SessionSummary",
]
