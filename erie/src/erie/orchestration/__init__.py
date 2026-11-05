"""ERIE Orchestration Domain.

The Orchestration Domain models the semantic coordination of runtime
participants toward a shared outcome. An Orchestration answers one question:

  How are runtime participants semantically coordinated toward a shared outcome?

Orchestration coordinates. It never executes, never schedules, never invokes
agents, and never delivers messages — it models orchestration only. An
Orchestration references a Runtime, a Session, a Workflow, and participating
Agents and Specialists. Orchestration owns references only.

Orchestrations reference the runtime and engine domains (runtime, agent,
specialist, delegation, messaging, workflow, session, objective) but own none
of them.

Identity is deterministic: orchestration_id = "orchestration_" + sha256(
runtime_id + "|" + workflow_id + "|" + schema_version)[:16]. No UUIDs, no
timestamps, no runtime state, no randomness.

Orchestrations consume the Runtime. They do not redefine it. The Orchestration
layer introduces no schedulers, execution engines, queues, workers, thread
pools, HTTP, RPC, provider APIs, LLMs, networking, or storage.

Architecture:
  - ``erie.orchestration`` (this package) — Orchestration Domain implementation:
    immutable orchestration models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.orchestration.contracts import (
    OrchestrationIdentityProvider,
    OrchestrationRegistry,
    OrchestrationRepository,
    OrchestrationValidator,
    canonical_orchestration_id,
    create_orchestration_for_workflow,
    get_orchestration,
    is_orchestration_id,
    upsert_orchestration,
)
from erie.orchestration.exceptions import (
    OrchestrationCompositionError,
    OrchestrationError,
    OrchestrationIdentityError,
    OrchestrationNotFoundError,
    OrchestrationValidationError,
)
from erie.orchestration.identity import (
    IDENTITY_HASH_LENGTH,
    ORCHESTRATION_PREFIX,
    RUNTIME_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    SESSION_PREFIX,
    WORKFLOW_PREFIX,
    OrchestrationIdentity,
    is_runtime_id,
    is_session_id,
    is_workflow_id,
    normalize_runtime_id,
    orchestration_identity,
)
from erie.orchestration.lifecycle import (
    add_participant,
    add_stage,
    change_state,
    create_identity,
    create_orchestration,
    derive_summary,
    transition,
    validate,
)
from erie.orchestration.models import (
    Orchestration,
    OrchestrationParticipant,
    OrchestrationParticipantState,
    OrchestrationPolicy,
    OrchestrationResponsibility,
    OrchestrationResponsibilityKind,
    OrchestrationStage,
    OrchestrationStageKind,
    OrchestrationState,
    OrchestrationSummary,
    OrchestrationTransition,
)
from erie.orchestration.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_orchestration,
    validate_orchestration_identity,
    validate_orchestration_participant,
    validate_orchestration_policy,
    validate_orchestration_stage,
    validate_orchestration_state,
    validate_orchestration_summary,
    validate_orchestration_transition,
)

__all__ = [
    # Identity
    "ORCHESTRATION_PREFIX",
    "RUNTIME_PREFIX",
    "WORKFLOW_PREFIX",
    "SESSION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "OrchestrationIdentity",
    "canonical_orchestration_id",
    "orchestration_identity",
    "normalize_runtime_id",
    "is_runtime_id",
    "is_workflow_id",
    "is_session_id",
    "is_orchestration_id",
    # Models
    "Orchestration",
    "OrchestrationStage",
    "OrchestrationStageKind",
    "OrchestrationParticipant",
    "OrchestrationParticipantState",
    "OrchestrationResponsibility",
    "OrchestrationResponsibilityKind",
    "OrchestrationTransition",
    "OrchestrationPolicy",
    "OrchestrationState",
    "OrchestrationSummary",
    # Lifecycle
    "create_orchestration",
    "create_identity",
    "add_participant",
    "add_stage",
    "transition",
    "change_state",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_orchestration",
    "validate_orchestration_identity",
    "validate_orchestration_participant",
    "validate_orchestration_stage",
    "validate_orchestration_transition",
    "validate_orchestration_policy",
    "validate_orchestration_state",
    "validate_orchestration_summary",
    "compute_summary",
    # Contracts
    "OrchestrationRegistry",
    "OrchestrationRepository",
    "OrchestrationValidator",
    "OrchestrationIdentityProvider",
    "create_orchestration_for_workflow",
    "get_orchestration",
    "upsert_orchestration",
    # Exceptions
    "OrchestrationError",
    "OrchestrationValidationError",
    "OrchestrationIdentityError",
    "OrchestrationCompositionError",
    "OrchestrationNotFoundError",
]
