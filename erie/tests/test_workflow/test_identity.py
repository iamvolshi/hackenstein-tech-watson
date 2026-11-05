"""Tests for workflow identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.workflow.exceptions import WorkflowIdentityError
from erie.workflow.identity import (
    WORKFLOW_PREFIX,
    canonical_workflow_id,
    is_workflow_id,
    normalize_plan_id,
    workflow_identity,
)


class TestIsWorkflowId:
    def test_valid_prefix(self) -> None:
        assert is_workflow_id("workflow_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_workflow_id("plan_abc")
        assert not is_workflow_id("execution_abc")
        assert not is_workflow_id("")

    def test_rejects_none(self) -> None:
        assert not is_workflow_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_plan_id("  PLAN_ABC  ") == "plan_abc"

    def test_empty(self) -> None:
        assert normalize_plan_id(None) == ""
        assert normalize_plan_id("") == ""


class TestCanonicalWorkflowId:
    def test_deterministic(self) -> None:
        pid = "plan_abcd1234"
        assert canonical_workflow_id(pid) == canonical_workflow_id(pid)

    def test_different_plans_differ(self) -> None:
        assert canonical_workflow_id("plan_aaa") != canonical_workflow_id("plan_bbb")

    def test_prefix(self) -> None:
        assert canonical_workflow_id("plan_abc").startswith(WORKFLOW_PREFIX)

    def test_rejects_empty(self) -> None:
        with pytest.raises(WorkflowIdentityError, match="required"):
            canonical_workflow_id("")
        with pytest.raises(WorkflowIdentityError, match="required"):
            canonical_workflow_id("   ")

    def test_reproducible_across_calls(self) -> None:
        inv = create_investigation("case-repro")
        plan = build_plan(inv)
        assert canonical_workflow_id(plan.plan_id) == canonical_workflow_id(plan.plan_id)


class TestWorkflowIdentity:
    def test_bundle_fields(self) -> None:
        inv = create_investigation("case-bundle")
        plan = build_plan(inv)
        identity = workflow_identity(plan)
        assert identity.plan_id == plan.plan_id
        assert identity.investigation_id == plan.investigation_id
        assert identity.investigation_canonical_id == plan.investigation_canonical_id
        assert identity.workflow_id == canonical_workflow_id(plan.plan_id)

    def test_rejects_missing_plan_id(self) -> None:
        class _Broken:
            plan_id = ""

        with pytest.raises(WorkflowIdentityError, match="required"):
            workflow_identity(_Broken())  # type: ignore[arg-type]
