"""Tests for strategy identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.strategy.exceptions import StrategyIdentityError
from erie.strategy.identity import (
    CANDIDATE_PREFIX,
    STRATEGY_PREFIX,
    canonical_candidate_id,
    canonical_strategy_id,
    is_strategy_id,
    normalize_investigation_id,
    normalize_plan_id,
    strategy_identity,
)


class TestIsStrategyId:
    def test_valid_prefix(self) -> None:
        assert is_strategy_id("strategy_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_strategy_id("plan_abc")
        assert not is_strategy_id("workflow_abc")
        assert not is_strategy_id("")

    def test_rejects_none(self) -> None:
        assert not is_strategy_id(None)


class TestNormalize:
    def test_investigation_id(self) -> None:
        assert normalize_investigation_id("  CASE_ABC  ") == "case_abc"

    def test_plan_id(self) -> None:
        assert normalize_plan_id("  PLAN_ABC  ") == "plan_abc"

    def test_empty(self) -> None:
        assert normalize_investigation_id(None) == ""
        assert normalize_plan_id("") == ""


class TestCanonicalStrategyId:
    def test_deterministic(self) -> None:
        iid = "case-abcd1234"
        assert canonical_strategy_id(iid) == canonical_strategy_id(iid)

    def test_different_investigations_differ(self) -> None:
        assert canonical_strategy_id("case_aaa") != canonical_strategy_id("case_bbb")

    def test_prefix(self) -> None:
        assert canonical_strategy_id("case_abc").startswith(STRATEGY_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(StrategyIdentityError, match="required"):
            canonical_strategy_id("")
        with pytest.raises(StrategyIdentityError, match="required"):
            canonical_strategy_id("   ")

    def test_reproducible_across_calls(self) -> None:
        inv = create_investigation("case-repro")
        assert canonical_strategy_id(inv.investigation_id) == canonical_strategy_id(
            inv.investigation_id
        )


class TestCanonicalCandidateId:
    def test_deterministic(self) -> None:
        pid = "plan_abcd1234"
        assert canonical_candidate_id(pid) == canonical_candidate_id(pid)

    def test_prefix(self) -> None:
        assert canonical_candidate_id("plan_abc").startswith(CANDIDATE_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(StrategyIdentityError, match="required"):
            canonical_candidate_id("")


class TestStrategyIdentity:
    def test_bundle_fields(self) -> None:
        inv = create_investigation("case-bundle")
        identity = strategy_identity(inv)
        assert identity.investigation_id == inv.investigation_id
        assert identity.investigation_canonical_id == inv.canonical_id
        assert identity.strategy_id == canonical_strategy_id(inv.investigation_id)

    def test_rejects_missing_investigation_id(self) -> None:
        class _Broken:
            investigation_id = ""
            canonical_id = "investigation_x"

        with pytest.raises(StrategyIdentityError, match="required"):
            strategy_identity(_Broken())  # type: ignore[arg-type]
