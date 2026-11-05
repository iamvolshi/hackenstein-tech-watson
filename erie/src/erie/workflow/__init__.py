"""ERIE Workflow Domain.

The Workflow Domain composes Planning and Execution into a complete lifecycle.
A Workflow owns one Plan, zero or one Execution, a current phase, a current
state, immutable history, and derived progress. It owns no work — only state.

Workflow represents work in progress. It never performs work, never schedules
execution, and never invokes agents. Workflow composes the engine domains; it
never duplicates them.

Identity is deterministic: workflow_id = "workflow_" + sha256(plan_id + "|" +
schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no storage
ids. The engine never generates timestamps — all history markers are
caller-supplied.

Workflow introduces no queues, schedulers, workers, orchestration, agents,
retries, LLMs, storage, infrastructure, or application logic.

Architecture:
  - ``erie.workflow`` (this package) — engine domain implementation:
    immutable workflow models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.workflow.contracts import (
    WorkflowEngine,
    WorkflowIdentityProvider,
    WorkflowRepository,
    WorkflowValidator,
    canonical_workflow_id,
    create_workflow_for_plan,
    get_workflow,
    is_workflow_id,
    upsert_workflow,
)
from erie.workflow.exceptions import (
    WorkflowCompositionError,
    WorkflowError,
    WorkflowIdentityError,
    WorkflowNotFoundError,
    WorkflowStateError,
    WorkflowValidationError,
)
from erie.workflow.identity import (
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    WORKFLOW_PREFIX,
    WorkflowIdentity,
    normalize_plan_id,
    workflow_identity,
)
from erie.workflow.lifecycle import (
    advance_phase,
    attach_execution,
    create_identity,
    create_workflow,
    derive_progress,
    derive_summary,
    reflect_execution,
    validate,
)
from erie.workflow.models import (
    Workflow,
    WorkflowHistory,
    WorkflowPhase,
    WorkflowProgress,
    WorkflowState,
    WorkflowSummary,
)
from erie.workflow.validation import (
    PHASE_TRANSITIONS,
    STATE_TO_PHASE,
    ValidationIssue,
    ValidationResult,
    compute_progress,
    compute_summary,
    is_valid_phase_transition,
    validate_phase_transition,
    validate_workflow,
    validate_workflow_history,
    validate_workflow_identity,
    validate_workflow_progress,
    validate_workflow_summary,
)

__all__ = [
    # Identity
    "WORKFLOW_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "WorkflowIdentity",
    "canonical_workflow_id",
    "workflow_identity",
    "normalize_plan_id",
    "is_workflow_id",
    # Models
    "Workflow",
    "WorkflowPhase",
    "WorkflowState",
    "WorkflowHistory",
    "WorkflowProgress",
    "WorkflowSummary",
    # Lifecycle
    "create_workflow",
    "create_identity",
    "attach_execution",
    "advance_phase",
    "reflect_execution",
    "derive_progress",
    "derive_summary",
    "validate",
    # Validation
    "PHASE_TRANSITIONS",
    "STATE_TO_PHASE",
    "ValidationIssue",
    "ValidationResult",
    "validate_workflow",
    "validate_workflow_identity",
    "validate_workflow_history",
    "validate_workflow_progress",
    "validate_workflow_summary",
    "validate_phase_transition",
    "is_valid_phase_transition",
    "compute_progress",
    "compute_summary",
    # Contracts
    "WorkflowEngine",
    "WorkflowRepository",
    "WorkflowValidator",
    "WorkflowIdentityProvider",
    "create_workflow_for_plan",
    "get_workflow",
    "upsert_workflow",
    # Exceptions
    "WorkflowError",
    "WorkflowValidationError",
    "WorkflowIdentityError",
    "WorkflowCompositionError",
    "WorkflowStateError",
    "WorkflowNotFoundError",
]
