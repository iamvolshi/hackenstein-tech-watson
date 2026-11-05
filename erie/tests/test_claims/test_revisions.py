"""Tests for claim revision history, classification and immutability.

Rules preserved from SHERLOCK (claimEngine.js:15-17,90-101,119-156).
"""

from __future__ import annotations

import pytest

from erie.claims.identity import claim_id
from erie.claims.models import (
    Claim,
    ClaimRevision,
    ClaimStatus,
    RevisionType,
)
from erie.claims.revisions import (
    ClaimRevisionHistory,
    classify_revision_type,
    create_base_revision,
    create_revision,
)

STATEMENT = "All artifacts must declare a provenance chain."


def _make_claim(
    confidence: float = 0.7,
    status: ClaimStatus = ClaimStatus.SUPPORTED,
) -> Claim:
    return Claim(
        claim_id=claim_id(STATEMENT),
        statement=STATEMENT,
        confidence=confidence,
        status=status,
    )


class TestRevisionTypeClassification:
    def test_default_is_updated(self) -> None:
        assert classify_revision_type() == RevisionType.UPDATED

    def test_retired_overrides_all(self) -> None:
        assert classify_revision_type(
            retired=True, merge_into="claim_abc", confidence_changed=True,
            confidence_decreased=True,
        ) == RevisionType.RETIRED

    def test_merge_into(self) -> None:
        assert classify_revision_type(
            merge_into="claim_target"
        ) == RevisionType.MERGED

    def test_corrected_when_confidence_decreases(self) -> None:
        assert classify_revision_type(
            confidence_changed=True, confidence_decreased=True
        ) == RevisionType.CORRECTED

    def test_updated_when_confidence_increases(self) -> None:
        assert classify_revision_type(
            confidence_changed=True, confidence_decreased=False
        ) == RevisionType.UPDATED


class TestBaseRevision:
    def test_is_created_revision_one(self) -> None:
        claim = _make_claim()
        rev = create_base_revision(claim)
        assert rev.revision == 1
        assert rev.revision_type == RevisionType.CREATED
        assert rev.statement == claim.statement
        assert rev.confidence == claim.confidence
        assert rev.status == claim.status
        assert rev.previous_confidence is None
        assert rev.previous_status is None

    def test_evidence_ids_propagated(self) -> None:
        claim = Claim(
            claim_id=claim_id(STATEMENT),
            statement=STATEMENT,
            confidence=0.7,
            status=ClaimStatus.SUPPORTED,
            evidence_ids=("e1", "e2"),
            finding_ids=("f1",),
            questions=("q1",),
        )
        rev = create_base_revision(claim)
        assert rev.evidence_ids == ("e1", "e2")
        assert rev.finding_ids == ("f1",)
        assert rev.questions == ("q1",)


class TestRevisionHistoryImmutability:
    def test_append_returns_new_history(self) -> None:
        claim = _make_claim()
        base = create_base_revision(claim)
        history = ClaimRevisionHistory(claim_id=claim.claim_id, revisions=(base,))
        newer = ClaimRevision(
            revision=2,
            revision_type=RevisionType.UPDATED,
            statement=claim.statement,
            confidence=0.8,
            status=ClaimStatus.CONFIRMED,
            evidence_ids=(),
            finding_ids=(),
            questions=(),
            previous_confidence=claim.confidence,
            previous_status=claim.status,
        )
        history2 = history.append(newer)
        assert history is not history2
        assert len(history) == 1
        assert len(history2) == 2
        assert history2.latest is newer

    def test_append_never_mutates_original(self) -> None:
        claim = _make_claim()
        history = ClaimRevisionHistory(
            claim_id=claim.claim_id,
            revisions=(create_base_revision(claim),),
        )
        before = list(history.revisions)
        new_rev = ClaimRevision(
            revision=2,
            revision_type=RevisionType.UPDATED,
            statement=claim.statement,
            confidence=0.9,
            status=ClaimStatus.CONFIRMED,
            evidence_ids=(),
            finding_ids=(),
            questions=(),
        )
        history.append(new_rev)
        assert list(history.revisions) == before

    def test_latest_is_none_for_empty(self) -> None:
        history = ClaimRevisionHistory(claim_id=claim_id(STATEMENT))
        assert history.latest is None
        assert len(history) == 0

    def test_at_returns_correct_revision(self) -> None:
        claim = _make_claim()
        history = ClaimRevisionHistory(
            claim_id=claim.claim_id,
            revisions=(create_base_revision(claim),),
        )
        first = history.at(1)
        assert first is not None
        assert first.revision == 1
        assert history.at(99) is None

    def test_iterable(self) -> None:
        claim = _make_claim()
        history = ClaimRevisionHistory(
            claim_id=claim.claim_id,
            revisions=(create_base_revision(claim),),
        )
        assert list(history) == list(history.revisions)


class TestCreateRevision:
    def test_increments_revision_number(self) -> None:
        claim = _make_claim(confidence=0.7)
        base = create_base_revision(claim)
        new_rev, _snapshot = create_revision(base, confidence=0.9)
        assert new_rev.revision == 2

    def test_records_previous_confidence_and_status(self) -> None:
        claim = _make_claim(confidence=0.7, status=ClaimStatus.SUPPORTED)
        base = create_base_revision(claim)
        new_rev, snapshot = create_revision(
            base, confidence=0.9,
        )
        assert new_rev.previous_confidence == 0.7
        assert new_rev.previous_status == ClaimStatus.SUPPORTED
        # snapshot captures the new state
        assert snapshot.confidence == 0.9

    def test_decrease_is_corrected(self) -> None:
        claim = _make_claim(confidence=0.9, status=ClaimStatus.CONFIRMED)
        base = create_base_revision(claim)
        new_rev, _ = create_revision(base, confidence=0.4)
        assert new_rev.revision_type == RevisionType.CORRECTED
        assert new_rev.previous_confidence == 0.9

    def test_retire(self) -> None:
        claim = _make_claim()
        base = create_base_revision(claim)
        new_rev, _ = create_revision(base, confidence=0.0, retired=True)
        assert new_rev.revision_type == RevisionType.RETIRED

    def test_merge(self) -> None:
        claim = _make_claim()
        base = create_base_revision(claim)
        new_rev, _ = create_revision(base, merge_into="claim_x")
        assert new_rev.revision_type == RevisionType.MERGED

    @pytest.mark.parametrize(
        "confidence,expected_status",
            [
                (0.85, ClaimStatus.CONFIRMED),
                (0.65, ClaimStatus.SUPPORTED),
                (0.45, ClaimStatus.LIKELY),
                (0.25, ClaimStatus.POSSIBLE),
                (0.1, ClaimStatus.UNKNOWN),
            ],
    )
    def test_status_derived_from_confidence(
        self, confidence: float, expected_status: ClaimStatus
    ) -> None:
        claim = _make_claim()
        base = create_base_revision(claim)
        new_rev, _ = create_revision(base, confidence=confidence)
        assert new_rev.status == expected_status
        assert new_rev.confidence == confidence
