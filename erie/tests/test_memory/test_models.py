"""Tests for memory models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.memory.models import (
    Memory,
    MemoryEntry,
    MemoryEntryKind,
    MemoryReference,
    MemoryReferenceKind,
    MemoryRetention,
    MemoryScope,
    MemorySummary,
)


def _reference(reference_id: str = "ref_1", reference: str = "decision_1") -> MemoryReference:
    return MemoryReference(
        reference_id=reference_id,
        kind=MemoryReferenceKind.DECISION,
        reference=reference,
    )


def _entry(entry_id: str = "entry_1") -> MemoryEntry:
    return MemoryEntry(
        entry_id=entry_id,
        kind=MemoryEntryKind.DECISION,
        references=(_reference(),),
    )


class TestMemoryScope:
    def test_members(self) -> None:
        expected = {"investigation", "project", "organization", "engine", "global"}
        assert {s.value for s in MemoryScope} == expected


class TestMemoryRetention:
    def test_members(self) -> None:
        expected = {"permanent", "retained", "temporary", "expiring", "archived"}
        assert {r.value for r in MemoryRetention} == expected


class TestMemoryReference:
    def test_construct(self) -> None:
        reference = _reference()
        assert reference.kind == MemoryReferenceKind.DECISION
        assert reference.reference == "decision_1"

    def test_rejects_empty_reference_id(self) -> None:
        with pytest.raises(ValueError, match="reference_id is required"):
            MemoryReference(
                reference_id="",
                kind=MemoryReferenceKind.CLAIM,
                reference="r1",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            MemoryReference(
                reference_id="r1",
                kind="bogus",  # type: ignore[arg-type]
                reference="x",
            )

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            MemoryReference(
                reference_id="r1",
                kind=MemoryReferenceKind.CLAIM,
                reference="",
            )

    def test_frozen(self) -> None:
        reference = _reference()
        with pytest.raises(AttributeError):
            reference.reference = "y"  # type: ignore[misc]


class TestMemoryEntry:
    def test_construct(self) -> None:
        entry = _entry()
        assert entry.entry_id == "entry_1"
        assert entry.retention == MemoryRetention.RETAINED
        assert entry.scope == MemoryScope.INVESTIGATION
        assert entry.importance == 0.5

    def test_rejects_empty_entry_id(self) -> None:
        with pytest.raises(ValueError, match="entry_id is required"):
            MemoryEntry(
                entry_id="",
                kind=MemoryEntryKind.DECISION,
                references=(_reference(),),
            )

    def test_rejects_empty_references(self) -> None:
        with pytest.raises(ValueError, match="references must not be empty"):
            MemoryEntry(
                entry_id="e1",
                kind=MemoryEntryKind.DECISION,
                references=(),
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            MemoryEntry(
                entry_id="e1",
                kind="bogus",  # type: ignore[arg-type]
                references=(_reference(),),
            )

    def test_rejects_invalid_retention(self) -> None:
        with pytest.raises(ValueError, match="retention"):
            MemoryEntry(
                entry_id="e1",
                kind=MemoryEntryKind.DECISION,
                references=(_reference(),),
                retention="bogus",  # type: ignore[arg-type]
            )

    def test_rejects_importance_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="importance"):
            MemoryEntry(
                entry_id="e1",
                kind=MemoryEntryKind.DECISION,
                references=(_reference(),),
                importance=1.5,
            )

    def test_frozen(self) -> None:
        entry = _entry()
        with pytest.raises(AttributeError):
            entry.retention = MemoryRetention.ARCHIVED  # type: ignore[misc]


class TestMemorySummary:
    def test_defaults(self) -> None:
        summary = MemorySummary()
        assert summary.total_entries == 0
        assert summary.scope == MemoryScope.INVESTIGATION

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            MemorySummary(total_entries=-1)

    def test_frozen(self) -> None:
        summary = MemorySummary()
        with pytest.raises(AttributeError):
            summary.total_entries = 2  # type: ignore[misc]


class TestMemory:
    def test_construct(self) -> None:
        memory = Memory(
            memory_id="memory_abc",
            scope=MemoryScope.GLOBAL,
        )
        assert memory.memory_id == "memory_abc"
        assert memory.scope == MemoryScope.GLOBAL
        assert memory.entries == ()

    def test_str(self) -> None:
        memory = Memory(memory_id="memory_abc", scope=MemoryScope.GLOBAL)
        assert str(memory) == "memory_abc"

    def test_frozen(self) -> None:
        memory = Memory(memory_id="memory_abc", scope=MemoryScope.GLOBAL)
        with pytest.raises(AttributeError):
            memory.scope = MemoryScope.ENGINE  # type: ignore[misc]
