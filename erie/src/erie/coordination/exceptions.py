"""Coordination-domain exception hierarchy.

Every exception chains to :class:`CoordinationError` so callers can catch the
whole domain with one ``except CoordinationError``.
"""

from __future__ import annotations


class CoordinationError(Exception):
    """Base exception for all coordination-domain errors."""


class CoordinationValidationError(CoordinationError):
    """Raised when a coordination object violated an engine invariant."""


class CoordinationIdentityError(CoordinationError):
    """Raised when a deterministic coordination identity cannot be computed."""


class CoordinationCompositionError(CoordinationError):
    """Raised when composition of coordination members fails."""


class CoordinationStateError(CoordinationError):
    """Raised when a coordination state transition is invalid."""


class CoordinationNotFoundError(CoordinationError):
    """Raised when a coordination member is not found."""
