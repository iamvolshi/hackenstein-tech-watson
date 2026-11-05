"""ERIE Coordination Domain.

The Coordination Domain answers one question:

  "How do multiple engine capabilities relate while pursuing the same
   objective?"

Coordination organizes and synchronizes state — it never performs work, never
schedules work, and never invokes agents. A Coordination represents a shared
objective and groups multiple engine objects (members), each referencing a
Workflow, Plan, Execution, Strategy, Decision, or Assessment.

Coordination references the engine domains (workflow, execution, planning,
strategy, decision, assessment, memory, explanation, investigation) but owns
none of them. Dependencies are semantic — they never schedule execution.

Identity is deterministic: coordination_id = "coordination_" + sha256(
objective_id + "|" + schema_version)[:16]. No UUIDs, no timestamps, no runtime
state, no storage ids.

Coordination models relationships — it never controls them. It introduces no
orchestration, schedulers, queues, workers, agents, retries, LLMs, storage,
infrastructure, or application logic.

Architecture:
  - ``erie.coordination`` (this package) — engine domain implementation:
    immutable coordination models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.coordination.contracts import (
    CoordinationEngine,
    CoordinationIdentityProvider,
    CoordinationRepository,
    CoordinationValidator,
    canonical_coordination_id,
    create_coordination_for_objective,
    get_coordination,
    is_coordination_id,
    upsert_coordination,
)
from erie.coordination.exceptions import (
    CoordinationCompositionError,
    CoordinationError,
    CoordinationIdentityError,
    CoordinationNotFoundError,
    CoordinationStateError,
    CoordinationValidationError,
)
from erie.coordination.identity import (
    COORDINATION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    CoordinationIdentity,
    coordination_identity,
    normalize_objective_id,
)
from erie.coordination.lifecycle import (
    add_dependency,
    add_member,
    change_state,
    create_coordination,
    create_identity,
    derive_summary,
    update_member,
    validate,
)
from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationDependencyKind,
    CoordinationGroup,
    CoordinationMember,
    CoordinationMemberKind,
    CoordinationObjective,
    CoordinationObjectiveKind,
    CoordinationRole,
    CoordinationState,
    CoordinationSummary,
)
from erie.coordination.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    compute_summary,
    is_valid_state_transition,
    validate_coordination,
    validate_coordination_dependency,
    validate_coordination_group,
    validate_coordination_identity,
    validate_coordination_member,
    validate_coordination_objective,
    validate_coordination_summary,
    validate_state_transition,
)

__all__ = [
    # Identity
    "COORDINATION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "CoordinationIdentity",
    "canonical_coordination_id",
    "coordination_identity",
    "normalize_objective_id",
    "is_coordination_id",
    # Models
    "Coordination",
    "CoordinationGroup",
    "CoordinationMember",
    "CoordinationMemberKind",
    "CoordinationDependency",
    "CoordinationDependencyKind",
    "CoordinationObjective",
    "CoordinationObjectiveKind",
    "CoordinationRole",
    "CoordinationState",
    "CoordinationSummary",
    # Lifecycle
    "create_coordination",
    "create_identity",
    "add_member",
    "add_dependency",
    "change_state",
    "update_member",
    "derive_summary",
    "validate",
    # Validation
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "validate_coordination",
    "validate_coordination_identity",
    "validate_coordination_objective",
    "validate_coordination_member",
    "validate_coordination_dependency",
    "validate_coordination_group",
    "validate_coordination_summary",
    "validate_state_transition",
    "is_valid_state_transition",
    "compute_summary",
    # Contracts
    "CoordinationEngine",
    "CoordinationRepository",
    "CoordinationValidator",
    "CoordinationIdentityProvider",
    "create_coordination_for_objective",
    "get_coordination",
    "upsert_coordination",
    # Exceptions
    "CoordinationError",
    "CoordinationValidationError",
    "CoordinationIdentityError",
    "CoordinationCompositionError",
    "CoordinationStateError",
    "CoordinationNotFoundError",
]
