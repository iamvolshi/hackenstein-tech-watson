"""Chronos-domain exception hierarchy.

Every exception chains to :class:`ChronosError` so callers can catch the whole
domain with one ``except ChronosError``.
"""

from __future__ import annotations


class ChronosError(Exception):
    """Base exception for all chronos-domain errors."""


class ChronosValidationError(ChronosError):
    """Raised when a chronos object violated an engine invariant."""


class ChronosIdentityError(ChronosError):
    """Raised when a deterministic chronos identity cannot be computed."""


class ChronosCompositionError(ChronosError):
    """Raised when composition of a chronos world fails."""


class ChronosNotFoundError(ChronosError):
    """Raised when a knowledge object is not found in a world."""


class ChronosStateError(ChronosError):
    """Raised when a guarded state or synchronization transition is invalid."""
