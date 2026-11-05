"""Tests for planning models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.planning.models import (
    Plan,
    PlanConstraint,
    PlanConstraintKind,
    PlanDependency,
    PlanDependencyKind,
    PlanObjective,
    PlanObjectiveKind,
    PlanPriority,
    PlanResult,
    PlanStep,
    PlanSummary,
)


def _objective(kind: PlanObjectiveKind = PlanObjectiveKind.VERIFY_ENTITY) -> PlanObjective:
    return PlanObjective(objective_id="objective_1", kind=kind, description="an objective")


class TestPlanObjective:
    def test_construct(self) -> None:
        objective = _objective()
        assert objective.objective_id == "objective_1"
        assert objective.kind == PlanObjectiveKind.VERIFY_ENTITY

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="objective_id is required"):
            PlanObjective(objective_id="", kind=PlanObjectiveKind.VERIFY_ENTITY)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            PlanObjective(objective_id="o1", kind="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        objective = _objective()
        with pytest.raises(AttributeError):
            objective.description = "changed"  # type: ignore[misc]


class TestPlanDependency:
    def test_construct(self) -> None:
        dep = PlanDependency(
            dependency_id="dep_1",
            kind=PlanDependencyKind.REQUIRES,
            target_step_id="step_a",
        )
        assert dep.kind == PlanDependencyKind.REQUIRES
        assert dep.target_step_id == "step_a"

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="dependency_id is required"):
            PlanDependency(
                dependency_id="",
                kind=PlanDependencyKind.BLOCKS,
                target_step_id="step_a",
            )

    def test_rejects_empty_target(self) -> None:
        with pytest.raises(ValueError, match="target_step_id is required"):
            PlanDependency(
                dependency_id="d1",
                kind=PlanDependencyKind.OPTIONAL,
                target_step_id="",
            )

    def test_frozen(self) -> None:
        dep = PlanDependency(
            dependency_id="d1",
            kind=PlanDependencyKind.PARALLEL,
            target_step_id="step_a",
        )
        with pytest.raises(AttributeError):
            dep.kind = PlanDependencyKind.REQUIRES  # type: ignore[misc]


class TestPlanConstraint:
    def test_construct(self) -> None:
        constraint = PlanConstraint(
            constraint_id="c1",
            kind=PlanConstraintKind.CONFIDENCE_THRESHOLD,
            value=0.5,
        )
        assert constraint.value == 0.5

    def test_rejects_value_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 1\\]"):
            PlanConstraint(
                constraint_id="c1",
                kind=PlanConstraintKind.CONFIDENCE_THRESHOLD,
                value=1.5,
            )

    def test_allows_none_value(self) -> None:
        constraint = PlanConstraint(
            constraint_id="c1", kind=PlanConstraintKind.EVIDENCE_REQUIRED
        )
        assert constraint.value is None

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="constraint_id is required"):
            PlanConstraint(constraint_id="", kind=PlanConstraintKind.EVIDENCE_REQUIRED)

    def test_frozen(self) -> None:
        constraint = PlanConstraint(
            constraint_id="c1", kind=PlanConstraintKind.EVIDENCE_REQUIRED
        )
        with pytest.raises(AttributeError):
            constraint.value = 0.9  # type: ignore[misc]


class TestPlanStep:
    def test_construct(self) -> None:
        step = PlanStep(
            step_id="step_1",
            objective=_objective(),
            rationale="because",
            expected_outcome="done",
        )
        assert step.step_id == "step_1"
        assert step.priority == PlanPriority.MEDIUM
        assert step.priority_value == 0.5

    def test_rejects_empty_step_id(self) -> None:
        with pytest.raises(ValueError, match="step_id is required"):
            PlanStep(step_id="", objective=_objective(), rationale="x")

    def test_rejects_empty_rationale(self) -> None:
        with pytest.raises(ValueError, match="rationale is required"):
            PlanStep(step_id="s1", objective=_objective(), rationale="")

    def test_rejects_priority_value_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="priority_value"):
            PlanStep(step_id="s1", objective=_objective(), rationale="x", priority_value=1.5)

    def test_rejects_invalid_priority(self) -> None:
        with pytest.raises(ValueError, match="priority"):
            PlanStep(
                step_id="s1",
                objective=_objective(),
                rationale="x",
                priority="bogus",  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        step = PlanStep(step_id="s1", objective=_objective(), rationale="x")
        with pytest.raises(AttributeError):
            step.priority = PlanPriority.HIGH  # type: ignore[misc]


class TestPlanSummary:
    def test_construct(self) -> None:
        summary = PlanSummary(
            plan_id="plan_1",
            step_count=3,
            objective_count=2,
            overall_priority=PlanPriority.HIGH,
            ordered=True,
        )
        assert summary.step_count == 3
        assert summary.overall_priority == PlanPriority.HIGH

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            PlanSummary(plan_id="p1", step_count=-1)

    def test_defaults(self) -> None:
        summary = PlanSummary()
        assert summary.step_count == 0
        assert summary.overall_priority == PlanPriority.LOW

    def test_frozen(self) -> None:
        summary = PlanSummary(plan_id="p1")
        with pytest.raises(AttributeError):
            summary.ordered = True  # type: ignore[misc]


class TestPlan:
    def test_construct(self) -> None:
        plan = Plan(
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert plan.plan_id == "plan_abc"
        assert plan.steps == ()
        assert plan.constraints == ()

    def test_str(self) -> None:
        plan = Plan(
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert str(plan) == "plan_abc"

    def test_frozen(self) -> None:
        plan = Plan(
            plan_id="plan_abc",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        with pytest.raises(AttributeError):
            plan.investigation_id = "case-2"  # type: ignore[misc]


class TestPlanResult:
    def test_construct(self) -> None:
        result = PlanResult(
            plan_id="plan_1",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
            ordered_step_ids=("s1", "s2"),
        )
        assert result.ordered_step_ids == ("s1", "s2")
        assert result.has_cycles is False

    def test_defaults(self) -> None:
        result = PlanResult(
            plan_id="plan_1",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        assert result.ordered_step_ids == ()
        assert result.messages == ()

    def test_frozen(self) -> None:
        result = PlanResult(
            plan_id="plan_1",
            investigation_id="case-1",
            investigation_canonical_id="investigation_abc",
        )
        with pytest.raises(AttributeError):
            result.has_cycles = True  # type: ignore[misc]
