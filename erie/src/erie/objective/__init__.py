"""ERIE Objective Domain.

The Objective Domain answers one question:

  "What is the engine trying to accomplish?"

Objective represents purpose. Planning determines how, Execution performs work,
Workflow tracks progress, and Objective defines the desired outcome. An
Objective describes intent only — it never performs work and never schedules
work.

An Objective may reference an Investigation, Plan, Workflow, Assessment,
Strategy, or Decision. References only — never copies.

Objective references the engine domains (investigation, planning, workflow,
assessment, strategy, decision, context, memory) but owns none of them.

Identity is deterministic: objective_id = "objective_" + sha256(investigation_id
+ "|" + objective_kind + "|" + schema_version)[:16]. No UUIDs, no timestamps, no
runtime state, no storage ids.

Objectives define purpose. They introduce no task execution, scheduling,
orchestration, queues, agents, retries, UI, storage, Firestore, HTTP, or Cloud
Functions.

Architecture:
  - ``erie.objective`` (this package) — engine domain implementation:
    immutable objective models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.objective.contracts import (
    ObjectiveEngine,
    ObjectiveIdentityProvider,
    ObjectiveRepository,
    ObjectiveValidator,
    canonical_objective_id,
    create_objective_for_investigation,
    get_objective,
    is_objective_id,
    upsert_objective,
)
from erie.objective.exceptions import (
    ObjectiveCompositionError,
    ObjectiveError,
    ObjectiveIdentityError,
    ObjectiveNotFoundError,
    ObjectiveStateError,
    ObjectiveValidationError,
)
from erie.objective.identity import (
    IDENTITY_HASH_LENGTH,
    OBJECTIVE_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    ObjectiveIdentity,
    normalize_investigation_id,
    objective_identity,
)
from erie.objective.lifecycle import (
    add_dependency,
    add_reference,
    change_priority,
    change_state,
    create_identity,
    create_objective,
    derive_summary,
    link_decision,
    link_investigation,
    link_plan,
    link_workflow,
    validate,
)
from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveDependencyKind,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveReference,
    ObjectiveReferenceKind,
    ObjectiveState,
    ObjectiveSummary,
)
from erie.objective.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    compute_summary,
    is_valid_state_transition,
    validate_objective,
    validate_objective_dependency,
    validate_objective_identity,
    validate_objective_reference,
    validate_objective_summary,
    validate_state_transition,
)

__all__ = [
    # Identity
    "OBJECTIVE_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "ObjectiveIdentity",
    "canonical_objective_id",
    "objective_identity",
    "normalize_investigation_id",
    "is_objective_id",
    # Models
    "Objective",
    "ObjectiveKind",
    "ObjectiveState",
    "ObjectivePriority",
    "ObjectiveDependency",
    "ObjectiveDependencyKind",
    "ObjectiveReference",
    "ObjectiveReferenceKind",
    "ObjectiveSummary",
    # Lifecycle
    "create_objective",
    "create_identity",
    "link_plan",
    "link_workflow",
    "link_decision",
    "link_investigation",
    "add_reference",
    "add_dependency",
    "change_state",
    "change_priority",
    "derive_summary",
    "validate",
    # Validation
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "validate_objective",
    "validate_objective_identity",
    "validate_objective_reference",
    "validate_objective_dependency",
    "validate_objective_summary",
    "validate_state_transition",
    "is_valid_state_transition",
    "compute_summary",
    # Contracts
    "ObjectiveEngine",
    "ObjectiveRepository",
    "ObjectiveValidator",
    "ObjectiveIdentityProvider",
    "create_objective_for_investigation",
    "get_objective",
    "upsert_objective",
    # Exceptions
    "ObjectiveError",
    "ObjectiveValidationError",
    "ObjectiveIdentityError",
    "ObjectiveCompositionError",
    "ObjectiveStateError",
    "ObjectiveNotFoundError",
]
