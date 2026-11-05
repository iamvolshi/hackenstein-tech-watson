"""Runtime Persistence-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no serialization, no
deserialization, no LLMs, no infrastructure.

Persistences consume the Runtime. They model preservation semantics — they
never write storage, never read storage, never serialize, and never invoke
infrastructure.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.persistence.exceptions import (
    PersistenceCompositionError,
    PersistenceValidationError,
)
from erie.persistence.identity import (
    canonical_checkpoint_id as _canonical_checkpoint_id,
)
from erie.persistence.identity import (
    canonical_persistence_id as _canonical_persistence_id,
)
from erie.persistence.identity import (
    canonical_recovery_id as _canonical_recovery_id,
)
from erie.persistence.identity import (
    canonical_snapshot_id as _canonical_snapshot_id,
)
from erie.persistence.identity import (
    is_context_id,
    is_orchestration_id,
    is_runtime_id,
    is_session_id,
    is_snapshot_id,
    is_workflow_id,
)
from erie.persistence.models import (
    Persistence,
    PersistenceCheckpoint,
    PersistenceIdentity,
    PersistenceRecovery,
    PersistenceRecoveryKind,
    PersistenceRetention,
    PersistenceSnapshot,
    PersistenceSummary,
)
from erie.persistence.validation import (
    compute_summary,
    validate_persistence,
    validate_persistence_checkpoint,
    validate_persistence_identity,
    validate_persistence_recovery,
    validate_persistence_snapshot,
    validate_persistence_summary,
)
from erie.runtime.models import RuntimeState

__all__ = [
    "create_persistence",
    "create_identity",
    "add_snapshot",
    "create_checkpoint",
    "record_recovery",
    "change_retention",
    "derive_summary",
    "validate",
]


def create_identity(
    runtime_id: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic persistence_id.

    Raises :class:`PersistenceIdentityError` if the inputs are not stable.
    """
    return _canonical_persistence_id(
        runtime_id,
        schema_version=schema_version,
    )


def _rebuild_persistence(
    persistence: Persistence, **overrides: Any
) -> Persistence:
    """Return a new Persistence with selected fields overridden (immutable)."""
    return Persistence(
        persistence_id=overrides.get("persistence_id", persistence.persistence_id),
        runtime_id=overrides.get("runtime_id", persistence.runtime_id),
        session_id=overrides.get("session_id", persistence.session_id),
        context_id=overrides.get("context_id", persistence.context_id),
        retention=overrides.get("retention", persistence.retention),
        snapshots=overrides.get("snapshots", persistence.snapshots),
        checkpoints=overrides.get("checkpoints", persistence.checkpoints),
        recoveries=overrides.get("recoveries", persistence.recoveries),
        summary=overrides.get("summary", persistence.summary),
        metadata=deepcopy(overrides.get("metadata", persistence.metadata)),
        schema_version=overrides.get("schema_version", persistence.schema_version),
    )


def _copy_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    """Copy optional metadata without silently accepting falsey wrong types."""
    if metadata is not None and not isinstance(metadata, dict):
        raise PersistenceCompositionError("Metadata must be a dictionary.")
    return deepcopy(metadata if metadata is not None else {})


def _finalize(persistence: Persistence) -> Persistence:
    """Rebuild a persistence with its derived summary and validate it."""
    rebuilt = _rebuild_persistence(
        persistence,
        summary=compute_summary(persistence),
    )

    result = validate_persistence(rebuilt)
    if not result.valid:
        raise PersistenceValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return rebuilt


