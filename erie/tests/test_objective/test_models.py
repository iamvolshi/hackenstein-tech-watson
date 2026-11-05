"""Tests for objective models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveDependencyKind,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveReference,
    ObjectiveReferenceKind,
    ObjectiveState,
    ObjectiveSummary,
)


class TestObjectiveKind:
    def test_members(self) -> None:
        expected = {
            "resolve_investigation",
            "establish_chronology",
            "corroborate_claim",
            "validate_entity",
            "strengthen_evidence",
            "improve_confidence",
            "complete_workflow",
        }
        assert {k.value for k in ObjectiveKind} == expected


class TestObjectiveReference:
    def test_construct(self) -> None:
        reference = ObjectiveReference(
            reference_id="ref_1",
            kind=ObjectiveReferenceKind.PLAN,
            reference="plan_1",
        )
        assert reference.kind == ObjectiveReferenceKind.PLAN

    def test_rejects_empty_reference_id(self) -> None:
        with pytest.raises(ValueError, match="reference_id is required"):
            ObjectiveReference(
                reference_id="",
                kind=ObjectiveReferenceKind.PLAN,
                reference="r1",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ObjectiveReference(
                reference_id="r1",
                kind="bogus",  # type: ignore[arg-type]
                reference="x",
            )

    def test_frozen(self) -> None:
        reference = ObjectiveReference(
            reference_id="r1",
            kind=ObjectiveReferenceKind.WORKFLOW,
            reference="w1",
        )
        with pytest.raises(AttributeError):
            reference.reference = "w2"  # type: ignore[misc]


class TestObjectiveDependency:
    def test_construct(self) -> None:
        dependency = ObjectiveDependency(
            dependency_id="dep_1",
            source_objective_id="objective_a",
            target_objective_id="objective_b",
            kind=ObjectiveDependencyKind.REQUIRES,
        )
        assert dependency.kind == ObjectiveDependencyKind.REQUIRES

    def test_rejects_empty_source(self) -> None:
        with pytest.raises(ValueError, match="source_objective_id is required"):
            ObjectiveDependency(
                dependency_id="d1",
                source_objective_id="",
                target_objective_id="b",
                kind=ObjectiveDependencyKind.CONTRIBUTES_TO,
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ObjectiveDependency(
                dependency_id="d1",
                source_objective_id="a",
                target_objective_id="b",
                kind="bogus",  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        dependency = ObjectiveDependency(
            dependency_id="d1",
            source_objective_id="a",
            target_objective_id="b",
            kind=ObjectiveDependencyKind.INDEPENDENT,
        )
        with pytest.raises(AttributeError):
            dependency.kind = ObjectiveDependencyKind.REQUIRES  # type: ignore[misc]


class TestObjectiveSummary:
    def test_defaults(self) -> None:
        summary = ObjectiveSummary()
        assert summary.current_state == ObjectiveState.DEFINED
        assert summary.priority == ObjectivePriority.MEDIUM

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ObjectiveSummary(dependency_count=-1)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="current_state"):
            ObjectiveSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = ObjectiveSummary()
        with pytest.raises(AttributeError):
            summary.priority = ObjectivePriority.HIGH  # type: ignore[misc]


class TestObjective:
    def test_construct(self) -> None:
        objective = Objective(
            objective_id="objective_abc",
            investigation_id="case-1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        assert objective.state == ObjectiveState.DEFINED
        assert objective.dependencies == ()

    def test_str(self) -> None:
        objective = Objective(
            objective_id="objective_abc",
            investigation_id="case-1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        assert str(objective) == "objective_abc"

    def test_frozen(self) -> None:
        objective = Objective(
            objective_id="objective_abc",
            investigation_id="case-1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        with pytest.raises(AttributeError):
            objective.state = ObjectiveState.ACTIVE  # type: ignore[misc]
