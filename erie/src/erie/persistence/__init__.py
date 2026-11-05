"""ERIE Runtime Persistence Domain.

The Persistence Domain models how runtime state is semantically preserved
across runtime lifecycles. Persistence answers one question:

  How is runtime state semantically preserved across runtime lifecycles?

Persistence models preservation semantics. It never performs persistence,
never writes storage, never reads storage, and never serializes data. A
Persistence aggregate references a Runtime, a Session, and a Context.
Persistence owns references only.

Persistences reference the runtime and engine domains (runtime, session,
context, workflow, orchestration, messaging, governance) but own none of them.

Identity is deterministic:
  persistence_id = "persistence_" + sha256(runtime_id + "|" + schema_version)[:16]
  snapshot_id    = "snapshot_" + sha256(runtime_snapshot_id)[:16]
  checkpoint_id  = "checkpoint_" + sha256(snapshot_id)[:16]
No UUIDs, no timestamps, no runtime state, no randomness.

Persistences consume the Runtime. They do not redefine it. The Persistence
layer introduces no databases, filesystems, Firestore, Firebase, SQL, Redis,
S3, object storage, serialization, deserialization, checkpoint files, backups,
networking, or HTTP.

Architecture:
  - ``erie.persistence`` (this package) — Runtime Persistence Domain
    implementation: immutable persistence models, deterministic identity,
    validation, lifecycle operations, and abstract ports.
"""

from __future__ import annotations

from erie.persistence.contracts import (
    PersistenceIdentityProvider,
    PersistenceRegistry,
    PersistenceRepository,
    PersistenceValidator,
    canonical_persistence_id,
    create_persistence_for_runtime,
    get_persistence,
    is_persistence_id,
    upsert_persistence,
)
from erie.persistence.exceptions import (
    PersistenceCompositionError,
    PersistenceError,
    PersistenceIdentityError,
    PersistenceNotFoundError,
    PersistenceValidationError,
)
from erie.persistence.identity import (
    CHECKPOINT_PREFIX,
    CONTEXT_PREFIX,
    IDENTITY_HASH_LENGTH,
    ORCHESTRATION_PREFIX,
    PERSISTENCE_PREFIX,
    RECOVERY_PREFIX,
    RUNTIME_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    SESSION_PREFIX,
    SNAPSHOT_PREFIX,
    WORKFLOW_PREFIX,
    PersistenceIdentity,
    canonical_checkpoint_id,
    canonical_recovery_id,
    canonical_snapshot_id,
    is_checkpoint_id,
    is_context_id,
    is_orchestration_id,
    is_runtime_id,
    is_session_id,
    is_snapshot_id,
    is_workflow_id,
    normalize_runtime_id,
    persistence_identity,
)
from erie.persistence.lifecycle import (
    add_snapshot,
    change_retention,
    create_checkpoint,
    create_identity,
    create_persistence,
    derive_summary,
    record_recovery,
    validate,
)
from erie.persistence.models import (
    Persistence,
    PersistenceCheckpoint,
    PersistenceRecovery,
    PersistenceRecoveryKind,
    PersistenceRetention,
    PersistenceSnapshot,
    PersistenceSummary,
)
from erie.persistence.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_persistence,
    validate_persistence_checkpoint,
    validate_persistence_identity,
    validate_persistence_recovery,
    validate_persistence_retention,
    validate_persistence_snapshot,
    validate_persistence_summary,
)

__all__ = [
    # Identity
    "PERSISTENCE_PREFIX",
    "SNAPSHOT_PREFIX",
    "CHECKPOINT_PREFIX",
    "RECOVERY_PREFIX",
    "RUNTIME_PREFIX",
    "SESSION_PREFIX",
    "CONTEXT_PREFIX",
    "ORCHESTRATION_PREFIX",
    "WORKFLOW_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "PersistenceIdentity",
    "canonical_persistence_id",
    "canonical_snapshot_id",
    "canonical_checkpoint_id",
    "canonical_recovery_id",
    "persistence_identity",
    "is_persistence_id",
    "is_snapshot_id",
    "is_checkpoint_id",
    "is_recovery_id",
    "is_runtime_id",
    "is_session_id",
    "is_context_id",
    "is_orchestration_id",
    "is_workflow_id",
    "normalize_runtime_id",
    # Models
    "Persistence",
    "PersistenceSnapshot",
    "PersistenceCheckpoint",
    "PersistenceRecovery",
    "PersistenceRecoveryKind",
    "PersistenceRetention",
    "PersistenceSummary",
    # Lifecycle
    "create_persistence",
    "create_identity",
    "add_snapshot",
    "create_checkpoint",
    "record_recovery",
    "change_retention",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_persistence",
    "validate_persistence_identity",
    "validate_persistence_snapshot",
    "validate_persistence_checkpoint",
    "validate_persistence_recovery",
    "validate_persistence_retention",
    "validate_persistence_summary",
    "compute_summary",
    # Contracts
    "PersistenceRegistry",
    "PersistenceRepository",
    "PersistenceValidator",
    "PersistenceIdentityProvider",
    "create_persistence_for_runtime",
    "get_persistence",
    "upsert_persistence",
    # Exceptions
    "PersistenceError",
    "PersistenceValidationError",
    "PersistenceIdentityError",
    "PersistenceCompositionError",
    "PersistenceNotFoundError",
]
