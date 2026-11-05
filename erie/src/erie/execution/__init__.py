"""ERIE Execution Domain.

The Execution Domain answers one question:

  "Given a Plan, what is the current execution state?"

Execution records progress — it never performs work, never schedules work, and
never invokes agents. It is the canonical state layer between Planning and
future orchestration systems. Execution consumes Plans; it never owns them.

Identity is deterministic: execution_id = "execution_" + sha256(plan_id + "|" +
schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no storage
ids. The engine never generates timestamps — all marker values are
caller-supplied.

Execution is state, not behavior. It introduces no queues, schedulers,
workers, retries as behavior, LLMs, agents, orchestration, storage,
infrastructure, or application logic.

Architecture:
  - ``erie.execution`` (this package) — engine domain implementation:
    immutable execution models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.execution.contracts import (
    ExecutionEngine,
    ExecutionIdentityProvider,
    ExecutionRepository,
    ExecutionValidator,
    canonical_execution_id,
    create_execution_for_plan,
    get_execution,
    is_execution_id,
    upsert_execution,
)
from erie.execution.exceptions import (
    ExecutionCompositionError,
    ExecutionError,
    ExecutionIdentityError,
    ExecutionNotFoundError,
    ExecutionStateError,
    ExecutionValidationError,
)
from erie.execution.identity import (
    EXECUTION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    ExecutionIdentity,
    execution_identity,
    normalize_plan_id,
)
from erie.execution.lifecycle import (
    cancel_execution,
    complete_step,
    create_execution,
    create_identity,
    derive_result,
    derive_summary,
    fail_step,
    start_step,
    update_step,
    validate,
)
from erie.execution.models import (
    Execution,
    ExecutionOutcome,
    ExecutionResult,
    ExecutionState,
    ExecutionStep,
    ExecutionSummary,
)
from erie.execution.validation import (
    OUTCOMES_FOR_STATE,
    VALID_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_transition,
    validate_execution,
    validate_execution_identity,
    validate_execution_result,
    validate_execution_step,
    validate_execution_summary,
    validate_state_transition,
)

__all__ = [
    # Identity
    "EXECUTION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "ExecutionIdentity",
    "canonical_execution_id",
    "execution_identity",
    "normalize_plan_id",
    "is_execution_id",
    # Models
    "Execution",
    "ExecutionState",
    "ExecutionStep",
    "ExecutionOutcome",
    "ExecutionResult",
    "ExecutionSummary",
    # Lifecycle
    "create_execution",
    "create_identity",
    "update_step",
    "start_step",
    "complete_step",
    "fail_step",
    "cancel_execution",
    "derive_result",
    "derive_summary",
    "validate",
    # Validation
    "VALID_TRANSITIONS",
    "OUTCOMES_FOR_STATE",
    "ValidationIssue",
    "ValidationResult",
    "validate_execution",
    "validate_execution_identity",
    "validate_execution_step",
    "validate_execution_result",
    "validate_execution_summary",
    "validate_state_transition",
    "is_valid_transition",
    # Contracts
    "ExecutionEngine",
    "ExecutionRepository",
    "ExecutionValidator",
    "ExecutionIdentityProvider",
    "create_execution_for_plan",
    "get_execution",
    "upsert_execution",
    # Exceptions
    "ExecutionError",
    "ExecutionValidationError",
    "ExecutionIdentityError",
    "ExecutionCompositionError",
    "ExecutionStateError",
    "ExecutionNotFoundError",
]
