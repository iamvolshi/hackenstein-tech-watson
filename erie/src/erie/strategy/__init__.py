"""ERIE Strategy Domain.

The Strategy Domain answers one question:

  "Given multiple valid plans, which plan should the engine prefer?"

Strategy evaluates, compares, and selects — it never builds plans and never
executes them. Each candidate references one Plan plus optional Workflow,
Assessment, and Reasoning objects. Strategy composes the engine domains; it
never duplicates them.

Identity is deterministic: strategy_id = "strategy_" + sha256(investigation_id
+ "|" + schema_version)[:16]. Candidate ids are derived from plan ids. No
UUIDs, no timestamps, no runtime state, no storage ids.

Strategy chooses — it never acts. It introduces no orchestration, scheduling,
execution, queues, workers, retries, LLMs, storage, infrastructure, or
application logic.

Architecture:
  - ``erie.strategy`` (this package) — engine domain implementation:
    immutable strategy models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.strategy.contracts import (
    StrategyEngine,
    StrategyIdentityProvider,
    StrategyRepository,
    StrategyValidator,
    canonical_strategy_id,
    get_strategy,
    is_strategy_id,
    select_strategy_for_investigation,
    upsert_strategy,
)
from erie.strategy.exceptions import (
    StrategyCompositionError,
    StrategyError,
    StrategyIdentityError,
    StrategyNotFoundError,
    StrategySelectionError,
    StrategyValidationError,
)
from erie.strategy.identity import (
    CANDIDATE_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    STRATEGY_PREFIX,
    StrategyIdentity,
    canonical_candidate_id,
    normalize_investigation_id,
    normalize_plan_id,
    strategy_identity,
)
from erie.strategy.lifecycle import (
    create_identity,
    derive_summary,
    evaluate_candidate,
    evaluate_candidates,
    rank_candidates,
    select_strategy,
    validate,
)
from erie.strategy.models import (
    Strategy,
    StrategyCandidate,
    StrategyDecision,
    StrategyEvaluation,
    StrategyRankEntry,
    StrategyRanking,
    StrategyScore,
    StrategyScoreDimension,
    StrategySummary,
)
from erie.strategy.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_strategy,
    validate_strategy_candidate,
    validate_strategy_decision,
    validate_strategy_evaluation,
    validate_strategy_identity,
    validate_strategy_ranking,
    validate_strategy_score,
    validate_strategy_summary,
)

__all__ = [
    # Identity
    "STRATEGY_PREFIX",
    "CANDIDATE_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "StrategyIdentity",
    "canonical_strategy_id",
    "canonical_candidate_id",
    "strategy_identity",
    "normalize_investigation_id",
    "normalize_plan_id",
    "is_strategy_id",
    # Models
    "Strategy",
    "StrategyCandidate",
    "StrategyEvaluation",
    "StrategyDecision",
    "StrategyScore",
    "StrategyScoreDimension",
    "StrategyRanking",
    "StrategyRankEntry",
    "StrategySummary",
    # Lifecycle
    "select_strategy",
    "evaluate_candidates",
    "evaluate_candidate",
    "rank_candidates",
    "derive_summary",
    "create_identity",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_strategy",
    "validate_strategy_identity",
    "validate_strategy_candidate",
    "validate_strategy_evaluation",
    "validate_strategy_score",
    "validate_strategy_ranking",
    "validate_strategy_decision",
    "validate_strategy_summary",
    "compute_summary",
    # Contracts
    "StrategyEngine",
    "StrategyRepository",
    "StrategyValidator",
    "StrategyIdentityProvider",
    "select_strategy_for_investigation",
    "get_strategy",
    "upsert_strategy",
    # Exceptions
    "StrategyError",
    "StrategyValidationError",
    "StrategyIdentityError",
    "StrategyCompositionError",
    "StrategySelectionError",
    "StrategyNotFoundError",
]