def create_persistence(
    runtime_id: str,
    *,
    session_id: str | None = None,
    context_id: str | None = None,
    retention: PersistenceRetention = PersistenceRetention.SESSION,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Persistence:
    """Create a deterministic :class:`Persistence`.

    A persistence models the semantic preservation of a runtime — it never
    performs persistence.
    """
    if not is_runtime_id(runtime_id):
        raise PersistenceCompositionError(
            "A persistence requires a 'runtime_' id."
        )
    if session_id is not None and not is_session_id(session_id):
        raise PersistenceCompositionError(
            "A session reference must be a 'session_' id."
        )
    if context_id is not None and not is_context_id(context_id):
        raise PersistenceCompositionError(
            "A context reference must be a 'context_' id."
        )
    if not isinstance(retention, PersistenceRetention):
        raise PersistenceCompositionError(f"Invalid retention {retention!r}.")

    persistence_id = _canonical_persistence_id(
        runtime_id,
        schema_version=schema_version,
    )

    persistence = Persistence(
        persistence_id=persistence_id,
        runtime_id=runtime_id,
        session_id=session_id,
        context_id=context_id,
        retention=retention,
        snapshots=(),
        checkpoints=(),
        recoveries=(),
        summary=PersistenceSummary(),
        metadata=_copy_metadata(metadata),
        schema_version=schema_version,
    )

    return _finalize(persistence)


def add_snapshot(
    persistence: Persistence,
    runtime_snapshot_id: str,
    runtime_state: RuntimeState,
    *,
    metadata: dict[str, Any] | None = None,
) -> Persistence:
    """Return a new :class:`Persistence` with a snapshot captured.

    If a snapshot derived from the same ``runtime_snapshot_id`` exists, the
    existing one is replaced. No runtime data is copied and no serialization
    is performed.
    """
    if persistence is None:
        raise PersistenceCompositionError(
            "Cannot add a snapshot to a None persistence."
        )
    if not is_snapshot_id(runtime_snapshot_id):
        raise PersistenceCompositionError(
            "A snapshot requires a 'snapshot_' runtime snapshot reference."
        )
    if not isinstance(runtime_state, RuntimeState):
        raise PersistenceCompositionError(f"Invalid runtime state {runtime_state!r}.")

    snapshot = PersistenceSnapshot(
        snapshot_id=_canonical_snapshot_id(
            runtime_snapshot_id, schema_version=persistence.schema_version
        ),
        runtime_snapshot_id=runtime_snapshot_id,
        runtime_state=runtime_state,
        metadata=_copy_metadata(metadata),
        schema_version=persistence.schema_version,
    )

    snapshot_result = validate_persistence_snapshot(snapshot)
    if not snapshot_result.valid:
        raise PersistenceCompositionError(
            "; ".join(i.message for i in snapshot_result.issues)
        )

    new_snapshots: list[PersistenceSnapshot] = []
    seen = False
    for existing in persistence.snapshots:
        if existing.snapshot_id == snapshot.snapshot_id:
            new_snapshots.append(snapshot)
            seen = True
        else:
            new_snapshots.append(existing)
    if not seen:
        new_snapshots.append(snapshot)

    return _finalize(
        _rebuild_persistence(
            persistence, snapshots=tuple(new_snapshots)
        )
    )


def create_checkpoint(
    persistence: Persistence,
    snapshot_id: str,
    *,
    orchestration_id: str | None = None,
    workflow_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Persistence:
    """Return a new :class:`Persistence` with a checkpoint created.

    The checkpoint references an existing persistence snapshot. Checkpoints
    never imply storage.
    """
    if persistence is None:
        raise PersistenceCompositionError(
            "Cannot create a checkpoint on a None persistence."
        )
    if not is_snapshot_id(snapshot_id):
        raise PersistenceCompositionError(
            "A checkpoint requires a 'snapshot_' persistence snapshot reference."
        )
    if orchestration_id is not None and not is_orchestration_id(orchestration_id):
        raise PersistenceCompositionError(
            "An orchestration reference must be an 'orchestration_' id."
        )
    if workflow_id is not None and not is_workflow_id(workflow_id):
        raise PersistenceCompositionError(
            "A workflow reference must be a 'workflow_' id."
        )

    snapshot_ids = {snapshot.snapshot_id for snapshot in persistence.snapshots}
    if snapshot_id not in snapshot_ids:
        raise PersistenceCompositionError(
            f"Checkpoint snapshot {snapshot_id!r} does not resolve to a "
            f"persistence snapshot."
        )

    checkpoint_id = _canonical_checkpoint_id(
        snapshot_id, schema_version=persistence.schema_version
    )

    existing_sequence = next(
        (
            checkpoint.sequence
            for checkpoint in persistence.checkpoints
            if checkpoint.checkpoint_id == checkpoint_id
        ),
        None,
    )
    sequence = (
        existing_sequence if existing_sequence is not None else len(persistence.checkpoints) + 1
    )

    checkpoint = PersistenceCheckpoint(
        checkpoint_id=checkpoint_id,
        snapshot_id=snapshot_id,
        sequence=sequence,
        orchestration_id=orchestration_id,
        workflow_id=workflow_id,
        metadata=_copy_metadata(metadata),
        schema_version=persistence.schema_version,
    )

    checkpoint_result = validate_persistence_checkpoint(checkpoint)
    if not checkpoint_result.valid:
        raise PersistenceCompositionError(
            "; ".join(i.message for i in checkpoint_result.issues)
        )

    new_checkpoints: list[PersistenceCheckpoint] = []
    seen = False
    for existing in persistence.checkpoints:
        if existing.checkpoint_id == checkpoint.checkpoint_id:
            new_checkpoints.append(checkpoint)
            seen = True
        else:
            new_checkpoints.append(existing)
    if not seen:
        new_checkpoints.append(checkpoint)

    return _finalize(
        _rebuild_persistence(
            persistence, checkpoints=tuple(new_checkpoints)
        )
    )


def record_recovery(
    persistence: Persistence,
    kind: PersistenceRecoveryKind,
    target: str,
    *,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> Persistence:
    """Return a new :class:`Persistence` with a recovery recorded.

    Recovery is descriptive only — it never restores runtime state.
    """
    if persistence is None:
        raise PersistenceCompositionError(
            "Cannot record a recovery on a None persistence."
        )
    if not isinstance(kind, PersistenceRecoveryKind):
        raise PersistenceCompositionError(f"Invalid recovery kind {kind!r}.")
    if not target or not str(target).strip():
        raise PersistenceCompositionError(
            "A recovery requires a target."
        )

    recovery = PersistenceRecovery(
        recovery_id=_canonical_recovery_id(
            kind, target, schema_version=persistence.schema_version
        ),
        kind=kind,
        target=str(target).strip(),
        description=str(description).strip(),
        metadata=_copy_metadata(metadata),
        schema_version=persistence.schema_version,
    )

    recovery_result = validate_persistence_recovery(recovery)
    if not recovery_result.valid:
        raise PersistenceCompositionError(
            "; ".join(i.message for i in recovery_result.issues)
        )

    new_recoveries: list[PersistenceRecovery] = []
    seen = False
    for existing in persistence.recoveries:
        if existing.recovery_id == recovery.recovery_id:
            new_recoveries.append(recovery)
            seen = True
        else:
            new_recoveries.append(existing)
    if not seen:
        new_recoveries.append(recovery)

    return _finalize(
        _rebuild_persistence(
            persistence, recoveries=tuple(new_recoveries)
        )
    )


def change_retention(
    persistence: Persistence,
    retention: PersistenceRetention,
) -> Persistence:
    """Return a new :class:`Persistence` with ``retention``.

    Retention expresses intent only — it never deletes or stores data.
    """
    if persistence is None:
        raise PersistenceCompositionError("Cannot change retention on None.")
    if not isinstance(retention, PersistenceRetention):
        raise PersistenceCompositionError(f"Invalid retention {retention!r}.")
    return _finalize(_rebuild_persistence(persistence, retention=retention))


def derive_summary(persistence: Persistence) -> PersistenceSummary:
    """Derive the immutable :class:`PersistenceSummary`.

    Summary is derived only.
    """
    if persistence is None:
        raise PersistenceCompositionError("Cannot derive a summary for None.")
    return compute_summary(persistence)


def validate(
    obj: (
        Persistence
        | PersistenceSnapshot
        | PersistenceCheckpoint
        | PersistenceRecovery
        | PersistenceSummary
        | PersistenceIdentity
        | None
    ),
) -> Any:
    """Validate a persistence object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.persistence.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Persistence):
        return validate_persistence(obj)
    if isinstance(obj, PersistenceSnapshot):
        return validate_persistence_snapshot(obj)
    if isinstance(obj, PersistenceCheckpoint):
        return validate_persistence_checkpoint(obj)
    if isinstance(obj, PersistenceRecovery):
        return validate_persistence_recovery(obj)
    if isinstance(obj, PersistenceSummary):
        return validate_persistence_summary(obj)
    if isinstance(obj, PersistenceIdentity):
        return validate_persistence_identity(obj)
    return ValidationResult.ok()
