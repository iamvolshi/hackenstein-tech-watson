"""Tests for planning ordering — dependency semantics and determinism."""

from __future__ import annotations

from erie.investigation import create_investigation
from erie.planning.lifecycle import build_plan, order_steps, plan_result
from erie.planning.models import (
    Plan,
    PlanDependency,
    PlanDependencyKind,
    PlanObjective,
    PlanObjectiveKind,
    PlanPriority,
    PlanStep,
    PlanSummary,
)
from erie.planning.validation import order_step_ids


def _objective() -> PlanObjective:
    return PlanObjective(
        objective_id="objective_resolve_conflict",
        kind=PlanObjectiveKind.RESOLVE_CONFLICT,
    )


def _step(
    step_id: str,
    *,
    deps: tuple[PlanDependency, ...] = (),
    priority: PlanPriority = PlanPriority.MEDIUM,
    priority_value: float = 0.5,
) -> PlanStep:
    return PlanStep(
        step_id=step_id,
        objective=_objective(),
        rationale=f"Rationale for {step_id}.",
        dependencies=deps,
        priority=priority,
        priority_value=priority_value,
        expected_outcome=f"Outcome for {step_id}.",
    )


def _dep(dep_id: str, kind: PlanDependencyKind, target: str) -> PlanDependency:
    return PlanDependency(
        dependency_id=dep_id,
        kind=kind,
        target_step_id=target,
    )


def _plan(*steps: PlanStep) -> Plan:
    inv = create_investigation("case-ordering")
    return Plan(
        plan_id=f"plan_ordering_{len(steps)}",
        investigation_id=inv.investigation_id,
        investigation_canonical_id=inv.canonical_id,
        objectives=(_objective(),),
        steps=steps,
        constraints=(),
        summary=PlanSummary(),
    )


class TestDependencyKinds:
    def test_requires_orders_target_first(self) -> None:
        plan = _plan(
            _step("step_b", deps=(_dep("d1", PlanDependencyKind.REQUIRES, "step_a"),)),
            _step("step_a"),
        )
        ordered, has_cycles = order_step_ids(plan)
        assert has_cycles is False
        assert ordered == ["step_a", "step_b"]

    def test_blocks_orders_target_first(self) -> None:
        plan = _plan(
            _step("step_b", deps=(_dep("d1", PlanDependencyKind.BLOCKS, "step_a"),)),
            _step("step_a"),
        )
        ordered, _ = order_step_ids(plan)
        assert ordered == ["step_a", "step_b"]

    def test_parallel_imposes_no_order(self) -> None:
        plan = _plan(
            _step("step_a", deps=(_dep("d1", PlanDependencyKind.PARALLEL, "step_b"),)),
            _step("step_b"),
        )
        ordered, has_cycles = order_step_ids(plan)
        assert has_cycles is False
        assert set(ordered) == {"step_a", "step_b"}

    def test_optional_softly_orders_target_first(self) -> None:
        plan = _plan(
            _step("step_b", deps=(_dep("d1", PlanDependencyKind.OPTIONAL, "step_a"),)),
            _step("step_a"),
        )
        ordered, _ = order_step_ids(plan)
        assert ordered == ["step_a", "step_b"]


class TestOrdering:
    def test_priority_within_ready_set(self) -> None:
        plan = _plan(
            _step("step_low", priority=PlanPriority.LOW, priority_value=0.1),
            _step("step_high", priority=PlanPriority.CRITICAL, priority_value=0.9),
        )
        ordered, _ = order_step_ids(plan)
        assert ordered == ["step_high", "step_low"]

    def test_dependency_beats_priority(self) -> None:
        # step_low is a dependency of step_high, so it must come first despite
        # lower priority.
        plan = _plan(
            _step("step_high", priority_value=0.9, deps=(_dep("d1", PlanDependencyKind.REQUIRES, "step_low"),)),
            _step("step_low", priority_value=0.1),
        )
        ordered, has_cycles = order_step_ids(plan)
        assert has_cycles is False
        assert ordered == ["step_low", "step_high"]

    def test_cycle_detected(self) -> None:
        plan = _plan(
            _step("step_a", deps=(_dep("d1", PlanDependencyKind.REQUIRES, "step_b"),)),
            _step("step_b", deps=(_dep("d2", PlanDependencyKind.REQUIRES, "step_a"),)),
        )
        ordered, has_cycles = order_step_ids(plan)
        assert has_cycles is True
        assert set(ordered) == {"step_a", "step_b"}

    def test_deterministic_order(self) -> None:
        plan = _plan(
            _step("step_a"),
            _step("step_b"),
            _step("step_c"),
        )
        first, _ = order_step_ids(plan)
        second, _ = order_step_ids(plan)
        assert first == second

    def test_order_steps_returns_immutable_plan(self) -> None:
        plan = _plan(
            _step("step_b", deps=(_dep("d1", PlanDependencyKind.REQUIRES, "step_a"),)),
            _step("step_a"),
        )
        before = [s.step_id for s in plan.steps]
        ordered_plan = order_steps(plan)
        assert [s.step_id for s in ordered_plan.steps] == ["step_a", "step_b"]
        assert [s.step_id for s in plan.steps] == before


class TestBuildPlanOrdering:
    def test_built_plan_is_consistent(self) -> None:
        inv = create_investigation("case-built")
        plan = build_plan(inv)
        result = plan_result(plan)
        assert result.has_cycles is False
        assert result.unresolved_dependencies == ()
        assert len(result.ordered_step_ids) == len(plan.steps)
