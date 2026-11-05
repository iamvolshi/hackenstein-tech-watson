"""ERIE Policy Domain.

The Policy Domain defines the evaluation rules for all engine domains (claims,
evidence, entities, relationships, canon, investigation). It is the canonical
entry point for every ERIE-powered application.

The Policy engine is the deterministic rules layer: policies, thresholds, and
rules are evaluated against targets to produce deterministic decisions. It never
mutates the underlying semantic domains.

Identity is deterministic (sha256-derived from the normalized policy/set id +
schema version; no UUIDs, no creation timestamps, no storage ids).

The Policy Domain is not responsible for ingestion, orchestration, retrieval,
search, storage, or infrastructure.
"""

from __future__ import annotations

from erie.policy.contracts import (
    PolicyEngine,
    PolicyIdentityProvider,
    PolicyRepository,
    PolicyValidator,
    get_policy,
    upsert_policy,
)
from erie.policy.exceptions import (
    PolicyCompositionError,
    PolicyError,
    PolicyEvaluationError,
    PolicyIdentityError,
    PolicyNotFoundError,
    PolicyThresholdError,
    PolicyValidationError,
)
from erie.policy.identity import (
    canonical_policy_id,
    canonical_set_id,
    is_policy_id,
    is_set_id,
    normalize_policy_id,
    policy_identity,
    set_identity,
)
from erie.policy.lifecycle import (
    add_rule,
    add_threshold,
    apply_threshold,
    combine_policies,
    create_identity,
    create_policy,
    create_policy_rule,
    create_policy_set,
    create_threshold,
    evaluate_policy,
    evaluate_policy_set,
    evaluate_rule,
    validate,
)
from erie.policy.models import (
    Policy,
    PolicyArea,
    PolicyDecision,
    PolicyDecisionResult,
    PolicyResult,
    PolicyRule,
    PolicySet,
    PolicyThreshold,
    ThresholdOperator,
)
from erie.policy.validation import (
    ValidationIssue,
    ValidationResult,
    validate_policy,
    validate_policy_decision_result,
    validate_policy_result,
    validate_policy_rule,
    validate_policy_set,
    validate_policy_threshold,
)

__all__ = [
    # Identity
    "canonical_policy_id",
    "canonical_set_id",
    "normalize_policy_id",
    "policy_identity",
    "set_identity",
    "is_policy_id",
    "is_set_id",
    # Models
    "Policy",
    "PolicySet",
    "PolicyRule",
    "PolicyThreshold",
    "PolicyDecision",
    "PolicyDecisionResult",
    "PolicyResult",
    "PolicyArea",
    "ThresholdOperator",
    # Lifecycle
    "create_policy",
    "create_policy_set",
    "create_policy_rule",
    "create_threshold",
    "create_identity",
    "evaluate_policy",
    "evaluate_policy_set",
    "evaluate_rule",
    "apply_threshold",
    "add_rule",
    "add_threshold",
    "combine_policies",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_policy",
    "validate_policy_set",
    "validate_policy_rule",
    "validate_policy_threshold",
    "validate_policy_decision_result",
    "validate_policy_result",
    # Contracts
    "PolicyEngine",
    "PolicyRepository",
    "PolicyValidator",
    "PolicyIdentityProvider",
    "get_policy",
    "upsert_policy",
    # Exceptions
    "PolicyError",
    "PolicyValidationError",
    "PolicyIdentityError",
    "PolicyEvaluationError",
    "PolicyCompositionError",
    "PolicyThresholdError",
    "PolicyNotFoundError",
]
