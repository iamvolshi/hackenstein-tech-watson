"""Planning-domain exception hierarchy.

Every exception chains to :class:`PlanningError` so callers can catch the
whole domain with one ``except PlanningError``.
"""

from __future__ import annotations


class PlanningError(Exception):
    """Base exception for all planning-domain errors."""


class PlanningValidationError(PlanningError):
    """Raised when a plan object violated an engine invariant."""


class PlanningIdentityError(PlanningError):
    """Raised when a deterministic plan identity cannot be computed."""


class PlanningCompositionError(PlanningError):
    """Raised when composition of a plan fails."""


class PlanningOrderError(PlanningError):
    """Raised when plan steps cannot be deterministically ordered."""


class PlanningDependencyError(PlanningError):
    """Raised when plan dependencies are invalid."""
