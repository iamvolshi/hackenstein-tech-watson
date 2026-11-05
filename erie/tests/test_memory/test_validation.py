"""Tests for memory validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.memory import create_memory
from erie.memory.identity import canonical_memory_id
from erie.memory.models import (
    Memory,
    MemoryEntry,
    MemoryEntryKind,
    MemoryIdentity,
    MemoryReference,
    MemoryReferenceKind,
    MemoryScope,
    MemorySummary,
)
from erie.memory.validation import (
    ValidationIssue,
    ValidationResult,
    validate_memory,
    validate_memory_entry,
    validate_memory_identity,
    validate_memory_reference,
    validate_memory_summary,
)


def _reference() -> MemoryReference:
    return MemoryReference(
        reference_id="ref_1",
        kind=MemoryReferenceKind.DECISION,
        reference="decision_1",
    )


def _entry(entry_id: str = "entry_1") -> MemoryEntry:
    return MemoryEntry(
        entry_id=entry_id,
        kind=MemoryEntryKind.DECISION,
        references=(_reference(),),
    )


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = MemoryIdentity(
            memory_id=canonical_memory_id(MemoryScope.PROJECT),
            scope=MemoryScope.PROJECT,
        )
        assert validate_memory_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_memory_identity(None).valid

    def test_wrong_memory_id(self) -> None:
        identity = MemoryIdentity(
            memory_id="memory_wrong",
            scope=MemoryScope.PROJECT,
        )
        result = validate_memory_identity(identity)
        assert not result.valid
        assert any(i.code == "memory_id_mismatch" for i in result.issues)


class TestValidateReference:
    def test_valid(self) -> None:
        assert validate_memory_reference(_reference()).valid

    def test_null(self) -> None:
        assert not validate_memory_reference(None).valid

    def test_empty_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            MemoryReference(
                reference_id="r1",
                kind=MemoryReferenceKind.EVIDENCE,
                reference="",
            )


class TestValidateEntry:
    def test_valid(self) -> None:
        assert validate_memory_entry(_entry()).valid

    def test_null(self) -> None:
        assert not validate_memory_entry(None).valid

    def test_empty_references_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="references must not be empty"):
            MemoryEntry(
                entry_id="e1",
                kind=MemoryEntryKind.DECISION,
                references=(),
            )

    def test_duplicate_references_in_entry(self) -> None:
        reference = _reference()
        entry = MemoryEntry(
            entry_id="e1",
            kind=MemoryEntryKind.DECISION,
            references=(reference, reference),
        )
        result = validate_memory_entry(entry)
        assert not result.valid
        assert any(i.code == "duplicate_reference_id" for i in result.issues)


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = MemorySummary(
            memory_id="m1",
            scope=MemoryScope.ENGINE,
            total_entries=3,
            archived_entries=1,
        )
        assert validate_memory_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            MemorySummary(total_entries=-2)


class TestValidateMemory:
    def test_valid_created(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        assert validate_memory(memory).valid

    def test_valid_with_entries(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        from erie.memory import add_entry

        memory = add_entry(memory, _entry())
        assert validate_memory(memory).valid

    def test_null(self) -> None:
        assert not validate_memory(None).valid

    def test_mismatched_memory_id(self) -> None:
        memory = Memory(
            memory_id="memory_wrong",
            scope=MemoryScope.PROJECT,
        )
        result = validate_memory(memory)
        assert not result.valid
        assert any(i.code == "memory_id_mismatch" for i in result.issues)

    def test_duplicate_entries(self) -> None:
        entry = _entry()
        memory = Memory(
            memory_id=canonical_memory_id(MemoryScope.PROJECT),
            scope=MemoryScope.PROJECT,
            entries=(entry, entry),
        )
        result = validate_memory(memory)
        assert not result.valid
        assert any(i.code == "duplicate_entry_id" for i in result.issues)

    def test_summary_consistency(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = Memory(
            memory_id=memory.memory_id,
            scope=memory.scope,
            entries=memory.entries,
            summary=MemorySummary(),
            metadata=memory.metadata,
        )
        result = validate_memory(memory)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
