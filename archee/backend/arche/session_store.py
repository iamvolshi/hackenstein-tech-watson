"""Session store for ARCHEngine.

This module provides a simple in-memory session store for managing
engine sessions during testing and development.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .session_context import SessionContextPolicy
from .session_metadata import normalize_session_metadata
from .session_turn import SessionTurn


@dataclass(slots=True)
class Session:
    """A single engine session."""

    session_id: str = field(default_factory=lambda: str(uuid4()))
    cartridge_id: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Mapping[str, Any] = field(default_factory=dict)
    active: bool = True
    context_policy: SessionContextPolicy | None = None
    turns: list[SessionTurn] = field(default_factory=list)

    def __post_init__(self) -> None:
        # Validate and copy-protect metadata into a read-only mapping so callers
        # cannot mutate it through the original input or the exposed field.
        self.metadata = normalize_session_metadata(self.metadata)

    def touch(self) -> None:
        """Update the session's updated_at timestamp."""
        self.updated_at = datetime.now(timezone.utc).isoformat()

    def record_turn(
        self,
        *,
        user_message: str,
        response_content: str | None = None,
        provider_model: str | None = None,
        packet_id: str | None = None,
        request_params: dict[str, Any] | None = None,
    ) -> SessionTurn:
        """Append an in-memory record of one successful turn and return it.

        The record references the session and its bound cartridge by id; it does
        not embed cartridge meaning. Turns preserve append order via ``index``.
        """
        turn = SessionTurn(
            index=len(self.turns),
            session_id=self.session_id,
            cartridge_id=self.cartridge_id,
            user_message=user_message,
            response_content=response_content,
            provider_model=provider_model,
            packet_id=packet_id,
            request_params=dict(request_params or {}),
        )
        self.turns.append(turn)
        self.touch()
        return turn


class SessionStore:
    """In-memory session store."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create_session(
        self,
        cartridge_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        context_policy: SessionContextPolicy | None = None,
    ) -> Session:
        """Create a new session.

        Args:
            cartridge_id: Optional cartridge ID to associate with the session.
            metadata: Optional metadata dictionary.
            context_policy: Optional default context policy for the session.

        Returns:
            The newly created Session object.
        """
        session = Session(
            cartridge_id=cartridge_id,
            metadata=metadata,
            context_policy=context_policy,
        )
        self._sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> Session | None:
        """Retrieve a session by ID.

        Args:
            session_id: The session ID to look up.

        Returns:
            The Session if found, None otherwise.
        """
        return self._sessions.get(session_id)

    def update_session(
        self,
        session_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> Session | None:
        """Update an existing session.

        Args:
            session_id: The session ID to update.
            metadata: Optional metadata to merge into the session.

        Returns:
            The updated Session if found, None otherwise.
        """
        session = self._sessions.get(session_id)
        if session is None:
            return None

        if metadata:
            merged = {**session.metadata, **metadata}
            session.metadata = normalize_session_metadata(merged)
        session.touch()
        return session

    def delete_session(self, session_id: str) -> bool:
        """Delete a session.

        Args:
            session_id: The session ID to delete.

        Returns:
            True if the session was deleted, False if not found.
        """
        if session_id in self._sessions:
            del self._sessions[session_id]
            return True
        return False

    def list_sessions(self, active_only: bool = True) -> list[Session]:
        """List all sessions.

        Args:
            active_only: If True, only return active sessions.

        Returns:
            A list of Session objects.
        """
        sessions = list(self._sessions.values())
        if active_only:
            sessions = [s for s in sessions if s.active]
        return sessions

    def clear(self) -> None:
        """Clear all sessions from the store."""
        self._sessions.clear()
