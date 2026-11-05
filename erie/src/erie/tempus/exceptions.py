"""Tempus-domain exception hierarchy.

Every exception chains to :class:`TimelineError` so callers can catch the
whole domain with one ``except TimelineError``.
"""

from __future__ import annotations


class TimelineError(Exception):
    """Base exception for all tempus-domain errors."""


class TimelineValidationError(TimelineError):
    """Raised when a timeline event fails engine-invariant validation."""


class TimestampConflictError(TimelineError):
    """Raised when a timestamp cannot be reconciled or conflicts with another."""


class InvalidIntervalError(TimelineError):
    """Raised when an event interval is malformed (start after end, etc.)."""


class TemporalOrderingError(TimelineError):
    """Raised when events cannot be deterministically ordered."""


class TimelineIdentityError(TimelineError):
    """Raised when a timeline identity cannot be computed or is inconsistent."""


class TimelineConflictError(TimelineError):
    """Raised when a write conflicts with an existing timeline event."""


class TimelineNotFoundError(TimelineError):
    """Raised when a timeline event is not found."""


class CanonicalizationError(TimelineError):
    """Raised when canonicalization of a timeline event fails."""
