"""Canon-domain exception hierarchy.

Every exception chains to :class:`CanonError` so callers can catch the
whole domain with one ``except CanonError``.
"""

from __future__ import annotations


class CanonError(Exception):
    """Base exception for all canon-domain errors."""


class CanonValidationError(CanonError):
    """Raised when a canon event fails engine-invariant validation."""


class CanonIdentityError(CanonError):
    """Raised when a canon identity cannot be computed or is inconsistent."""


class CanonConflictError(CanonError):
    """Raised when a write conflicts with an existing canon event."""


class CanonNotFoundError(CanonError):
    """Raised when a canon event is not found."""


class CanonMergeError(CanonError):
    """Raised when merging canon events fails due to conflicting data."""


class CanonSplitError(CanonError):
    """Raised when splitting a canon event fails."""


class CanonOrderingError(CanonError):
    """Raised when canon events cannot be deterministically ordered."""


class CanonTemporalError(CanonError):
    """Raised when a temporal reference is invalid or inconsistent."""


class CanonCanonicalizationError(CanonError):
    """Raised when canonicalization of a canon event fails."""
