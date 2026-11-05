"""Objective-domain exception hierarchy.

Every exception chains to :class:`ObjectiveError` so callers can catch the
whole domain with one ``except ObjectiveError``.
"""

from __future__ import annotations


class ObjectiveError(Exception):
    """Base exception for all objective-domain errors."""


class ObjectiveValidationError(ObjectiveError):
    """Raised when an objective object violated an engine invariant."""


class ObjectiveIdentityError(ObjectiveError):
    """Raised when a deterministic objective identity cannot be computed."""


class ObjectiveCompositionError(ObjectiveError):
    """Raised when composition of objective references fails."""


class ObjectiveStateError(ObjectiveError):
    """Raised when an objective state transition is invalid."""


class ObjectiveNotFoundError(ObjectiveError):
    """Raised when an objective dependency is not found."""
