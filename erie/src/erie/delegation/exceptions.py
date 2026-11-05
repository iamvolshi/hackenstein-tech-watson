"""Delegation-domain exception hierarchy.

Every exception chains to :class:`DelegationError` so callers can catch the
whole domain with one ``except DelegationError``.
"""

from __future__ import annotations


class DelegationError(Exception):
    """Base exception for all delegation-domain errors."""


class DelegationValidationError(DelegationError):
    """Raised when a delegation object violated a runtime invariant."""


class DelegationIdentityError(DelegationError):
    """Raised when a deterministic delegation identity cannot be computed."""


class DelegationCompositionError(DelegationError):
    """Raised when composition of delegation components fails."""


class DelegationNotFoundError(DelegationError):
    """Raised when a delegation object is not found."""
