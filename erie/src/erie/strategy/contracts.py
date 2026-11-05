"""Strategy-domain contracts.

Defines engine interfaces only — what the Strategy engine requires of any
analysis/storage backend. No implementations.

The Strategy engine is the engine's authoritative capability for deterministic
plan selection. It evaluates, ranks, and selects — it never builds or executes
plans.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.investigation.models import CanonicalInvestigation, Investigation
from erie.policy.models import PolicyResult
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyDecision,
    StrategyEvaluation,
    StrategyIdentity,
    StrategyRanking,
    StrategySummary,
)

__all__ = [
    "StrategyEngine",
    "StrategyRepository",
    "StrategyValidator",
    "StrategyIdentityProvider",
    "select_strategy_for_investigation",
    "get_strategy",
    "upsert_strategy",
    "is_strategy_id",
    "canonical_strategy_id",
    "StrategyIdentity",
]


def is_strategy_id(sid: str | None) -> bool:
    """True if ``sid`` looks like a strategy id (``strategy_`` prefix)."""
    return bool(sid) and isinstance(sid, str) and sid.startswith("strategy_")


def canonical_strategy_id(
    investigation_id: str,
    *,
    schema_version: int = 1,
) -> str:
    from erie.strategy.identity import canonical_strategy_id as _cid

    return _cid(investigation_id, schema_version=schema_version)


def select_strategy_for_investigation(
    engine: "StrategyEngine",
    investigation: Investigation | CanonicalInvestigation,
    candidates: tuple[StrategyCandidate, ...],
    *,
    policy_results: dict[str, PolicyResult] | None = None,
) -> Strategy:
    """Select a deterministic strategy from candidate plans."""
    return engine.select_strategy(
        investigation, candidates, policy_results=policy_results
    )


def get_strategy(
    repo: "StrategyRepository", strategy_id: str
) -> Strategy | None:
    """Fetch a strategy by its deterministic ``strategy_`` id."""
    if not is_strategy_id(strategy_id):
        from erie.strategy.exceptions import StrategyIdentityError

        raise StrategyIdentityError(
            f"{strategy_id!r} is not a valid canonical strategy id."
        )
    return repo.get_strategy(strategy_id)


def upsert_strategy(
    repo: "StrategyRepository", strategy: Strategy
) -> Strategy:
    """Upsert a strategy (idempotent by deterministic canonical id)."""
    return repo.upsert_strategy(strategy)


@runtime_checkable
class StrategyEngine(Protocol):
    """Analysis backend contract for the ERIE strategy layer.

    Implementations must be deterministic: identical inputs must produce
    identical Strategies (same strategy_id, ranking, and decision).
    """

    @abstractmethod
    def select_strategy(
        self,
        investigation: Investigation | CanonicalInvestigation,
        candidates: tuple[StrategyCandidate, ...],
        *,
        policy_results: dict[str, PolicyResult] | None = None,
    ) -> Strategy:
        """Evaluate, rank, and select a deterministic strategy."""

    @abstractmethod
    def evaluate_candidates(
        self,
        candidates: tuple[StrategyCandidate, ...],
        *,
        policy_results: dict[str, PolicyResult] | None = None,
    ) -> tuple[StrategyEvaluation, ...]:
        """Evaluate every candidate independently."""

    @abstractmethod
    def rank_candidates(
        self, evaluations: tuple[StrategyEvaluation, ...]
    ) -> StrategyRanking:
        """Rank candidates deterministically by overall score."""

    @abstractmethod
    def derive_summary(self, strategy: Strategy) -> StrategySummary:
        """Derive the immutable strategy summary."""


@runtime_checkable
class StrategyRepository(Protocol):
    """Storage contract the Strategy engine requires of any backend.

    All reads are by deterministic strategy id.
    """

    @abstractmethod
    def get_strategy(self, strategy_id: str) -> Strategy | None:
        """Return the strategy with ``strategy_`` id, or None."""

    @abstractmethod
    def upsert_strategy(self, strategy: Strategy) -> Strategy:
        """Insert or replace ``strategy`` (idempotent by strategy id)."""

    @abstractmethod
    def get_strategy_by_investigation(
        self, investigation_id: str
    ) -> Strategy | None:
        """Return the strategy for an investigation id, or None."""


@runtime_checkable
class StrategyValidator(Protocol):
    """Validation contract for strategy objects."""

    @abstractmethod
    def validate_strategy(self, strategy: Strategy) -> bool:
        """Return True if the strategy passes engine validation."""

    @abstractmethod
    def validate_decision(self, decision: StrategyDecision) -> bool:
        """Return True if the decision is internally consistent."""


@runtime_checkable
class StrategyIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for strategies."""

    @abstractmethod
    def canonical_strategy_id(
        self, investigation_id: str, *, schema_version: int = 1
    ) -> str:
        """Return the deterministic strategy id from investigation id."""
