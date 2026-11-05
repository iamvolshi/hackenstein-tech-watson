"""Runtime Persistence-domain exception hierarchy.

Every exception chains to :class:`PersistenceError` so callers can catch the
whole domain with one ``except PersistenceError``.
"""

from __future__ import annotations


class PersistenceError(Exception):
    """Base exception for all persistence-domain errors."""


class PersistenceValidationError(PersistenceError):
    """Raised when a persistence object violated a runtime invariant."""


class PersistenceIdentityError(PersistenceError):
    """Raised when a deterministic persistence identity cannot be computed."""


class PersistenceCompositionError(PersistenceError):
    """Raised when composition of persistence components fails."""


class PersistenceNotFoundError(PersistenceError):
    """Raised when a persistence object is not found."""
