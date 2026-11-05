"""Specialist-domain exception hierarchy.

Every exception chains to :class:`SpecialistError` so callers can catch the
whole domain with one ``except SpecialistError``.
"""

from __future__ import annotations


class SpecialistError(Exception):
    """Base exception for all specialist-domain errors."""


class SpecialistValidationError(SpecialistError):
    """Raised when a specialist object violated a runtime invariant."""


class SpecialistIdentityError(SpecialistError):
    """Raised when a deterministic specialist identity cannot be computed."""


class SpecialistCompositionError(SpecialistError):
    """Raised when composition of specialist components fails."""


class SpecialistNotFoundError(SpecialistError):
    """Raised when a specialist assignment is not found."""
