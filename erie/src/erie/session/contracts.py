"""Session-domain contracts.

Defines engine interfaces only — what the Session engine requires of any
storage/state backend. No implementations.

The Session engine represents the canonical semantic boundary for a single
engine lifecycle. It composes references to investigations, workflows,
strategies, decisions, and context; it never authenticates, stores, or
executes.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.session.models import (
    Session,
    SessionIdentity,
    SessionParticipant,
    SessionState,
    SessionSummary,
)

__all__ = [
    "SessionEngine",
    "SessionRepository",
    "SessionValidator",
    "SessionIdentityProvider",
    "create_session_for_investigation",
    "get_session",
    "upsert_session",
    "is_session_id",
    "canonical_session_id",
    "SessionIdentity",
]


def is_session_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a session id (``session_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith("session_")


def canonical_session_id(
    investigation_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.session.identity import canonical_session_id as _cid

    return _cid(investigation_id, schema_version=schema_version)


def create_session_for_investigation(
    engine: "SessionEngine",
    investigation: Investigation | CanonicalInvestigation,
) -> Session:
    """Create a deterministic session for an investigation."""
    return engine.create_session(investigation)


def get_session(
    repo: "SessionRepository", session_id: str
) -> Session | None:
    """Fetch a session by its deterministic ``session_`` id."""
    if not is_session_id(session_id):
        from erie.session.exceptions import SessionIdentityError

        raise SessionIdentityError(
            f"{session_id!r} is not a valid canonical session id."
        )
    return repo.get_session(session_id)


def upsert_session(repo: "SessionRepository", session: Session) -> Session:
    """Upsert a session (idempotent by deterministic canonical id)."""
    return repo.upsert_session(session)


@runtime_checkable
class SessionEngine(Protocol):
    """State backend contract for the ERIE session layer.

    Implementations must be deterministic: identical inputs must produce
    identical Sessions (same session_id and derived summary).
    """

    @abstractmethod
    def create_session(
        self, investigation: Investigation | CanonicalInvestigation
    ) -> Session:
        """Create a deterministic session for an investigation."""

    @abstractmethod
    def attach_workflow(
        self, session: Session, reference: str
    ) -> Session:
        """Return a new session with a workflow reference attached."""

    @abstractmethod
    def attach_strategy(
        self, session: Session, reference: str
    ) -> Session:
        """Return a new session with a strategy reference attached."""

    @abstractmethod
    def attach_decision(
        self, session: Session, reference: str
    ) -> Session:
        """Return a new session with a decision reference attached."""

    @abstractmethod
    def change_state(
        self, session: Session, state: SessionState
    ) -> Session:
        """Return a new session advanced to a state."""

    @abstractmethod
    def derive_summary(self, session: Session) -> SessionSummary:
        """Derive the immutable session summary."""


@runtime_checkable
class SessionRepository(Protocol):
    """Storage contract the Session engine requires of any backend.

    All reads are by deterministic session id.
    """

    @abstractmethod
    def get_session(self, session_id: str) -> Session | None:
        """Return the session with ``session_`` id, or None."""

    @abstractmethod
    def upsert_session(self, session: Session) -> Session:
        """Insert or replace ``session`` (idempotent by session id)."""

    @abstractmethod
    def get_session_by_investigation(
        self, investigation_id: str
    ) -> Session | None:
        """Return the session for an investigation id, or None."""


@runtime_checkable
class SessionValidator(Protocol):
    """Validation contract for session objects."""

    @abstractmethod
    def validate_session(self, session: Session) -> bool:
        """Return True if the session passes engine validation."""

    @abstractmethod
    def validate_participant(self, participant: SessionParticipant) -> bool:
        """Return True if the participant is valid."""


@runtime_checkable
class SessionIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for sessions."""

    @abstractmethod
    def canonical_session_id(
        self, investigation_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic session id from investigation id."""
