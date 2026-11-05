"""Memory-domain validation.

Engine invariants only. No infrastructure validation, no storage/retrieval
checks. Validation recomputes deterministic identity and checks structural
invariants: valid references, valid scope, retention consistency, summary
consistency, and duplicate entry detection.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.memory.identity import (
    canonical_memory_id as _canonical_memory_id,
)
from erie.memory.models import (
    Memory,
    MemoryEntry,
    MemoryEntryKind,
    MemoryIdentity,
    MemoryReference,
    MemoryReferenceKind,
    MemoryRetention,
    MemoryScope,
    MemorySummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_memory",
    "validate_memory_identity",
    "validate_memory_reference",
    "validate_memory_entry",
    "validate_memory_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a memory object."""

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


def compute_summary(memory: Memory) -> MemorySummary:
    """Derive the memory summary deterministically from a memory."""
    counts: dict[MemoryRetention, int] = {retention: 0 for retention in MemoryRetention}
    distribution: dict[MemoryScope, int] = {}

    for entry in memory.entries:
        counts[entry.retention] += 1
        distribution[entry.scope] = distribution.get(entry.scope, 0) + 1

    scope_distribution = tuple(
        sorted(distribution.items(), key=lambda pair: pair[0].value)
    )

    return MemorySummary(
        memory_id=memory.memory_id,
        scope=memory.scope,
        total_entries=len(memory.entries),
        permanent_entries=counts[MemoryRetention.PERMANENT],
        retained_entries=counts[MemoryRetention.RETAINED],
        temporary_entries=counts[MemoryRetention.TEMPORARY],
        expiring_entries=counts[MemoryRetention.EXPIRING],
        archived_entries=counts[MemoryRetention.ARCHIVED],
        scope_distribution=scope_distribution,
    )


def validate_memory_identity(identity: MemoryIdentity | None) -> ValidationResult:
    """Validate engine invariants of a :class:`MemoryIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "MemoryIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.memory_id or not identity.memory_id.startswith("memory_"):
        issues.append(_issue("invalid_memory_id", "memory_id must be a 'memory_' id."))

    if not isinstance(identity.scope, MemoryScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {identity.scope!r}."))

    if isinstance(identity.scope, MemoryScope):
        expected = _canonical_memory_id(
            identity.scope, schema_version=identity.schema_version
        )
        if identity.memory_id != expected:
            issues.append(
                _issue(
                    "memory_id_mismatch",
                    f"memory_id {identity.memory_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_memory_reference(
    reference: MemoryReference | None,
) -> ValidationResult:
    """Validate a :class:`MemoryReference`: id, kind, reference."""
    if reference is None:
        return ValidationResult.fail(
            _issue("missing_reference", "MemoryReference must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not reference.reference_id or not str(reference.reference_id).strip():
        issues.append(
            _issue(
                "missing_reference_id",
                "MemoryReference.reference_id is required.",
            )
        )

    if not isinstance(reference.kind, MemoryReferenceKind):
        issues.append(
            _issue("invalid_kind", f"Unknown reference kind {reference.kind!r}.")
        )

    if not reference.reference or not str(reference.reference).strip():
        issues.append(
            _issue("missing_reference", "MemoryReference.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_memory_entry(entry: MemoryEntry | None) -> ValidationResult:
    """Validate a :class:`MemoryEntry`: id, kind, references, retention, scope."""
    if entry is None:
        return ValidationResult.fail(
            _issue("missing_entry", "MemoryEntry must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not entry.entry_id or not str(entry.entry_id).strip():
        issues.append(_issue("missing_entry_id", "MemoryEntry.entry_id is required."))

    if not isinstance(entry.kind, MemoryEntryKind):
        issues.append(_issue("invalid_kind", f"Unknown entry kind {entry.kind!r}."))

    if not entry.references:
        issues.append(
            _issue(
                "missing_references",
                "MemoryEntry.references must not be empty.",
            )
        )

    reference_ids: set[str] = set()
    for i, reference in enumerate(entry.references):
        reference_result = validate_memory_reference(reference)
        for issue in reference_result.issues:
            issues.append(_issue(issue.code, f"Reference {i}: {issue.message}"))
        if reference.reference_id in reference_ids:
            issues.append(
                _issue(
                    "duplicate_reference_id",
                    f"Duplicate reference_id {reference.reference_id!r}.",
                )
            )
        reference_ids.add(reference.reference_id)

    if not isinstance(entry.retention, MemoryRetention):
        issues.append(
            _issue("invalid_retention", f"Unknown retention {entry.retention!r}.")
        )

    if not isinstance(entry.scope, MemoryScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {entry.scope!r}."))

    if entry.importance < 0.0 or entry.importance > 1.0:
        issues.append(
            _issue(
                "importance_out_of_range",
                f"Importance must be in [0, 1], got {entry.importance}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_memory_summary(summary: MemorySummary | None) -> ValidationResult:
    """Validate a :class:`MemorySummary`: counts and scope validity."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.scope, MemoryScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {summary.scope!r}."))

    for name in (
        "total_entries",
        "permanent_entries",
        "retained_entries",
        "temporary_entries",
        "expiring_entries",
        "archived_entries",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"MemorySummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: MemorySummary, computed: MemorySummary) -> bool:
    return (
        stored.memory_id == computed.memory_id
        and stored.scope == computed.scope
        and stored.total_entries == computed.total_entries
        and stored.permanent_entries == computed.permanent_entries
        and stored.retained_entries == computed.retained_entries
        and stored.temporary_entries == computed.temporary_entries
        and stored.expiring_entries == computed.expiring_entries
        and stored.archived_entries == computed.archived_entries
        and stored.scope_distribution == computed.scope_distribution
    )


def validate_memory(memory: Memory | None) -> ValidationResult:
    """Validate a :class:`Memory`: identity, entries, summary."""
    if memory is None:
        return ValidationResult.fail(
            _issue("missing_memory", "Memory must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not memory.memory_id or not memory.memory_id.startswith("memory_"):
        issues.append(_issue("invalid_memory_id", "memory_id must be a 'memory_' id."))

    if not isinstance(memory.scope, MemoryScope):
        issues.append(_issue("invalid_scope", f"Unknown scope {memory.scope!r}."))

    if isinstance(memory.scope, MemoryScope):
        expected = _canonical_memory_id(memory.scope, schema_version=memory.schema_version)
        if memory.memory_id != expected:
            issues.append(
                _issue(
                    "memory_id_mismatch",
                    f"memory_id {memory.memory_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # Entry integrity and duplicate detection.
    entry_ids: set[str] = set()
    for i, entry in enumerate(memory.entries):
        entry_result = validate_memory_entry(entry)
        for issue in entry_result.issues:
            issues.append(_issue(issue.code, f"Entry {i}: {issue.message}"))
        if entry.entry_id in entry_ids:
            issues.append(
                _issue("duplicate_entry_id", f"Duplicate entry_id {entry.entry_id!r}.")
            )
        entry_ids.add(entry.entry_id)

    # Summary consistency.
    computed_summary = compute_summary(memory)
    if not _summary_fields_match(memory.summary, computed_summary):
        issues.append(
            _issue("summary_consistency", "Memory.summary must match the derived summary.")
        )
    summary_result = validate_memory_summary(memory.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
