"""Memory-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no retrieval, no
databases.

The Memory engine defines what the engine remembers and how retained knowledge
is classified. It never performs storage and never retrieves data.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.memory.exceptions import (
    MemoryCompositionError,
    MemoryNotFoundError,
    MemoryValidationError,
)
from erie.memory.identity import (
    canonical_memory_id as _canonical_memory_id,
)
from erie.memory.identity import memory_identity
from erie.memory.models import (
    Memory,
    MemoryEntry,
    MemoryIdentity,
    MemoryRetention,
    MemoryScope,
    MemorySummary,
)
from erie.memory.validation import (
    compute_summary,
    validate_memory,
    validate_memory_entry,
    validate_memory_identity,
    validate_memory_summary,
)

__all__ = [
    "create_memory",
    "create_identity",
    "add_entry",
    "archive_entry",
    "change_retention",
    "derive_summary",
    "validate",
]


def create_identity(
    scope: MemoryScope,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic memory_id for a scope.

    Raises :class:`MemoryIdentityError` if the scope is invalid.
    """
    return _canonical_memory_id(scope, schema_version=schema_version)


def _rebuild_memory(memory: Memory, **overrides: Any) -> Memory:
    """Return a new Memory with selected fields overridden (immutable)."""
    return Memory(
        memory_id=overrides.get("memory_id", memory.memory_id),
        scope=overrides.get("scope", memory.scope),
        entries=overrides.get("entries", memory.entries),
        summary=overrides.get("summary", memory.summary),
        metadata=deepcopy(overrides.get("metadata", memory.metadata)),
        schema_version=overrides.get("schema_version", memory.schema_version),
    )


def _finalize(memory: Memory) -> Memory:
    """Rebuild a memory with its derived summary and validate it."""
    rebuilt = _rebuild_memory(memory, summary=compute_summary(memory))

    result = validate_memory(rebuilt)
    if not result.valid:
        raise MemoryValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_memory(
    scope: MemoryScope,
    *,
    entries: tuple[MemoryEntry, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Memory:
    """Create a deterministic :class:`Memory` for a scope.

    The memory holds references only — never copies of engine objects.
    """
    if not isinstance(scope, MemoryScope):
        raise MemoryCompositionError(f"Invalid memory scope {scope!r}.")

    identity = memory_identity(scope, schema_version=schema_version)

    memory = Memory(
        memory_id=identity.memory_id,
        scope=identity.scope,
        entries=tuple(entries) if entries is not None else (),
        summary=MemorySummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(memory)


def add_entry(memory: Memory, entry: MemoryEntry) -> Memory:
    """Return a new :class:`Memory` with an entry added (immutable).

    If an entry with the same ``entry_id`` exists, the existing one is
    replaced.
    """
    if memory is None:
        raise MemoryCompositionError("Cannot add an entry to None.")
    if entry is None:
        raise MemoryCompositionError("Cannot add a None entry.")

    entry_result = validate_memory_entry(entry)
    if not entry_result.valid:
        raise MemoryCompositionError("; ".join(i.message for i in entry_result.issues))

    new_entries: list[MemoryEntry] = []
    seen = False
    for existing in memory.entries:
        if existing.entry_id == entry.entry_id:
            new_entries.append(entry)
            seen = True
        else:
            new_entries.append(existing)
    if not seen:
        new_entries.append(entry)

    return _finalize(_rebuild_memory(memory, entries=tuple(new_entries)))


def _find_entry(memory: Memory, entry_id: str) -> MemoryEntry:
    for entry in memory.entries:
        if entry.entry_id == entry_id:
            return entry
    raise MemoryNotFoundError(f"Memory entry {entry_id!r} not found.")


def change_retention(
    memory: Memory,
    entry_id: str,
    retention: MemoryRetention,
    *,
    note: str | None = None,
) -> Memory:
    """Return a new :class:`Memory` with an entry's retention changed.

    Retention is an engine meaning — it never deletes data.
    """
    if memory is None:
        raise MemoryCompositionError("Cannot change retention on None.")
    if not isinstance(retention, MemoryRetention):
        raise MemoryCompositionError(f"Invalid retention {retention!r}.")

    target = _find_entry(memory, entry_id)

    metadata = deepcopy(target.metadata)
    if note is not None:
        metadata["retention_change_note"] = note

    new_entry = MemoryEntry(
        entry_id=target.entry_id,
        kind=target.kind,
        references=target.references,
        retention=retention,
        scope=target.scope,
        importance=target.importance,
        description=target.description,
        metadata=metadata,
    )

    new_entries = tuple(
        new_entry if entry.entry_id == entry_id else entry for entry in memory.entries
    )
    return _finalize(_rebuild_memory(memory, entries=new_entries))


def archive_entry(
    memory: Memory,
    entry_id: str,
    *,
    note: str | None = None,
) -> Memory:
    """Return a new :class:`Memory` with an entry archived (immutable).

    Archiving sets the entry's retention to ``archived`` — it never deletes
    the entry or its references.
    """
    return change_retention(
        memory, entry_id, MemoryRetention.ARCHIVED, note=note
    )


def derive_summary(memory: Memory) -> MemorySummary:
    """Derive the immutable :class:`MemorySummary` for a memory.

    Summary is derived only.
    """
    if memory is None:
        raise MemoryCompositionError("Cannot derive a summary for None.")
    return compute_summary(memory)


def validate(
    obj: (Memory | MemoryEntry | MemoryIdentity | MemorySummary | None),
) -> Any:
    """Validate a memory object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.memory.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Memory):
        return validate_memory(obj)
    if isinstance(obj, MemoryEntry):
        return validate_memory_entry(obj)
    if isinstance(obj, MemoryIdentity):
        return validate_memory_identity(obj)
    if isinstance(obj, MemorySummary):
        return validate_memory_summary(obj)
    return ValidationResult.ok()
