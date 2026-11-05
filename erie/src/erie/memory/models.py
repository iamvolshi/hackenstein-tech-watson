"""Memory-domain models.

The Memory Domain answers one question:

  "What should the engine remember?"

Memory is an engine concept — it is not storage, not a database, and not
retrieval. It represents persistent semantic knowledge across engine
lifecycles. A Memory is an immutable collection of retained engine knowledge,
holding references only — never copies.

Memory references the engine domains (investigation, decision, explanation,
canon, entity, claim, evidence, relationship, workflow, strategy) but owns none
of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
Retention and scope are semantic meanings — they never delete or store data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class MemoryScope(StrEnum):
    """Semantic scope of retained knowledge.

    Scope is semantic — not storage.
    """

    INVESTIGATION = "investigation"
    PROJECT = "project"
    ORGANIZATION = "organization"
    ENGINE = "engine"
    GLOBAL = "global"


class MemoryRetention(StrEnum):
    """Deterministic retention meaning of a memory entry.

    Retention is an engine meaning — it never deletes data.
    """

    PERMANENT = "permanent"
    RETAINED = "retained"
    TEMPORARY = "temporary"
    EXPIRING = "expiring"
    ARCHIVED = "archived"


class MemoryEntryKind(StrEnum):
    """Kind of engine knowledge a memory entry represents."""

    DECISION = "decision"
    RESOLVED_INVESTIGATION = "resolved_investigation"
    CANONICAL_ENTITY = "canonical_entity"
    STABLE_RELATIONSHIP = "stable_relationship"
    POLICY_EXCEPTION = "policy_exception"
    REASONING_CONCLUSION = "reasoning_conclusion"
    EXPLANATION = "explanation"
    STRATEGY = "strategy"
    WORKFLOW = "workflow"


class MemoryReferenceKind(StrEnum):
    """Engine object kind a memory entry references."""

    INVESTIGATION = "investigation"
    DECISION = "decision"
    EXPLANATION = "explanation"
    CANON = "canon"
    ENTITY = "entity"
    CLAIM = "claim"
    EVIDENCE = "evidence"
    RELATIONSHIP = "relationship"
    WORKFLOW = "workflow"
    STRATEGY = "strategy"


@dataclass(frozen=True)
class MemoryReference:
    """A reference to a single engine object.

    Memory owns no copies — only references.
    """

    reference_id: str
    kind: MemoryReferenceKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.reference_id or not str(self.reference_id).strip():
            raise ValueError("MemoryReference.reference_id is required.")
        if not isinstance(self.kind, MemoryReferenceKind):
            raise ValueError(f"MemoryReference.kind is invalid: {self.kind!r}.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("MemoryReference.reference is required.")


@dataclass(frozen=True)
class MemoryEntry:
    """A single item of retained engine knowledge.

    Every entry must reference one or more engine objects. ``importance`` is a
    deterministic value in ``[0, 1]`` reflecting how worth remembering the
    entry is.
    """

    entry_id: str
    kind: MemoryEntryKind
    references: tuple[MemoryReference, ...] = ()
    retention: MemoryRetention = MemoryRetention.RETAINED
    scope: MemoryScope = MemoryScope.INVESTIGATION
    importance: float = 0.5
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.entry_id or not str(self.entry_id).strip():
            raise ValueError("MemoryEntry.entry_id is required.")
        if not isinstance(self.kind, MemoryEntryKind):
            raise ValueError(f"MemoryEntry.kind is invalid: {self.kind!r}.")
        if not self.references:
            raise ValueError("MemoryEntry.references must not be empty.")
        if not isinstance(self.retention, MemoryRetention):
            raise ValueError(f"MemoryEntry.retention is invalid: {self.retention!r}.")
        if not isinstance(self.scope, MemoryScope):
            raise ValueError(f"MemoryEntry.scope is invalid: {self.scope!r}.")
        if self.importance < 0.0 or self.importance > 1.0:
            raise ValueError(
                f"MemoryEntry.importance must be in [0, 1], got {self.importance}."
            )


@dataclass(frozen=True)
class MemorySummary:
    """Immutable, derived summary of a memory.

    Contains only derived memory information, including the distribution of
    entries across scopes and retentions.
    """

    memory_id: str = ""
    scope: MemoryScope = MemoryScope.INVESTIGATION
    total_entries: int = 0
    permanent_entries: int = 0
    retained_entries: int = 0
    temporary_entries: int = 0
    expiring_entries: int = 0
    archived_entries: int = 0
    scope_distribution: tuple[tuple[MemoryScope, int], ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.scope, MemoryScope):
            raise ValueError(f"MemorySummary.scope is invalid: {self.scope!r}.")
        for name in (
            "total_entries",
            "permanent_entries",
            "retained_entries",
            "temporary_entries",
            "expiring_entries",
            "archived_entries",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"MemorySummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class MemoryIdentity:
    """The deterministic identity bundle for a memory.

    ``memory_id`` is derived from the scope + schema version. Never a UUID,
    timestamp, runtime state, or storage id.
    """

    memory_id: str
    scope: MemoryScope
    schema_version: int = 1


@dataclass(frozen=True)
class Memory:
    """An immutable collection of retained engine knowledge.

    Holds references to engine objects (entries), classified by scope and
    retention. Memory is semantic persistence — it never stores or retrieves.
    """

    memory_id: str
    scope: MemoryScope
    entries: tuple[MemoryEntry, ...] = ()
    summary: MemorySummary = field(default_factory=MemorySummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.memory_id


__all__ = [
    "Memory",
    "MemoryEntry",
    "MemoryEntryKind",
    "MemoryIdentity",
    "MemoryReference",
    "MemoryReferenceKind",
    "MemoryRetention",
    "MemoryScope",
    "MemorySummary",
]
