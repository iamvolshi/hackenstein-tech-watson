"""Tests for the claim lifecycle (make_claim, update_claim, transitions).

Mirrors SHERLOCK's createClaim/updateClaim idempotency and revision
semantics (claimEngine.js:49-101,111-158).
"""

from __future__ import annotations

import pytest

from erie.claims import make_claim, transition_claim_status, update_claim
from erie.claims.confidence import claim_confidence
from erie.claims.identity import claim_id
from erie.claims.models import (
    Claim,
    ClaimStatus,
    RevisionType,
)
from erie.claims.revisions import create_base_revision
from erie.claims.transitions import TransitionError

STATEMENT = "All services must support graceful shutdown."


class TestMakeClaim:
    def test_deterministic_id(self) -> None:
        claim, _ = make_claim(STATEMENT)
        assert claim.claim_id == claim_id(STATEMENT)

    def test_status_confirmed_from_high_confidence(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.9)
        assert claim.status == ClaimStatus.CONFIRMED

    def test_status_unknown_from_low_confidence(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.05)
        assert claim.status == ClaimStatus.UNKNOWN

    def test_default_confidence(self) -> None:
        claim, factors = make_claim(STATEMENT)
        # SHERLOCK createClaim defaults confidence to 0.5 (no evidence pool);
        # 0.5 >= 0.45 -> likely.
        assert claim.confidence == 0.5
        assert claim.status == ClaimStatus.LIKELY
        assert factors.score == claim.confidence

    def test_computed_confidence_with_evidence(self) -> None:
        claim, factors = make_claim(
            STATEMENT,
            evidence_ids=("e1", "e2"),
            finding_ids=("f1",),
            specialists=("s1", "s2"),
            evidence_weights={"e1": 0.9, "e2": 0.7},
        )
        expected_score, expected_status, expected_factors = claim_confidence(
            ("e1", "e2"), ("f1",), ("s1", "s2"), 0, {"e1": 0.9, "e2": 0.7}
        )
        assert claim.confidence == expected_score
        assert claim.status == expected_status
        assert factors == expected_factors

    def test_revision_is_created(self) -> None:
        claim, _ = make_claim(STATEMENT)
        assert claim.revision_count == 1
        assert claim.current_revision == RevisionType.CREATED

    def test_strips_statement(self) -> None:
        claim, _ = make_claim(f"  {STATEMENT}  ")
        assert claim.statement == STATEMENT.strip()
        assert claim.claim_id == claim_id(STATEMENT.strip())

    def test_short_statement_rejected(self) -> None:
        with pytest.raises(ValueError):
            make_claim("short")

    def test_clamps_confidence(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=1.5)
        assert claim.confidence == 1.0
        assert claim.status == ClaimStatus.CONFIRMED

    def test_returns_factors(self) -> None:
        claim, factors = make_claim(STATEMENT, confidence=0.9)
        assert factors.score == claim.confidence

    def test_metadata_is_detached_from_caller(self) -> None:
        metadata = {"nested": {"values": ["original"]}}
        claim, _ = make_claim(STATEMENT, metadata=metadata)
        metadata["nested"]["values"].append("caller mutation")
        assert claim.metadata == {"nested": {"values": ["original"]}}


