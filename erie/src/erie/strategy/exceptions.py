"""Strategy-domain exception hierarchy.

Every exception chains to :class:`StrategyError` so callers can catch the
whole domain with one ``except StrategyError``.
"""

from __future__ import annotations


class StrategyError(Exception):
    """Base exception for all strategy-domain errors."""


class StrategyValidationError(StrategyError):
    """Raised when a strategy object violated an engine invariant."""


class StrategyIdentityError(StrategyError):
    """Raised when a deterministic strategy identity cannot be computed."""


class StrategyCompositionError(StrategyError):
    """Raised when composition of strategy candidates fails."""


class StrategySelectionError(StrategyError):
    """Raised when a strategy cannot be selected deterministically."""


class StrategyNotFoundError(StrategyError):
    """Raised when a strategy is not found."""
