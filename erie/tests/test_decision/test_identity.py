"""Tests for decision identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.decision.exceptions import DecisionIdentityError
from erie.decision.identity import (
    DECISION_PREFIX,
    canonical_decision_id,
    decision_identity,
    is_decision_id,
    normalize_reference,
)
from erie.decision.models import DecisionType


class TestIsDecisionId:
    def test_valid_prefix(self) -> None:
        assert is_decision_id("decision_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_decision_id("strategy_abc")
        assert not is_decision_id("plan_abc")
        assert not is_decision_id("")

    def test_rejects_none(self) -> None:
        assert not is_decision_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_reference("  STRATEGY_ABC  ") == "strategy_abc"

    def test_empty(self) -> None:
        assert normalize_reference(None) == ""
        assert normalize_reference("") == ""


class TestCanonicalDecisionId:
    def test_deterministic(self) -> None:
        ref = "strategy_abcd1234"
        assert canonical_decision_id(DecisionType.SELECT_STRATEGY, ref) == canonical_decision_id(
            DecisionType.SELECT_STRATEGY, ref
        )

    def test_different_references_differ(self) -> None:
        assert canonical_decision_id(
            DecisionType.SELECT_STRATEGY, "strategy_aaa"
        ) != canonical_decision_id(DecisionType.SELECT_STRATEGY, "strategy_bbb")

    def test_different_types_differ(self) -> None:
        assert canonical_decision_id(
            DecisionType.SELECT_STRATEGY, "s1"
        ) != canonical_decision_id(DecisionType.COMPLETE_STEP, "s1")

    def test_prefix(self) -> None:
        assert canonical_decision_id(
            DecisionType.SELECT_STRATEGY, "strategy_abc"
        ).startswith(DECISION_PREFIX)

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(DecisionIdentityError, match="required"):
            canonical_decision_id(DecisionType.SELECT_STRATEGY, "")

    def test_rejects_invalid_type(self) -> None:
        with pytest.raises(DecisionIdentityError, match="invalid"):
            canonical_decision_id("bogus", "ref")  # type: ignore[arg-type]


class TestDecisionIdentity:
    def test_bundle_fields(self) -> None:
        identity = decision_identity(DecisionType.SELECT_STRATEGY, "strategy_1")
        assert identity.decision_type == DecisionType.SELECT_STRATEGY
        assert identity.selected_reference == "strategy_1"
        assert identity.decision_id == canonical_decision_id(
            DecisionType.SELECT_STRATEGY, "strategy_1"
        )

    def test_reproducible(self) -> None:
        assert decision_identity(DecisionType.ACCEPT_EVIDENCE, "ev_1") == decision_identity(
            DecisionType.ACCEPT_EVIDENCE, "ev_1"
        )
