"""Tests for objective validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.objective import create_objective
from erie.objective.identity import canonical_objective_id
from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveDependencyKind,
    ObjectiveIdentity,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveReference,
    ObjectiveReferenceKind,
    ObjectiveState,
    ObjectiveSummary,
)
from erie.objective.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_state_transition,
    validate_objective,
    validate_objective_dependency,
    validate_objective_identity,
    validate_objective_reference,
    validate_objective_summary,
    validate_state_transition,
)


def _reference() -> ObjectiveReference:
    return ObjectiveReference(
        reference_id="ref_1",
        kind=ObjectiveReferenceKind.PLAN,
        reference="plan_1",
    )


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestStateTransitions:
    def test_valid_transitions(self) -> None:
        assert is_valid_state_transition(ObjectiveState.DEFINED, ObjectiveState.ACTIVE)
        assert is_valid_state_transition(ObjectiveState.ACTIVE, ObjectiveState.ACHIEVED)
        assert is_valid_state_transition(ObjectiveState.ACTIVE, ObjectiveState.FAILED)
        assert is_valid_state_transition(ObjectiveState.ACTIVE, ObjectiveState.BLOCKED)

    def test_invalid_transitions(self) -> None:
        assert not is_valid_state_transition(ObjectiveState.DEFINED, ObjectiveState.ACHIEVED)
        assert not is_valid_state_transition(ObjectiveState.ACHIEVED, ObjectiveState.ACTIVE)
        assert not is_valid_state_transition(ObjectiveState.CANCELLED, ObjectiveState.ACTIVE)

    def test_terminal_states_have_no_transitions(self) -> None:
        for state in (
            ObjectiveState.ACHIEVED,
            ObjectiveState.FAILED,
            ObjectiveState.CANCELLED,
        ):
            assert STATE_TRANSITIONS[state] == frozenset()

    def test_validate_state_transition_invalid(self) -> None:
        result = validate_state_transition(ObjectiveState.ACHIEVED, ObjectiveState.ACTIVE)
        assert not result.valid
        assert any(i.code == "invalid_transition" for i in result.issues)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = ObjectiveIdentity(
            objective_id=canonical_objective_id("case_1", ObjectiveKind.RESOLVE_INVESTIGATION),
            investigation_id="case_1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        assert validate_objective_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_objective_identity(None).valid

    def test_wrong_objective_id(self) -> None:
        identity = ObjectiveIdentity(
            objective_id="objective_wrong",
            investigation_id="case_1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        result = validate_objective_identity(identity)
        assert not result.valid
        assert any(i.code == "objective_id_mismatch" for i in result.issues)


class TestValidateReference:
    def test_valid(self) -> None:
        assert validate_objective_reference(_reference()).valid

    def test_null(self) -> None:
        assert not validate_objective_reference(None).valid


class TestValidateDependency:
    def test_valid(self) -> None:
        dependency = ObjectiveDependency(
            dependency_id="d1",
            source_objective_id="a",
            target_objective_id="b",
            kind=ObjectiveDependencyKind.REQUIRES,
        )
        assert validate_objective_dependency(dependency).valid

    def test_null(self) -> None:
        assert not validate_objective_dependency(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = ObjectiveSummary(
            objective_id="o1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
            current_state=ObjectiveState.ACTIVE,
            priority=ObjectivePriority.HIGH,
        )
        assert validate_objective_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ObjectiveSummary(linked_workflow_count=-1)


class TestValidateObjective:
    def test_valid_created(self) -> None:
        objective = create_objective("case_1", ObjectiveKind.RESOLVE_INVESTIGATION)
        assert validate_objective(objective).valid

    def test_valid_with_links(self) -> None:
        objective = create_objective("case_1", ObjectiveKind.RESOLVE_INVESTIGATION)
        from erie.objective import link_plan

        objective = link_plan(objective, "plan_1")
        assert validate_objective(objective).valid

    def test_null(self) -> None:
        assert not validate_objective(None).valid

    def test_mismatched_objective_id(self) -> None:
        objective = Objective(
            objective_id="objective_wrong",
            investigation_id="case_1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        result = validate_objective(objective)
        assert not result.valid
        assert any(i.code == "objective_id_mismatch" for i in result.issues)

    def test_dependency_source_mismatch(self) -> None:
        objective = create_objective("case_1", ObjectiveKind.RESOLVE_INVESTIGATION)
        objective = Objective(
            objective_id=objective.objective_id,
            investigation_id=objective.investigation_id,
            objective_kind=objective.objective_kind,
            state=objective.state,
            priority=objective.priority,
            dependencies=(
                ObjectiveDependency(
                    dependency_id="d1",
                    source_objective_id="objective_other",
                    target_objective_id="objective_b",
                    kind=ObjectiveDependencyKind.REQUIRES,
                ),
            ),
            references=objective.references,
            summary=objective.summary,
        )
        result = validate_objective(objective)
        assert not result.valid
        assert any(i.code == "dependency_source_mismatch" for i in result.issues)

    def test_self_dependency(self) -> None:
        objective = create_objective("case_1", ObjectiveKind.RESOLVE_INVESTIGATION)
        objective = Objective(
            objective_id=objective.objective_id,
            investigation_id=objective.investigation_id,
            objective_kind=objective.objective_kind,
            state=objective.state,
            priority=objective.priority,
            dependencies=(
                ObjectiveDependency(
                    dependency_id="d1",
                    source_objective_id=objective.objective_id,
                    target_objective_id=objective.objective_id,
                    kind=ObjectiveDependencyKind.REQUIRES,
                ),
            ),
            references=objective.references,
            summary=objective.summary,
        )
        result = validate_objective(objective)
        assert not result.valid
        assert any(i.code == "self_dependency" for i in result.issues)

    def test_duplicate_dependencies(self) -> None:
        objective = create_objective("case_1", ObjectiveKind.RESOLVE_INVESTIGATION)
        dependency = ObjectiveDependency(
            dependency_id="d1",
            source_objective_id=objective.objective_id,
            target_objective_id="objective_b",
            kind=ObjectiveDependencyKind.REQUIRES,
        )
        objective = Objective(
            objective_id=objective.objective_id,
            investigation_id=objective.investigation_id,
            objective_kind=objective.objective_kind,
            state=objective.state,
            priority=objective.priority,
            dependencies=(dependency, dependency),
            references=objective.references,
            summary=objective.summary,
        )
        result = validate_objective(objective)
        assert not result.valid
        assert any(i.code == "duplicate_dependency_id" for i in result.issues)

    def test_summary_consistency(self) -> None:
        objective = create_objective("case_1", ObjectiveKind.RESOLVE_INVESTIGATION)
        objective = Objective(
            objective_id=objective.objective_id,
            investigation_id=objective.investigation_id,
            objective_kind=objective.objective_kind,
            state=objective.state,
            priority=objective.priority,
            dependencies=objective.dependencies,
            references=objective.references,
            summary=ObjectiveSummary(),
        )
        result = validate_objective(objective)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
