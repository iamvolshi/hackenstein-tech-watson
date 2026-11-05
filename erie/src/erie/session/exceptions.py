"""Session-domain exception hierarchy.

Every exception chains to :class:`SessionError` so callers can catch the whole
domain with one ``except SessionError``.
"""

from __future__ import annotations


class SessionError(Exception):
    """Base exception for all session-domain errors."""


class SessionValidationError(SessionError):
    """Raised when a session object violated an engine invariant."""


class SessionIdentityError(SessionError):
    """Raised when a deterministic session identity cannot be computed."""


class SessionCompositionError(SessionError):
    """Raised when composition of session participants fails."""


class SessionStateError(SessionError):
    """Raised when a session state transition is invalid."""


class SessionNotFoundError(SessionError):
    """Raised when a session participant is not found."""
