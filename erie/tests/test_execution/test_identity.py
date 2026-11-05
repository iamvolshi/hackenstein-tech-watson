"""Tests for execution identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.execution.exceptions import ExecutionIdentityError
from erie.execution.identity import (
    EXECUTION_PREFIX,
    canonical_execution_id,
    execution_identity,
    is_execution_id,
    normalize_plan_id,
)
from erie.investigation import create_investigation
from erie.planning import build_plan


class TestIsExecutionId:
    def test_valid_prefix(self) -> None:
        assert is_execution_id("execution_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_execution_id("plan_abc")
        assert not is_execution_id("assessment_abc")
        assert not is_execution_id("")

    def test_rejects_none(self) -> None:
        assert not is_execution_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_plan_id("  PLAN_ABC  ") == "plan_abc"

    def test_empty(self) -> None:
        assert normalize_plan_id(None) == ""
        assert normalize_plan_id("") == ""


class TestCanonicalExecutionId:
    def test_deterministic(self) -> None:
        pid = "plan_abcd1234"
        assert canonical_execution_id(pid) == canonical_execution_id(pid)

    def test_different_plans_differ(self) -> None:
        assert canonical_execution_id("plan_aaa") != canonical_execution_id("plan_bbb")

    def test_prefix(self) -> None:
        assert canonical_execution_id("plan_abc").startswith(EXECUTION_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(ExecutionIdentityError, match="required"):
            canonical_execution_id("")
        with pytest.raises(ExecutionIdentityError, match="required"):
            canonical_execution_id("   ")

    def test_reproducible_across_calls(self) -> None:
        inv = create_investigation("case-repro")
        plan = build_plan(inv)
        assert canonical_execution_id(plan.plan_id) == canonical_execution_id(plan.plan_id)


class TestExecutionIdentity:
    def test_bundle_fields(self) -> None:
        inv = create_investigation("case-bundle")
        plan = build_plan(inv)
        identity = execution_identity(plan)
        assert identity.plan_id == plan.plan_id
        assert identity.investigation_id == plan.investigation_id
        assert identity.investigation_canonical_id == plan.investigation_canonical_id
        assert identity.execution_id == canonical_execution_id(plan.plan_id)

    def test_rejects_missing_plan_id(self) -> None:
        class _Broken:
            plan_id = ""
            investigation_id = "x"
            investigation_canonical_id = "y"

        with pytest.raises(ExecutionIdentityError, match="required"):
            execution_identity(_Broken())  # type: ignore[arg-type]
