"""Investigation-domain exception hierarchy.

Every exception chains to :class:`InvestigationError` so callers can catch the
whole domain with one ``except InvestigationError``.
"""

from __future__ import annotations


class InvestigationError(Exception):
    """Base exception for all investigation-domain errors."""


class InvestigationValidationError(InvestigationError):
    """Raised when an investigation record violated an engine invariant."""


class InvestigationIdentityError(InvestigationError):
    """Raised when a deterministic investigation identity cannot be computed."""


class InvestigationCompositionError(InvestigationError):
    """Raised when composition of investigation components fails."""


class InvestigationConflictError(InvestigationError):
    """Raised when a write conflicts with an existing investigation."""


class InvestigationNotFoundError(InvestigationError):
    """Raised when an investigation is not found."""


class InvestigationStatisticsError(InvestigationError):
    """Raised when investigation statistics are inconsistent."""
