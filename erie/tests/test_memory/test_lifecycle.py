"""Tests for memory lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.memory import (
    add_entry,
    archive_entry,
    change_retention,
    create_identity,
    create_memory,
    derive_summary,
    validate,
)
from erie.memory.exceptions import (
    MemoryCompositionError,
    MemoryIdentityError,
    MemoryNotFoundError,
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
        scope=MemoryScope.PROJECT,
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity(MemoryScope.GLOBAL) == create_identity(MemoryScope.GLOBAL)

    def test_prefix(self) -> None:
        assert create_identity(MemoryScope.GLOBAL).startswith("memory_")

    def test_rejects_invalid_scope(self) -> None:
        with pytest.raises(MemoryIdentityError, match="invalid"):
            create_identity("bogus")  # type: ignore[arg-type]


class TestCreateMemory:
    def test_creates_memory(self) -> None:
        memory = create_memory(MemoryScope.ENGINE)
        assert isinstance(memory, Memory)
        assert memory.scope == MemoryScope.ENGINE
        assert memory.entries == ()

    def test_deterministic(self) -> None:
        m1 = create_memory(MemoryScope.ENGINE)
        m2 = create_memory(MemoryScope.ENGINE)
        assert m1.memory_id == m2.memory_id
        assert m1.summary == m2.summary

    def test_rejects_invalid_scope(self) -> None:
        with pytest.raises(MemoryCompositionError, match="Invalid memory scope"):
            create_memory("bogus")  # type: ignore[arg-type]


class TestSchemaVersionRegression:
    def test_schema_version_two_validates(self) -> None:
        memory = create_memory(MemoryScope.ENGINE, schema_version=2)
        assert memory.schema_version == 2
        assert validate(memory).valid

    def test_schema_version_two_identity(self) -> None:
        v2 = create_memory(MemoryScope.ENGINE, schema_version=2)
        assert v2.memory_id == create_identity(MemoryScope.ENGINE, schema_version=2)

    def test_schema_version_changes_identity(self) -> None:
        v1 = create_memory(MemoryScope.ENGINE)
        v2 = create_memory(MemoryScope.ENGINE, schema_version=2)
        assert v1.memory_id != v2.memory_id

    def test_schema_version_preserved_by_rebuilds(self) -> None:
        memory = create_memory(MemoryScope.PROJECT, schema_version=2)
        memory = add_entry(memory, _entry())
        updated = change_retention(memory, "entry_1", MemoryRetention.PERMANENT)
        assert updated.schema_version == 2
        assert validate(updated).valid


class TestAddEntry:
    def test_adds_entry(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        updated = add_entry(memory, _entry())
        assert len(updated.entries) == 1
        assert updated.summary.total_entries == 1

    def test_replaces_existing(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = add_entry(memory, _entry("entry_1"))
        updated = add_entry(
            memory,
            MemoryEntry(
                entry_id="entry_1",
                kind=MemoryEntryKind.RESOLVED_INVESTIGATION,
                references=(_reference(),),
            ),
        )
        assert len(updated.entries) == 1
        assert updated.entries[0].kind == MemoryEntryKind.RESOLVED_INVESTIGATION

    def test_immutable(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        add_entry(memory, _entry())
        assert len(memory.entries) == 0

    def test_rejects_none_entry(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        with pytest.raises(MemoryCompositionError, match="None"):
            add_entry(memory, None)  # type: ignore[arg-type]


class TestArchiveEntry:
    def test_archives_entry(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = add_entry(memory, _entry())
        updated = archive_entry(memory, "entry_1")
        target = next(e for e in updated.entries if e.entry_id == "entry_1")
        assert target.retention == MemoryRetention.ARCHIVED
        assert updated.summary.archived_entries == 1

    def test_preserves_entry_content(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = add_entry(memory, _entry())
        updated = archive_entry(memory, "entry_1")
        target = next(e for e in updated.entries if e.entry_id == "entry_1")
        assert target.references == _entry().references
        assert target.importance == _entry().importance

    def test_entry_not_found(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        with pytest.raises(MemoryNotFoundError, match="not found"):
            archive_entry(memory, "entry_missing")

    def test_immutable(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = add_entry(memory, _entry())
        archive_entry(memory, "entry_1")
        assert memory.entries[0].retention == MemoryRetention.RETAINED


class TestChangeRetention:
    def test_changes_retention(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = add_entry(memory, _entry())
        updated = change_retention(memory, "entry_1", MemoryRetention.PERMANENT)
        target = next(e for e in updated.entries if e.entry_id == "entry_1")
        assert target.retention == MemoryRetention.PERMANENT
        assert updated.summary.permanent_entries == 1

    def test_rejects_invalid_retention(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        memory = add_entry(memory, _entry())
        with pytest.raises(MemoryCompositionError, match="Invalid retention"):
            change_retention(memory, "entry_1", "bogus")  # type: ignore[arg-type]

    def test_entry_not_found(self) -> None:
        memory = create_memory(MemoryScope.PROJECT)
        with pytest.raises(MemoryNotFoundError, match="not found"):
            change_retention(memory, "nope", MemoryRetention.EXPIRING)


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        memory = create_memory(MemoryScope.ORGANIZATION)
        memory = add_entry(
            memory,
            MemoryEntry(
                entry_id="e1",
                kind=MemoryEntryKind.DECISION,
                references=(_reference(),),
                retention=MemoryRetention.PERMANENT,
                scope=MemoryScope.ORGANIZATION,
            ),
        )
        memory = add_entry(
            memory,
            MemoryEntry(
                entry_id="e2",
                kind=MemoryEntryKind.CANONICAL_ENTITY,
                references=(
                    MemoryReference(
                        reference_id="r2",
                        kind=MemoryReferenceKind.ENTITY,
                        reference="entity_1",
                    ),
                ),
                retention=MemoryRetention.EXPIRING,
                scope=MemoryScope.INVESTIGATION,
            ),
        )
        summary = derive_summary(memory)
        assert isinstance(summary, MemorySummary)
        assert summary.total_entries == 2
        assert summary.permanent_entries == 1
        assert summary.expiring_entries == 1
        distribution = dict(summary.scope_distribution)
        assert distribution[MemoryScope.ORGANIZATION] == 1
        assert distribution[MemoryScope.INVESTIGATION] == 1

    def test_rejects_none(self) -> None:
        with pytest.raises(MemoryCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_memory(self) -> None:
        assert validate(create_memory(MemoryScope.GLOBAL)).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = MemoryIdentity(
            memory_id=create_identity(MemoryScope.GLOBAL),
            scope=MemoryScope.GLOBAL,
        )
        assert validate(identity).valid

    def test_entry(self) -> None:
        assert validate(_entry()).valid

    def test_summary(self) -> None:
        assert validate(derive_summary(create_memory(MemoryScope.GLOBAL))).valid
