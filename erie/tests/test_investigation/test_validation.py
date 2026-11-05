"""Tests for investigation validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.investigation.identity import canonical_investigation_id
from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationReference,
    InvestigationStatistics,
    InvestigationSummary,
    ReferenceKind,
)
from erie.investigation.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canonical_investigation,
    validate_investigation,
    validate_investigation_identity,
    validate_investigation_reference,
    validate_investigation_statistics,
    validate_investigation_summary,
)


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(
            ValidationIssue(code="test", message="fail")
        )
        assert not result.valid
        assert not bool(result)
        assert len(result.issues) == 1


class TestValidateReference:
    def test_valid(self) -> None:
        ref = InvestigationReference(reference_id="ev-1", kind=ReferenceKind.EVIDENCE)
        result = validate_investigation_reference(ref)
        assert result.valid

    def test_null(self) -> None:
        result = validate_investigation_reference(None)
        assert not result.valid

    def test_empty_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference_id is required"):
            InvestigationReference(reference_id="", kind=ReferenceKind.EVIDENCE)


class TestValidateStatistics:
    def test_consistent(self) -> None:
        stats = InvestigationStatistics(
            evidence_count=2,
            claim_count=1,
            entity_count=3,
            relationship_count=0,
            canon_event_count=4,
            total_references=10,
        )
        assert validate_investigation_statistics(stats).valid

    def test_inconsistent_total(self) -> None:
        stats = InvestigationStatistics(
            evidence_count=2,
            total_references=5,
        )
        result = validate_investigation_statistics(stats)
        assert not result.valid
        assert any(i.code == "statistics_total_mismatch" for i in result.issues)

    def test_none_ok(self) -> None:
        assert validate_investigation_statistics(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = InvestigationSummary(title="x", confidence=0.8, version=3)
        assert validate_investigation_summary(summary).valid

    def test_confidence_out_of_range_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="confidence"):
            InvestigationSummary(confidence=1.5)

    def test_invalid_version_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="version"):
            InvestigationSummary(version=0)


class TestValidateIdentity:
    def test_valid(self) -> None:
        from erie.investigation.models import InvestigationIdentity

        identity = InvestigationIdentity(
            investigation_id="my-inv",
            canonical_id=canonical_investigation_id("my-inv"),
        )
        assert validate_investigation_identity(identity).valid

    def test_canonical_id_mismatch(self) -> None:
        from erie.investigation.models import InvestigationIdentity

        identity = InvestigationIdentity(
            investigation_id="my-inv",
            canonical_id="investigation_wrong",
        )
        result = validate_investigation_identity(identity)
        assert not result.valid
        assert any(i.code == "canonical_id_mismatch" for i in result.issues)


class TestValidateInvestigation:
    def test_valid(self) -> None:
        inv = Investigation(
            investigation_id="my-inv",
            canonical_id=canonical_investigation_id("my-inv"),
        )
        assert validate_investigation(inv).valid

    def test_canonical_id_mismatch(self) -> None:
        inv = Investigation(
            investigation_id="my-inv",
            canonical_id="investigation_wrong",
        )
        result = validate_investigation(inv)
        assert not result.valid
        assert any(i.code == "canonical_id_mismatch" for i in result.issues)

    def test_empty_investigation_id(self) -> None:
        inv = Investigation(
            investigation_id="  ",
            canonical_id="investigation_xyz",
        )
        result = validate_investigation(inv)
        assert not result.valid
        assert any(i.code == "invalid_investigation_id" for i in result.issues)


class TestValidateCanonicalInvestigation:
    def test_valid(self) -> None:
        inv = Investigation(
            investigation_id="my-inv",
            canonical_id=canonical_investigation_id("my-inv"),
        )
        canonical = CanonicalInvestigation(
            canonical_id=inv.canonical_id,
            investigation_id="my-inv",
        )
        assert validate_canonical_investigation(canonical).valid

    def test_self_duplicate(self) -> None:
        inv_id = "my-inv"
        cid = canonical_investigation_id(inv_id)
        canonical = CanonicalInvestigation(
            canonical_id=cid,
            investigation_id=inv_id,
            exact_duplicate_of=cid,
        )
        result = validate_canonical_investigation(canonical)
        assert not result.valid
        assert any(i.code == "self_duplicate" for i in result.issues)

    def test_invalid_duplicate_of(self) -> None:
        cid = canonical_investigation_id("my-inv")
        canonical = CanonicalInvestigation(
            canonical_id=cid,
            investigation_id="my-inv",
            exact_duplicate_of="entity_abc",
        )
        result = validate_canonical_investigation(canonical)
        assert not result.valid
        assert any(i.code == "invalid_duplicate_of" for i in result.issues)
