"""Tests for investigation models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.investigation.models import (
    CanonicalInvestigation,
    Investigation,
    InvestigationReference,
    InvestigationStatistics,
    InvestigationStatus,
    InvestigationSummary,
    ReferenceKind,
)


class TestInvestigationReference:
    def test_construct(self) -> None:
        ref = InvestigationReference(
            reference_id="ev_123",
            kind=ReferenceKind.EVIDENCE,
            canonical_id="canon_ev_abc",
            description="a piece of evidence",
        )
        assert ref.reference_id == "ev_123"
        assert ref.kind == ReferenceKind.EVIDENCE

    def test_requires_reference_id(self) -> None:
        with pytest.raises(ValueError, match="reference_id is required"):
            InvestigationReference(reference_id="", kind=ReferenceKind.EVIDENCE)

    def test_frozen(self) -> None:
        ref = InvestigationReference(reference_id="x", kind=ReferenceKind.CLAIM)
        with pytest.raises(AttributeError):
            ref.reference_id = "y"  # type: ignore[misc]


class TestInvestigationStatistics:
    def test_defaults(self) -> None:
        stats = InvestigationStatistics()
        assert stats.evidence_count == 0
        assert stats.total_references == 0

    def test_rejects_negative(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            InvestigationStatistics(evidence_count=-1)


class TestInvestigationSummary:
    def test_defaults(self) -> None:
        summary = InvestigationSummary()
        assert summary.status == InvestigationStatus.EMPTY
        assert summary.confidence == 1.0
        assert summary.version == 1

    def test_rejects_confidence_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="confidence"):
            InvestigationSummary(confidence=1.5)
        with pytest.raises(ValueError, match="confidence"):
            InvestigationSummary(confidence=-0.1)

    def test_rejects_invalid_version(self) -> None:
        with pytest.raises(ValueError, match="version"):
            InvestigationSummary(version=0)

    def test_frozen(self) -> None:
        summary = InvestigationSummary(title="test")
        with pytest.raises(AttributeError):
            summary.title = "other"  # type: ignore[misc]


class TestInvestigationStatus:
    def test_all_values(self) -> None:
        assert InvestigationStatus("empty") == InvestigationStatus.EMPTY
        assert InvestigationStatus("building") == InvestigationStatus.BUILDING
        assert InvestigationStatus("complete") == InvestigationStatus.COMPLETE
        assert InvestigationStatus("archived") == InvestigationStatus.ARCHIVED


class TestInvestigation:
    def test_frozen(self) -> None:
        inv = Investigation(investigation_id="inv-1", canonical_id="investigation_abc")
        with pytest.raises(AttributeError):
            inv.investigation_id = "x"  # type: ignore[misc]

    def test_str(self) -> None:
        inv = Investigation(investigation_id="my-investigation", canonical_id="investigation_abc")
        assert str(inv) == "my-investigation"


class TestCanonicalInvestigation:
    def test_construct(self) -> None:
        canonical = CanonicalInvestigation(
            canonical_id="investigation_abc",
            investigation_id="my-investigation",
        )
        assert canonical.canonical_id == "investigation_abc"
        assert canonical.exact_duplicate_of is None

    def test_frozen(self) -> None:
        canonical = CanonicalInvestigation(
            canonical_id="investigation_abc", investigation_id="my-investigation"
        )
        with pytest.raises(AttributeError):
            canonical.investigation_id = "x"  # type: ignore[misc]
