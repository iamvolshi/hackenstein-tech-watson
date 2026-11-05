"""Tests for investigation statistics — derived, never authoritative."""

from __future__ import annotations

from erie.investigation.models import (
    InvestigationReference,
    ReferenceKind,
)
from erie.investigation.validation import validate_investigation_statistics


class TestStatisticsDerived:
    def test_counts_match_references(self) -> None:
        refs = (
            InvestigationReference(reference_id="e1", kind=ReferenceKind.EVIDENCE),
            InvestigationReference(reference_id="e2", kind=ReferenceKind.EVIDENCE),
            InvestigationReference(reference_id="c1", kind=ReferenceKind.CLAIM),
            InvestigationReference(reference_id="ent1", kind=ReferenceKind.ENTITY),
            InvestigationReference(reference_id="rel1", kind=ReferenceKind.RELATIONSHIP),
            InvestigationReference(reference_id="evt1", kind=ReferenceKind.CANON),
        )

        from erie.investigation.lifecycle import _compute_statistics

        stats = _compute_statistics(refs)
        assert stats.evidence_count == 2
        assert stats.claim_count == 1
        assert stats.entity_count == 1
        assert stats.relationship_count == 1
        assert stats.canon_event_count == 1
        assert stats.total_references == 6

    def test_empty_references(self) -> None:
        from erie.investigation.lifecycle import _compute_statistics

        stats = _compute_statistics(())
        assert stats.total_references == 0
        assert validate_investigation_statistics(stats).valid
