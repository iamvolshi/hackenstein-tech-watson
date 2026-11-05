"""Reasoning-domain exception hierarchy.

Every exception chains to :class:`ReasoningError` so callers can catch the
whole domain with one ``except ReasoningError``.
"""

from __future__ import annotations


class ReasoningError(Exception):
    """Base exception for all reasoning-domain errors."""


class ReasoningValidationError(ReasoningError):
    """Raised when a reasoning result violated an engine invariant."""


class ReasoningIdentityError(ReasoningError):
    """Raised when a deterministic reasoning identity cannot be computed."""


class ReasoningEvaluationError(ReasoningError):
    """Raised when evaluation of an investigation fails."""


class ReasoningCompositionError(ReasoningError):
    """Raised when composition of reasoning results fails."""


class ReasoningConfidenceError(ReasoningError):
    """Raised when reasoning confidence is invalid."""
