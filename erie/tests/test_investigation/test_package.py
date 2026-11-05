"""Tests for the Investigation package — exports and integration.

The Investigation Domain composes the existing engine domains (claims, evidence,
entities, relationships, canon) into a single immutable investigation. It is the
canonical entry point for every ERIE-powered application.

The Investigation Domain is not responsible for ingestion, orchestration,
retrieval, search, or infrastructure. It represents the complete state of an
investigation as a composition of references to the underlying semantic domains.

Identity is deterministic (sha256-derived from investigation_id + schema version;
no UUIDs, no creation timestamps, no storage ids).
"""

from __future__ import annotations

import erie.investigation as inv_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(inv_pkg, "InvestigationIdentity")
        assert hasattr(inv_pkg, "canonical_investigation_id")
        assert hasattr(inv_pkg, "investigation_identity")
        assert hasattr(inv_pkg, "normalize_investigation_id")
        assert hasattr(inv_pkg, "is_investigation_id")
        assert hasattr(inv_pkg, "is_canonical_investigation_id")

    def test_model_exports(self) -> None:
        assert hasattr(inv_pkg, "Investigation")
        assert hasattr(inv_pkg, "CanonicalInvestigation")
        assert hasattr(inv_pkg, "InvestigationReference")
        assert hasattr(inv_pkg, "InvestigationStatistics")
        assert hasattr(inv_pkg, "InvestigationStatus")
        assert hasattr(inv_pkg, "InvestigationSummary")
        assert hasattr(inv_pkg, "ReferenceKind")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(inv_pkg, "create_investigation")
        assert hasattr(inv_pkg, "attach_canon")
        assert hasattr(inv_pkg, "attach_claim")
        assert hasattr(inv_pkg, "attach_entity")
        assert hasattr(inv_pkg, "attach_evidence")
        assert hasattr(inv_pkg, "attach_reference")
        assert hasattr(inv_pkg, "attach_relationship")
        assert hasattr(inv_pkg, "canonicalize_investigation")
        assert hasattr(inv_pkg, "recalculate_statistics")
        assert hasattr(inv_pkg, "update_summary")
        assert hasattr(inv_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(inv_pkg, "ValidationIssue")
        assert hasattr(inv_pkg, "ValidationResult")
        assert hasattr(inv_pkg, "validate_canonical_investigation")
        assert hasattr(inv_pkg, "validate_investigation")
        assert hasattr(inv_pkg, "validate_investigation_identity")
        assert hasattr(inv_pkg, "validate_investigation_reference")
        assert hasattr(inv_pkg, "validate_investigation_statistics")
        assert hasattr(inv_pkg, "validate_investigation_summary")

    def test_contract_exports(self) -> None:
        assert hasattr(inv_pkg, "InvestigationRepository")
        assert hasattr(inv_pkg, "InvestigationValidator")
        assert hasattr(inv_pkg, "InvestigationIdentityProvider")
        assert hasattr(inv_pkg, "get_investigation")
        assert hasattr(inv_pkg, "insert_investigation")
        assert hasattr(inv_pkg, "resolve_investigation")
        assert hasattr(inv_pkg, "upsert_investigation")

    def test_exception_exports(self) -> None:
        assert hasattr(inv_pkg, "InvestigationError")
        assert hasattr(inv_pkg, "InvestigationValidationError")
        assert hasattr(inv_pkg, "InvestigationIdentityError")
        assert hasattr(inv_pkg, "InvestigationCompositionError")
        assert hasattr(inv_pkg, "InvestigationConflictError")
        assert hasattr(inv_pkg, "InvestigationNotFoundError")
        assert hasattr(inv_pkg, "InvestigationStatisticsError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.investigation import (
            attach_claim,
            attach_evidence,
            create_investigation,
            recalculate_statistics,
            validate,
        )

        inv = create_investigation("integration-test")

        inv = attach_evidence(
            inv,
            evidence_id="ev-1",
            description="A recovered document",
        )
        inv = attach_claim(
            inv,
            claim_id="claim-1",
            description="Subject was present",
        )

        inv = recalculate_statistics(inv)
        assert inv.statistics.evidence_count >= 1
        assert inv.statistics.claim_count >= 1

        assert validate(inv).valid
