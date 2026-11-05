"""Tests for the memory package — exports and integration."""

from __future__ import annotations

import erie.memory as memory_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(memory_pkg, "MemoryIdentity")
        assert hasattr(memory_pkg, "canonical_memory_id")
        assert hasattr(memory_pkg, "memory_identity")
        assert hasattr(memory_pkg, "is_memory_id")
        assert hasattr(memory_pkg, "MEMORY_PREFIX")
        assert hasattr(memory_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(memory_pkg, "Memory")
        assert hasattr(memory_pkg, "MemoryScope")
        assert hasattr(memory_pkg, "MemoryRetention")
        assert hasattr(memory_pkg, "MemoryEntry")
        assert hasattr(memory_pkg, "MemoryEntryKind")
        assert hasattr(memory_pkg, "MemoryReference")
        assert hasattr(memory_pkg, "MemoryReferenceKind")
        assert hasattr(memory_pkg, "MemorySummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(memory_pkg, "create_memory")
        assert hasattr(memory_pkg, "create_identity")
        assert hasattr(memory_pkg, "add_entry")
        assert hasattr(memory_pkg, "archive_entry")
        assert hasattr(memory_pkg, "change_retention")
        assert hasattr(memory_pkg, "derive_summary")
        assert hasattr(memory_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(memory_pkg, "ValidationIssue")
        assert hasattr(memory_pkg, "ValidationResult")
        assert hasattr(memory_pkg, "validate_memory")
        assert hasattr(memory_pkg, "validate_memory_entry")
        assert hasattr(memory_pkg, "validate_memory_reference")
        assert hasattr(memory_pkg, "compute_summary")

    def test_contract_exports(self) -> None:
        assert hasattr(memory_pkg, "MemoryEngine")
        assert hasattr(memory_pkg, "MemoryRepository")
        assert hasattr(memory_pkg, "MemoryValidator")
        assert hasattr(memory_pkg, "MemoryIdentityProvider")
        assert hasattr(memory_pkg, "create_memory_for_scope")
        assert hasattr(memory_pkg, "get_memory")
        assert hasattr(memory_pkg, "upsert_memory")

    def test_exception_exports(self) -> None:
        assert hasattr(memory_pkg, "MemoryError")
        assert hasattr(memory_pkg, "MemoryValidationError")
        assert hasattr(memory_pkg, "MemoryIdentityError")
        assert hasattr(memory_pkg, "MemoryCompositionError")
        assert hasattr(memory_pkg, "MemoryNotFoundError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.decision import (
            DecisionChoice,
            DecisionType,
            create_decision,
        )
        from erie.investigation import create_investigation
        from erie.memory import (
            add_entry,
            archive_entry,
            change_retention,
            create_memory,
            derive_summary,
            validate,
        )
        from erie.memory.models import (
            MemoryEntry,
            MemoryEntryKind,
            MemoryReference,
            MemoryReferenceKind,
            MemoryRetention,
            MemoryScope,
        )

        # Build an engine object to remember (a decision).
        decision = create_decision(
            DecisionChoice(
                choice_id="choice_1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="strategy_1",
                rationale="Highest score.",
            )
        )

        memory = create_memory(MemoryScope.ORGANIZATION)

        # Remember the important decision permanently.
        memory = add_entry(
            memory,
            MemoryEntry(
                entry_id="memory_decision",
                kind=MemoryEntryKind.DECISION,
                references=(
                    MemoryReference(
                        reference_id="ref_decision",
                        kind=MemoryReferenceKind.DECISION,
                        reference=decision.decision_id,
                    ),
                ),
                retention=MemoryRetention.PERMANENT,
                scope=MemoryScope.ORGANIZATION,
                importance=0.9,
                description="Canonical strategy-selection decision.",
            ),
        )

        # Remember a resolved investigation as retained.
        inv = create_investigation("case-memory")
        memory = add_entry(
            memory,
            MemoryEntry(
                entry_id="memory_inv",
                kind=MemoryEntryKind.RESOLVED_INVESTIGATION,
                references=(
                    MemoryReference(
                        reference_id="ref_inv",
                        kind=MemoryReferenceKind.INVESTIGATION,
                        reference=inv.canonical_id,
                    ),
                ),
                retention=MemoryRetention.RETAINED,
            ),
        )

        # Archive the resolved investigation entry.
        memory = archive_entry(memory, "memory_inv")

        summary = derive_summary(memory)
        assert summary.total_entries == 2
        assert summary.permanent_entries == 1
        assert summary.archived_entries == 1
        assert validate(memory).valid

        # Retention change never deletes the entry.
        memory = change_retention(memory, "memory_inv", MemoryRetention.RETAINED)
        assert memory.summary.archived_entries == 0
        assert memory.summary.retained_entries == 1
        assert len(memory.entries) == 2
