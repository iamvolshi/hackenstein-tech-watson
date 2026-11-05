"""Explanation-domain exception hierarchy.

Every exception chains to :class:`ExplanationError` so callers can catch the
whole domain with one ``except ExplanationError``.
"""

from __future__ import annotations


class ExplanationError(Exception):
    """Base exception for all explanation-domain errors."""


class ExplanationValidationError(ExplanationError):
    """Raised when an explanation object violated an engine invariant."""


class ExplanationIdentityError(ExplanationError):
    """Raised when a deterministic explanation identity cannot be computed."""


class ExplanationCompositionError(ExplanationError):
    """Raised when composition of explanation graph components fails."""


class ExplanationNotFoundError(ExplanationError):
    """Raised when an explanation is not found."""
