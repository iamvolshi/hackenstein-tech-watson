"""Agent-domain exception hierarchy.

Every exception chains to :class:`AgentError` so callers can catch the whole
domain with one ``except AgentError``.
"""

from __future__ import annotations


class AgentError(Exception):
    """Base exception for all agent-domain errors."""


class AgentValidationError(AgentError):
    """Raised when an agent object violated a runtime invariant."""


class AgentIdentityError(AgentError):
    """Raised when a deterministic agent identity cannot be computed."""


class AgentCompositionError(AgentError):
    """Raised when composition of agent components fails."""


class AgentStateError(AgentError):
    """Raised when an agent state transition is invalid."""


class AgentNotFoundError(AgentError):
    """Raised when an agent assignment is not found."""
