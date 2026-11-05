"""ERIE Runtime Foundation.

The Runtime Domain answers one question:

  "How is the semantic engine executed?"

The Runtime coordinates engine execution. It consumes the frozen ERIE Engine
v1.0 and never changes engine meaning. The Runtime is not part of the semantic
engine — it composes it. A Runtime represents one active execution environment
referencing a Session, Context, Workflow, Strategy, and Objective.

Identity is deterministic: runtime_id = "runtime_" + sha256(session_id + "|" +
schema_version)[:16]. No UUIDs, no timestamps, no runtime state, no
runtime-generated randomness.

The Runtime composes the engine. It never extends or alters engine semantics.
It introduces no agents, specialists, orchestration, delegation, messaging,
HTTP, storage, queues, workers, or cloud infrastructure — those belong to later
Runtime milestones.

Architecture:
  - ``erie.runtime`` (this package) — Runtime Foundation implementation:
    immutable runtime models, deterministic identity, validation,
    lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.runtime.contracts import (
    RuntimeEngine,
    RuntimeIdentityProvider,
    RuntimeRepository,
    RuntimeValidator,
    canonical_runtime_id,
    create_runtime_for_session,
    get_runtime,
    is_runtime_id,
    upsert_runtime,
)
from erie.runtime.exceptions import (
    RuntimeCompositionError,
    RuntimeError,
    RuntimeIdentityError,
    RuntimeNotFoundError,
    RuntimeStateError,
    RuntimeValidationError,
)
from erie.runtime.identity import (
    IDENTITY_HASH_LENGTH,
    RUNTIME_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    RuntimeIdentity,
    normalize_session_id,
    runtime_identity,
)
from erie.runtime.lifecycle import (
    attach_context,
    attach_objective,
    attach_session,
    attach_strategy,
    attach_workflow,
    change_state,
    create_execution,
    create_identity,
    create_runtime,
    create_snapshot,
    derive_summary,
    validate,
)
from erie.runtime.models import (
    Runtime,
    RuntimeContext,
    RuntimeExecution,
    RuntimeSnapshot,
    RuntimeState,
    RuntimeSummary,
)
from erie.runtime.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    compute_summary,
    is_valid_state_transition,
    validate_runtime,
    validate_runtime_context,
    validate_runtime_execution,
    validate_runtime_identity,
    validate_runtime_snapshot,
    validate_runtime_summary,
    validate_state_transition,
)

__all__ = [
    # Identity
    "RUNTIME_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "RuntimeIdentity",
    "canonical_runtime_id",
    "runtime_identity",
    "normalize_session_id",
    "is_runtime_id",
    # Models
    "Runtime",
    "RuntimeState",
    "RuntimeContext",
    "RuntimeExecution",
    "RuntimeSnapshot",
    "RuntimeSummary",
    # Lifecycle
    "create_runtime",
    "create_identity",
    "attach_session",
    "attach_context",
    "attach_workflow",
    "attach_strategy",
    "attach_objective",
    "create_execution",
    "change_state",
    "create_snapshot",
    "derive_summary",
    "validate",
    # Validation
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "validate_runtime",
    "validate_runtime_identity",
    "validate_runtime_context",
    "validate_runtime_execution",
    "validate_runtime_snapshot",
    "validate_runtime_summary",
    "validate_state_transition",
    "is_valid_state_transition",
    "compute_summary",
    # Contracts
    "RuntimeEngine",
    "RuntimeRepository",
    "RuntimeValidator",
    "RuntimeIdentityProvider",
    "create_runtime_for_session",
    "get_runtime",
    "upsert_runtime",
    # Exceptions
    "RuntimeError",
    "RuntimeValidationError",
    "RuntimeIdentityError",
    "RuntimeCompositionError",
    "RuntimeStateError",
    "RuntimeNotFoundError",
]
