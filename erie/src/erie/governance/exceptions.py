"""Governance-domain exception hierarchy.

Every exception chains to :class:`GovernanceError` so callers can catch the
whole domain with one ``except GovernanceError``.
"""

from __future__ import annotations


class GovernanceError(Exception):
    """Base exception for all governance-domain errors."""


class GovernanceValidationError(GovernanceError):
    """Raised when a governance object violated a runtime invariant."""


class GovernanceIdentityError(GovernanceError):
    """Raised when a deterministic governance identity cannot be computed."""


class GovernanceCompositionError(GovernanceError):
    """Raised when composition of governance components fails."""


class GovernanceNotFoundError(GovernanceError):
    """Raised when a governance object is not found."""