class TestUpdateClaim:
    def _base_claim(self, confidence: float = 0.9) -> Claim:
        claim, _ = make_claim(STATEMENT, confidence=confidence)
        return claim

    def test_update_increments_revision_and_snapshots(self) -> None:
        claim = self._base_claim()
        prior = create_base_revision(claim)
        updated, revision, existed = update_claim(claim, prior, confidence=0.4)
        assert existed is False
        assert revision.revision == 2
        assert revision.revision_type == RevisionType.CORRECTED
        assert revision.previous_confidence == 0.9
        assert revision.previous_status == ClaimStatus.CONFIRMED
        assert updated.revision_count == 2
        assert updated.status == ClaimStatus.POSSIBLE  # 0.4 -> possible (>=0.25, <0.45)

    def test_update_increase_is_updated(self) -> None:
        claim = self._base_claim(confidence=0.4)
        prior = create_base_revision(claim)
        updated, revision, _ = update_claim(claim, prior, confidence=0.9)
        assert revision.revision_type == RevisionType.UPDATED
        assert updated.status == ClaimStatus.CONFIRMED

    def test_update_retired(self) -> None:
        claim = self._base_claim()
        prior = create_base_revision(claim)
        updated, revision, _ = update_claim(claim, prior, retired=True)
        assert revision.revision_type == RevisionType.RETIRED

    def test_update_merge(self) -> None:
        claim = self._base_claim()
        prior = create_base_revision(claim)
        updated, revision, _ = update_claim(claim, prior, merge_into="claim_target")
        assert revision.revision_type == RevisionType.MERGED

    def test_update_without_prior_creates_base(self) -> None:
        claim = self._base_claim()
        updated, revision, _ = update_claim(claim, None, confidence=0.4)
        assert revision.revision == 2
        assert revision.previous_confidence == 0.9

    def test_updated_claim_metadata_is_detached(self) -> None:
        claim, _ = make_claim(
            STATEMENT,
            metadata={"nested": {"values": ["original"]}},
        )
        updated, _, _ = update_claim(claim, None, confidence=0.8)
        updated.metadata["nested"]["values"].append("updated mutation")
        assert claim.metadata == {"nested": {"values": ["original"]}}

    def test_update_preserves_statement(self) -> None:
        claim = self._base_claim()
        prior = create_base_revision(claim)
        updated, _, _ = update_claim(claim, prior, confidence=0.8)
        assert updated.statement == claim.statement

    def test_update_preserves_created_at(self) -> None:
        # An update must not reset created_at to the update time: creation
        # is immutable provenance; only updated_at advances.
        claim = self._base_claim()
        prior = create_base_revision(claim)
        updated, _, _ = update_claim(claim, prior, confidence=0.8)
        assert updated.created_at == claim.created_at
        assert updated.updated_at >= claim.created_at

    def test_update_recomputes_confidence_from_evidence(self) -> None:
        claim = self._base_claim()
        prior = create_base_revision(claim)
        updated, revision, _ = update_claim(
            claim,
            prior,
            evidence_ids=("e1", "e2"),
            evidence_weights={"e1": 0.9, "e2": 0.7},
            finding_ids=("f1",),
            specialists=("s1", "s2"),
        )
        expected_score, expected_status, _ = claim_confidence(
            ("e1", "e2"), ("f1",), ("s1", "s2"), 0, {"e1": 0.9, "e2": 0.7}
        )
        assert updated.confidence == expected_score
        assert updated.status == expected_status
        assert revision.confidence == expected_score


class TestTransitionClaimStatus:
    def test_allowed_transition(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.9)
        transitioned = transition_claim_status(claim, ClaimStatus.DISPUTED)
        assert transitioned.status == ClaimStatus.DISPUTED
        assert transitioned.claim_id == claim.claim_id

    def test_disputed_can_go_to_contradicted(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.9)
        disputed = transition_claim_status(claim, ClaimStatus.DISPUTED)
        contradicted = transition_claim_status(disputed, ClaimStatus.CONTRADICTED)
        assert contradicted.status == ClaimStatus.CONTRADICTED

    def test_illegal_transition_raises(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.9)
        # confirmed -> possible is a backward regression (illegal)
        with pytest.raises(TransitionError):
            transition_claim_status(claim, ClaimStatus.POSSIBLE)

    def test_original_unmodified(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.9)
        transition_claim_status(claim, ClaimStatus.DISPUTED)
        assert claim.status == ClaimStatus.CONFIRMED

    def test_self_transition(self) -> None:
        claim, _ = make_claim(STATEMENT, confidence=0.9)
        transitioned = transition_claim_status(claim, ClaimStatus.CONFIRMED)
        assert transitioned.status == ClaimStatus.CONFIRMED


def test_raw_target_status_is_rejected() -> None:
    claim, _ = make_claim(STATEMENT, confidence=0.9)

    with pytest.raises(ValueError, match="ClaimStatus"):
        transition_claim_status(claim, "disputed")  # type: ignore[arg-type]
