"""Decision-domain exception hierarchy.

Every exception chains to :class:`DecisionError` so callers can catch the
whole domain with one ``except DecisionError``.
"""

from __future__ import annotations


class DecisionError(Exception):
    """Base exception for all decision-domain errors."""


class DecisionValidationError(DecisionError):
    """Raised when a decision object violated an engine invariant."""


class DecisionIdentityError(DecisionError):
    """Raised when a deterministic decision identity cannot be computed."""


class DecisionCompositionError(DecisionError):
    """Raised when composition of decision components fails."""


class DecisionNotFoundError(DecisionError):
    """Raised when a decision is not found."""
