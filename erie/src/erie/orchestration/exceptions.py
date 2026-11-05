"""Orchestration-domain exception hierarchy.

Every exception chains to :class:`OrchestrationError` so callers can catch the
whole domain with one ``except OrchestrationError``.
"""

from __future__ import annotations


class OrchestrationError(Exception):
    """Base exception for all orchestration-domain errors."""


class OrchestrationValidationError(OrchestrationError):
    """Raised when an orchestration object violated a runtime invariant."""


class OrchestrationIdentityError(OrchestrationError):
    """Raised when a deterministic orchestration identity cannot be computed."""


class OrchestrationCompositionError(OrchestrationError):
    """Raised when composition of orchestration components fails."""


class OrchestrationNotFoundError(OrchestrationError):
    """Raised when an orchestration object is not found."""
