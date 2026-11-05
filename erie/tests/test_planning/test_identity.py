"""Tests for planning identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.planning.exceptions import PlanningIdentityError
from erie.planning.identity import (
    PLAN_PREFIX,
    canonical_plan_id,
    is_plan_id,
    normalize_investigation_canonical_id,
    plan_identity,
)


class TestIsPlanId:
    def test_valid_prefix(self) -> None:
        assert is_plan_id("plan_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_plan_id("investigation_abc")
        assert not is_plan_id("assessment_abc")
        assert not is_plan_id("")

    def test_rejects_none(self) -> None:
        assert not is_plan_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_investigation_canonical_id("  INVESTIGATION_ABC  ") == "investigation_abc"

    def test_empty(self) -> None:
        assert normalize_investigation_canonical_id(None) == ""
        assert normalize_investigation_canonical_id("") == ""


class TestCanonicalPlanId:
    def test_deterministic(self) -> None:
        cid = "investigation_abcd1234"
        assert canonical_plan_id(cid) == canonical_plan_id(cid)

    def test_different_investigation_differs(self) -> None:
        assert canonical_plan_id("investigation_aaa") != canonical_plan_id(
            "investigation_bbb"
        )

    def test_prefix(self) -> None:
        assert canonical_plan_id("investigation_abc").startswith(PLAN_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(PlanningIdentityError, match="required"):
            canonical_plan_id("")
        with pytest.raises(PlanningIdentityError, match="required"):
            canonical_plan_id("   ")

    def test_reproducible_across_calls(self) -> None:
        inv = create_investigation("case-repro")
        assert canonical_plan_id(inv.canonical_id) == canonical_plan_id(inv.canonical_id)


class TestPlanIdentity:
    def test_bundle_fields(self) -> None:
        inv = create_investigation("case-bundle")
        identity = plan_identity(inv)
        assert identity.investigation_id == inv.investigation_id
        assert identity.investigation_canonical_id == inv.canonical_id
        assert identity.plan_id == canonical_plan_id(inv.canonical_id)

    def test_rejects_missing_canonical(self) -> None:
        class _Broken:
            investigation_id = "x"
            canonical_id = ""

        with pytest.raises(PlanningIdentityError, match="required"):
            plan_identity(_Broken())  # type: ignore[arg-type]
