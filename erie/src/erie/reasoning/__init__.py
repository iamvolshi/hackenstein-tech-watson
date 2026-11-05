"""ERIE Reasoning Domain.

The Reasoning Domain is the engine's deterministic analysis layer. It
evaluates Investigations and produces explainable conclusions, identifies
conflicts and gaps, and derives recommendations — without ever mutating the
underlying engine domains (claims, evidence, entities, relationships, canon).

Identity is deterministic: reasoning_id = "reasoning_" + sha256(canonical_inv_id + schema_version)[:16].
No UUIDs, no execution timestamps, no runtime state, no storage ids.

Architecture:
  - ``erie.reasoning`` (this package) — engine domain implementation:
    immutable reasoning models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.reasoning.contracts import (
    ReasoningEngine,
    ReasoningIdentityProvider,
    ReasoningValidator,
    evaluate_investigation,
    is_reasoning_id,
)
from erie.reasoning.exceptions import (
    ReasoningCompositionError,
    ReasoningConfidenceError,
    ReasoningError,
    ReasoningEvaluationError,
    ReasoningIdentityError,
    ReasoningValidationError,
)
from erie.reasoning.identity import (
    IDENTITY_HASH_LENGTH,
    REASONING_PREFIX,
    SCHEMA_VERSION,
    canonical_reasoning_id,
    normalize_investigation_canonical_id,
    reasoning_identity,
)
from erie.reasoning.lifecycle import (
    add_conclusion,
    add_conflict,
    add_finding,
    add_gap,
    add_recommendation,
    calculate_confidence,
    create_identity,
    derive_conflicts,
    derive_findings,
    derive_gaps,
    derive_recommendations,
    evaluate,
    update_overall_confidence,
    validate,
)
from erie.reasoning.models import (
    ConflictKind,
    FindingCategory,
    GapKind,
    ReasoningConclusion,
    ReasoningConfidence,
    ReasoningConflict,
    ReasoningExplanation,
    ReasoningFinding,
    ReasoningGap,
    ReasoningRecommendation,
    ReasoningResult,
    RecommendationKind,
)
from erie.reasoning.validation import (
    ValidationIssue,
    ValidationResult,
    validate_investigation_input,
    validate_reasoning_conclusion,
    validate_reasoning_confidence,
    validate_reasoning_conflict,
    validate_reasoning_finding,
    validate_reasoning_gap,
    validate_reasoning_recommendation,
    validate_reasoning_result,
)

__all__ = [
    # Identity
    "IDENTITY_HASH_LENGTH",
    "REASONING_PREFIX",
    "SCHEMA_VERSION",
    "canonical_reasoning_id",
    "reasoning_identity",
    "normalize_investigation_canonical_id",
    "is_reasoning_id",
    # Models
    "ReasoningResult",
    "ReasoningConclusion",
    "ReasoningFinding",
    "ReasoningConflict",
    "ReasoningGap",
    "ReasoningRecommendation",
    "ReasoningConfidence",
    "ReasoningExplanation",
    "FindingCategory",
    "ConflictKind",
    "GapKind",
    "RecommendationKind",
    # Lifecycle
    "evaluate",
    "create_identity",
    "calculate_confidence",
    "add_conclusion",
    "add_finding",
    "add_conflict",
    "add_gap",
    "add_recommendation",
    "update_overall_confidence",
    "derive_findings",
    "derive_conflicts",
    "derive_gaps",
    "derive_recommendations",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_reasoning_result",
    "validate_reasoning_finding",
    "validate_reasoning_conflict",
    "validate_reasoning_confidence",
    "validate_reasoning_conclusion",
    "validate_reasoning_gap",
    "validate_reasoning_recommendation",
    "validate_investigation_input",
    # Contracts
    "ReasoningEngine",
    "ReasoningValidator",
    "ReasoningIdentityProvider",
    "evaluate_investigation",
    # Exceptions
    "ReasoningError",
    "ReasoningValidationError",
    "ReasoningIdentityError",
    "ReasoningEvaluationError",
    "ReasoningCompositionError",
    "ReasoningConfidenceError",
]
