"""ERIE Planning Domain.

The Planning Domain answers one question:

  "Given the current Investigation, Reasoning, Policy, and Assessment, what
   deterministic plan should the engine produce?"

Planning consumes the engine domains (investigation, reasoning, policy,
assessment, claims, evidence, entities, relationships, canon) and produces an
ordered, immutable plan of objectives and steps. It never executes them and
never owns the domains it consumes.

Identity is deterministic: plan_id = "plan_" + sha256(
investigation_canonical_id + "|" + schema_version)[:16]. No UUIDs, no
timestamps, no runtime state, no storage ids.

Planning creates plans only. It introduces no execution, orchestration,
queues, schedulers, retries, LLMs, storage, infrastructure, or application
logic.

Architecture:
  - ``erie.planning`` (this package) — engine domain implementation:
    immutable planning models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.planning.contracts import (
    PlanIdentityProvider,
    PlanningEngine,
    PlanRepository,
    PlanValidator,
    build_plan_for_investigation,
    canonical_plan_id,
    get_plan,
    is_plan_id,
    upsert_plan,
)
from erie.planning.exceptions import (
    PlanningCompositionError,
    PlanningDependencyError,
    PlanningError,
    PlanningIdentityError,
    PlanningOrderError,
    PlanningValidationError,
)
from erie.planning.identity import (
    IDENTITY_HASH_LENGTH,
    PLAN_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    PlanIdentity,
    normalize_investigation_canonical_id,
    plan_identity,
)
from erie.planning.lifecycle import (
    add_step,
    build_plan,
    create_identity,
    order_steps,
    plan_result,
    prioritize,
    validate,
)
from erie.planning.models import (
    Plan,
    PlanConstraint,
    PlanConstraintKind,
    PlanDependency,
    PlanDependencyKind,
    PlanObjective,
    PlanObjectiveKind,
    PlanPriority,
    PlanResult,
    PlanStep,
    PlanSummary,
)
from erie.planning.validation import (
    ValidationIssue,
    ValidationResult,
    validate_dependencies,
    validate_plan,
    validate_plan_constraint,
    validate_plan_dependency,
    validate_plan_identity,
    validate_plan_objective,
    validate_plan_step,
    validate_plan_summary,
)

__all__ = [
    # Identity
    "IDENTITY_HASH_LENGTH",
    "PLAN_PREFIX",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "PlanIdentity",
    "canonical_plan_id",
    "plan_identity",
    "normalize_investigation_canonical_id",
    "is_plan_id",
    # Models
    "Plan",
    "PlanStep",
    "PlanObjective",
    "PlanObjectiveKind",
    "PlanDependency",
    "PlanDependencyKind",
    "PlanConstraint",
    "PlanConstraintKind",
    "PlanPriority",
    "PlanSummary",
    "PlanResult",
    # Lifecycle
    "build_plan",
    "add_step",
    "order_steps",
    "prioritize",
    "create_identity",
    "plan_result",
    "validate_dependencies",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_plan",
    "validate_plan_identity",
    "validate_plan_objective",
    "validate_plan_step",
    "validate_plan_dependency",
    "validate_plan_constraint",
    "validate_plan_summary",
    "validate_dependencies",
    # Contracts
    "PlanningEngine",
    "PlanRepository",
    "PlanValidator",
    "PlanIdentityProvider",
    "build_plan_for_investigation",
    "get_plan",
    "upsert_plan",
    # Exceptions
    "PlanningError",
    "PlanningValidationError",
    "PlanningIdentityError",
    "PlanningCompositionError",
    "PlanningOrderError",
    "PlanningDependencyError",
]
