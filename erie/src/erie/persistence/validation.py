"""Runtime Persistence-domain validation.

Runtime invariants only. No storage validation, no serialization validation, no
infrastructure validation. Validation recomputes deterministic identity and
checks structural invariants: valid runtime/session/context references, valid
snapshot references, checkpoint integrity (deterministic ordering and
resolution), recovery integrity, retention consistency, and summary
consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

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
    normalize_runtime_id,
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
from erie.runtime.models import RuntimeState

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_persistence",
    "validate_persistence_identity",
    "validate_persistence_snapshot",
    "validate_persistence_checkpoint",
    "validate_persistence_recovery",
    "validate_persistence_retention",
    "validate_persistence_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a persistence object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def compute_summary(persistence: Persistence) -> PersistenceSummary:
    """Derive the persistence summary deterministically."""
    return PersistenceSummary(
        persistence_id=persistence.persistence_id,
        snapshot_count=len(persistence.snapshots),
        checkpoint_count=len(persistence.checkpoints),
        recovery_count=len(persistence.recoveries),
        retention=persistence.retention,
    )


def _metadata_issue(owner: str, metadata: object) -> ValidationIssue | None:
    if not isinstance(metadata, dict):
        return _issue("invalid_metadata", f"{owner}.metadata must be a dictionary.")
    return None


def validate_persistence_identity(
    identity: PersistenceIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`PersistenceIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "PersistenceIdentity must not be null.")
        )
    if not isinstance(identity, PersistenceIdentity):
        return ValidationResult.fail(
            _issue("invalid_identity_type", "PersistenceIdentity has an invalid type.")
        )

    issues: list[ValidationIssue] = []

    if not identity.persistence_id or not identity.persistence_id.startswith(
        "persistence_"
    ):
        issues.append(
            _issue(
                "invalid_persistence_id",
                "persistence_id must be a 'persistence_' id.",
            )
        )

    if not is_runtime_id(identity.runtime_id):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if normalize_runtime_id(identity.runtime_id):
        expected = _canonical_persistence_id(
            identity.runtime_id, schema_version=identity.schema_version
        )
        if identity.persistence_id != expected:
            issues.append(
                _issue(
                    "persistence_id_mismatch",
                    f"persistence_id {identity.persistence_id!r} does not "
                    f"match deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_persistence_snapshot(
    snapshot: PersistenceSnapshot | None,
) -> ValidationResult:
    """Validate a :class:`PersistenceSnapshot`: ids, state, derived id."""
    if snapshot is None:
        return ValidationResult.fail(
            _issue("missing_snapshot", "PersistenceSnapshot must not be null.")
        )
    if not isinstance(snapshot, PersistenceSnapshot):
        return ValidationResult.fail(
            _issue("invalid_snapshot_type", "PersistenceSnapshot has an invalid type.")
        )

    issues: list[ValidationIssue] = []
    metadata_issue = _metadata_issue("PersistenceSnapshot", snapshot.metadata)
    if metadata_issue is not None:
        issues.append(metadata_issue)

    if not snapshot.snapshot_id or not str(snapshot.snapshot_id).strip():
        issues.append(
            _issue(
                "missing_snapshot_id",
                "PersistenceSnapshot.snapshot_id is required.",
            )
        )

    if not is_snapshot_id(snapshot.runtime_snapshot_id):
        issues.append(
            _issue(
                "invalid_runtime_snapshot",
                "runtime_snapshot_id must be a 'snapshot_' id.",
            )
        )

    if not isinstance(snapshot.runtime_state, RuntimeState):
        issues.append(
            _issue(
                "invalid_runtime_state",
                f"Unknown runtime state {snapshot.runtime_state!r}.",
            )
        )

    if (
        snapshot.snapshot_id
        and str(snapshot.snapshot_id).strip()
        and is_snapshot_id(snapshot.runtime_snapshot_id)
    ):
        expected = _canonical_snapshot_id(
            snapshot.runtime_snapshot_id, schema_version=snapshot.schema_version
        )
        if snapshot.snapshot_id != expected:
            issues.append(
                _issue(
                    "snapshot_id_mismatch",
                    f"snapshot_id {snapshot.snapshot_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_persistence_checkpoint(
    checkpoint: PersistenceCheckpoint | None,
) -> ValidationResult:
    """Validate a :class:`PersistenceCheckpoint`: ids, refs, derived id."""
    if checkpoint is None:
        return ValidationResult.fail(
            _issue("missing_checkpoint", "PersistenceCheckpoint must not be null.")
        )

    if not isinstance(checkpoint, PersistenceCheckpoint):
        return ValidationResult.fail(
            _issue("invalid_checkpoint_type", "PersistenceCheckpoint has an invalid type.")
        )
    issues: list[ValidationIssue] = []
    metadata_issue = _metadata_issue("PersistenceCheckpoint", checkpoint.metadata)
    if metadata_issue is not None:
        issues.append(metadata_issue)

    if not checkpoint.checkpoint_id or not str(checkpoint.checkpoint_id).strip():
        issues.append(
            _issue(
                "missing_checkpoint_id",
                "PersistenceCheckpoint.checkpoint_id is required.",
            )
        )

    if not is_snapshot_id(checkpoint.snapshot_id):
        issues.append(
            _issue(
                "invalid_snapshot_reference",
                "snapshot_id must be a 'snapshot_' id.",
            )
        )

    if checkpoint.sequence < 1:
        issues.append(
            _issue(
                "invalid_sequence",
                "PersistenceCheckpoint.sequence must be >= 1.",
            )
        )

    if checkpoint.orchestration_id is not None and not is_orchestration_id(
        checkpoint.orchestration_id
    ):
        issues.append(
            _issue(
                "invalid_orchestration",
                "orchestration_id must be an 'orchestration_' id.",
            )
        )

    if checkpoint.workflow_id is not None and not is_workflow_id(
        checkpoint.workflow_id
    ):
        issues.append(
            _issue(
                "invalid_workflow",
                "workflow_id must be a 'workflow_' id.",
            )
        )

    if (
        checkpoint.checkpoint_id
        and str(checkpoint.checkpoint_id).strip()
        and is_snapshot_id(checkpoint.snapshot_id)
    ):
        expected = _canonical_checkpoint_id(
            checkpoint.snapshot_id, schema_version=checkpoint.schema_version
        )
        if checkpoint.checkpoint_id != expected:
            issues.append(
                _issue(
                    "checkpoint_id_mismatch",
                    f"checkpoint_id {checkpoint.checkpoint_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_persistence_recovery(
    recovery: PersistenceRecovery | None,
) -> ValidationResult:
    """Validate a :class:`PersistenceRecovery`: id, kind, target, derived id."""
    if recovery is None:
        return ValidationResult.fail(
            _issue("missing_recovery", "PersistenceRecovery must not be null.")
        )

    if not isinstance(recovery, PersistenceRecovery):
        return ValidationResult.fail(
            _issue("invalid_recovery_type", "PersistenceRecovery has an invalid type.")
        )
    issues: list[ValidationIssue] = []
    metadata_issue = _metadata_issue("PersistenceRecovery", recovery.metadata)
    if metadata_issue is not None:
        issues.append(metadata_issue)

    if not recovery.recovery_id or not str(recovery.recovery_id).strip():
        issues.append(
            _issue(
                "missing_recovery_id",
                "PersistenceRecovery.recovery_id is required.",
            )
        )

    if not isinstance(recovery.kind, PersistenceRecoveryKind):
        issues.append(
            _issue(
                "invalid_recovery_kind",
                f"Unknown recovery kind {recovery.kind!r}.",
            )
        )

    if not recovery.target or not str(recovery.target).strip():
        issues.append(
            _issue(
                "missing_recovery_target",
                "PersistenceRecovery.target is required.",
            )
        )

    if (
        recovery.recovery_id
        and str(recovery.recovery_id).strip()
        and isinstance(recovery.kind, PersistenceRecoveryKind)
        and str(recovery.target).strip()
    ):
        expected = _canonical_recovery_id(
            recovery.kind, recovery.target, schema_version=recovery.schema_version
        )
        if recovery.recovery_id != expected:
            issues.append(
                _issue(
                    "recovery_id_mismatch",
                    f"recovery_id {recovery.recovery_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_persistence_retention(
    retention: PersistenceRetention | None,
) -> ValidationResult:
    """Validate a :class:`PersistenceRetention` value."""
    if retention is None:
        return ValidationResult.fail(
            _issue("missing_retention", "PersistenceRetention must not be null.")
        )
    if not isinstance(retention, PersistenceRetention):
        return ValidationResult.fail(
            _issue("invalid_retention", f"Unknown retention {retention!r}.")
        )
    return ValidationResult.ok()


def validate_persistence_summary(
    summary: PersistenceSummary | None,
) -> ValidationResult:
    """Validate a :class:`PersistenceSummary`: enum and derived counts."""
    if summary is None:
        return ValidationResult.ok()
    if not isinstance(summary, PersistenceSummary):
        return ValidationResult.fail(
            _issue("invalid_summary_type", "PersistenceSummary has an invalid type.")
        )

    issues: list[ValidationIssue] = []
    metadata_issue = _metadata_issue("PersistenceSummary", summary.metadata)
    if metadata_issue is not None:
        issues.append(metadata_issue)

    if not isinstance(summary.retention, PersistenceRetention):
        issues.append(
            _issue("invalid_retention", f"Unknown retention {summary.retention!r}.")
        )

    for name in ("snapshot_count", "checkpoint_count", "recovery_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue(
                    "negative_count",
                    f"PersistenceSummary.{name} must be non-negative.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(
    stored: PersistenceSummary, computed: PersistenceSummary
) -> bool:
    return (
        stored.persistence_id == computed.persistence_id
        and stored.snapshot_count == computed.snapshot_count
        and stored.checkpoint_count == computed.checkpoint_count
        and stored.recovery_count == computed.recovery_count
        and stored.retention == computed.retention
    )


def validate_persistence(
    persistence: Persistence | None,
) -> ValidationResult:
    """Validate a :class:`Persistence`: identity, references, snapshots,
    checkpoints, recoveries, retention, and summary."""
    if persistence is None:
        return ValidationResult.fail(
            _issue("missing_persistence", "Persistence must not be null.")
        )
    if not isinstance(persistence, Persistence):
        return ValidationResult.fail(
            _issue("invalid_persistence_type", "Persistence has an invalid type.")
        )

    issues: list[ValidationIssue] = []
    metadata_issue = _metadata_issue("Persistence", persistence.metadata)
    if metadata_issue is not None:
        issues.append(metadata_issue)

    if not persistence.persistence_id or not persistence.persistence_id.startswith(
        "persistence_"
    ):
        issues.append(
            _issue(
                "invalid_persistence_id",
                "persistence_id must be a 'persistence_' id.",
            )
        )

    if not is_runtime_id(persistence.runtime_id):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if persistence.session_id is not None and not is_session_id(
        persistence.session_id
    ):
        issues.append(
            _issue(
                "invalid_session",
                "session_id must be a 'session_' id.",
            )
        )

    if persistence.context_id is not None and not is_context_id(
        persistence.context_id
    ):
        issues.append(
            _issue(
                "invalid_context",
                "context_id must be a 'context_' id.",
            )
        )

    if normalize_runtime_id(persistence.runtime_id):
        expected = _canonical_persistence_id(
            persistence.runtime_id, schema_version=persistence.schema_version
        )
        if persistence.persistence_id != expected:
            issues.append(
                _issue(
                    "persistence_id_mismatch",
                    f"persistence_id {persistence.persistence_id!r} does not "
                    f"match deterministic id {expected!r}.",
                )
            )

    retention_result = validate_persistence_retention(persistence.retention)
    for issue in retention_result.issues:
        issues.append(issue)

    # Snapshot integrity: unique ids, valid references, derived ids.
    snapshot_ids: set[str] = set()
    snapshots = persistence.snapshots
    if not isinstance(snapshots, tuple):
        issues.append(_issue("invalid_snapshots", "Persistence.snapshots must be a tuple."))
        snapshots = ()
    for i, snapshot in enumerate(snapshots):
        snapshot_result = validate_persistence_snapshot(snapshot)
        for issue in snapshot_result.issues:
            issues.append(_issue(issue.code, f"Snapshot {i}: {issue.message}"))
        if not isinstance(snapshot, PersistenceSnapshot):
            continue
        if snapshot.snapshot_id in snapshot_ids:
            issues.append(
                _issue(
                    "duplicate_snapshot_id",
                    f"Duplicate snapshot_id {snapshot.snapshot_id!r}.",
                )
            )
        snapshot_ids.add(snapshot.snapshot_id)

    # Checkpoint integrity: unique ids, deterministic ordering, resolution.
    checkpoint_ids: set[str] = set()
    sequences: list[int] = []
    checkpoints = persistence.checkpoints
    if not isinstance(checkpoints, tuple):
        issues.append(_issue("invalid_checkpoints", "Persistence.checkpoints must be a tuple."))
        checkpoints = ()
    for i, checkpoint in enumerate(checkpoints):
        checkpoint_result = validate_persistence_checkpoint(checkpoint)
        for issue in checkpoint_result.issues:
            issues.append(_issue(issue.code, f"Checkpoint {i}: {issue.message}"))
        if not isinstance(checkpoint, PersistenceCheckpoint):
            continue
        if checkpoint.checkpoint_id in checkpoint_ids:
            issues.append(
                _issue(
                    "duplicate_checkpoint_id",
                    f"Duplicate checkpoint_id {checkpoint.checkpoint_id!r}.",
                )
            )
        checkpoint_ids.add(checkpoint.checkpoint_id)
        sequences.append(checkpoint.sequence)
        if checkpoint.snapshot_id not in snapshot_ids:
            issues.append(
                _issue(
                    "checkpoint_snapshot_unresolved",
                    f"Checkpoint {i}: snapshot_id {checkpoint.snapshot_id!r} "
                    f"does not resolve to a persistence snapshot.",
                )
            )

    if checkpoints:
        expected_sequences = list(range(1, len(checkpoints) + 1))
        if sorted(sequences) != expected_sequences:
            issues.append(
                _issue(
                    "checkpoint_ordering",
                    "Checkpoint sequences must be 1..n in deterministic order.",
                )
            )

    # Recovery integrity: unique ids, kind resolution.
    recovery_ids: set[str] = set()
    recoveries = persistence.recoveries
    if not isinstance(recoveries, tuple):
        issues.append(_issue("invalid_recoveries", "Persistence.recoveries must be a tuple."))
        recoveries = ()
    for i, recovery in enumerate(recoveries):
        recovery_result = validate_persistence_recovery(recovery)
        for issue in recovery_result.issues:
            issues.append(_issue(issue.code, f"Recovery {i}: {issue.message}"))
        if not isinstance(recovery, PersistenceRecovery):
            continue
        if recovery.recovery_id in recovery_ids:
            issues.append(
                _issue(
                    "duplicate_recovery_id",
                    f"Duplicate recovery_id {recovery.recovery_id!r}.",
                )
            )
        recovery_ids.add(recovery.recovery_id)
        if recovery.kind == PersistenceRecoveryKind.SNAPSHOT:
            if recovery.target not in snapshot_ids:
                issues.append(
                    _issue(
                        "recovery_snapshot_unresolved",
                        f"Recovery {i}: target {recovery.target!r} does not "
                        f"resolve to a persistence snapshot.",
                    )
                )
        elif recovery.kind == PersistenceRecoveryKind.CHECKPOINT:
            if recovery.target not in checkpoint_ids:
                issues.append(
                    _issue(
                        "recovery_checkpoint_unresolved",
                        f"Recovery {i}: target {recovery.target!r} does not "
                        f"resolve to a persistence checkpoint.",
                    )
                )

    # Summary consistency. Do not derive a summary from an invalid retention;
    # that error is already reported above and validation must remain total.
    if (
        isinstance(persistence.retention, PersistenceRetention)
        and isinstance(persistence.snapshots, tuple)
        and isinstance(persistence.checkpoints, tuple)
        and isinstance(persistence.recoveries, tuple)
    ):
        computed_summary = compute_summary(persistence)
        if (
            isinstance(persistence.summary, PersistenceSummary)
            and not _summary_fields_match(persistence.summary, computed_summary)
        ):
            issues.append(
                _issue(
                    "summary_consistency",
                    "Persistence.summary must match the derived summary.",
                )
            )
    summary_result = validate_persistence_summary(persistence.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
