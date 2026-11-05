"""Tests for coordination validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.coordination import (
    add_member,
    change_state,
    create_coordination,
    update_member,
)
from erie.coordination.identity import canonical_coordination_id
from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationDependencyKind,
    CoordinationGroup,
    CoordinationIdentity,
    CoordinationMember,
    CoordinationMemberKind,
    CoordinationObjective,
    CoordinationObjectiveKind,
    CoordinationState,
    CoordinationSummary,
)
from erie.coordination.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_state_transition,
    validate_coordination,
    validate_coordination_dependency,
    validate_coordination_group,
    validate_coordination_identity,
    validate_coordination_member,
    validate_coordination_objective,
    validate_coordination_summary,
    validate_state_transition,
)


def _objective() -> CoordinationObjective:
    return CoordinationObjective(
        objective_id="objective_1",
        kind=CoordinationObjectiveKind.RESOLVE_INVESTIGATION,
    )


def _member(member_id: str = "member_1") -> CoordinationMember:
    return CoordinationMember(
        member_id=member_id,
        kind=CoordinationMemberKind.WORKFLOW,
        reference="workflow_1",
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
        assert is_valid_state_transition(CoordinationState.FORMING, CoordinationState.ACTIVE)
        assert is_valid_state_transition(CoordinationState.ACTIVE, CoordinationState.COMPLETE)
        assert is_valid_state_transition(CoordinationState.ACTIVE, CoordinationState.FAILED)
        assert is_valid_state_transition(CoordinationState.ACTIVE, CoordinationState.BLOCKED)

    def test_invalid_transitions(self) -> None:
        assert not is_valid_state_transition(CoordinationState.FORMING, CoordinationState.COMPLETE)
        assert not is_valid_state_transition(CoordinationState.COMPLETE, CoordinationState.ACTIVE)
        assert not is_valid_state_transition(CoordinationState.CANCELLED, CoordinationState.ACTIVE)

    def test_terminal_states_have_no_transitions(self) -> None:
        for state in (
            CoordinationState.COMPLETE,
            CoordinationState.FAILED,
            CoordinationState.CANCELLED,
        ):
            assert STATE_TRANSITIONS[state] == frozenset()

    def test_validate_state_transition_invalid(self) -> None:
        result = validate_state_transition(
            CoordinationState.COMPLETE, CoordinationState.ACTIVE
        )
        assert not result.valid
        assert any(i.code == "invalid_transition" for i in result.issues)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = CoordinationIdentity(
            coordination_id=canonical_coordination_id("objective_1"),
            objective_id="objective_1",
        )
        assert validate_coordination_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_coordination_identity(None).valid

    def test_wrong_coordination_id(self) -> None:
        identity = CoordinationIdentity(
            coordination_id="coordination_wrong",
            objective_id="objective_1",
        )
        result = validate_coordination_identity(identity)
        assert not result.valid
        assert any(i.code == "coordination_id_mismatch" for i in result.issues)


class TestValidateObjective:
    def test_valid(self) -> None:
        assert validate_coordination_objective(_objective()).valid

    def test_null(self) -> None:
        assert not validate_coordination_objective(None).valid


class TestValidateMember:
    def test_valid(self) -> None:
        assert validate_coordination_member(_member()).valid

    def test_null(self) -> None:
        assert not validate_coordination_member(None).valid

    def test_invalid_state_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="state"):
            CoordinationMember(
                member_id="m1",
                kind=CoordinationMemberKind.PLAN,
                reference="r1",
                state="bogus",  # type: ignore[arg-type]
            )


class TestValidateDependency:
    def test_valid(self) -> None:
        dependency = CoordinationDependency(
            dependency_id="d1",
            source_member_id="a",
            target_member_id="b",
            kind=CoordinationDependencyKind.REQUIRES,
        )
        assert validate_coordination_dependency(dependency).valid

    def test_null(self) -> None:
        assert not validate_coordination_dependency(None).valid


class TestValidateGroup:
    def test_valid(self) -> None:
        group = CoordinationGroup(group_id="g1", members=(_member(),))
        assert validate_coordination_group(group).valid

    def test_null(self) -> None:
        assert not validate_coordination_group(None).valid

    def test_duplicate_members(self) -> None:
        member = _member()
        group = CoordinationGroup(group_id="g1", members=(member, member))
        result = validate_coordination_group(group)
        assert not result.valid
        assert any(i.code == "duplicate_member_id" for i in result.issues)


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = CoordinationSummary(
            coordination_id="c1",
            member_count=2,
            overall_state=CoordinationState.ACTIVE,
        )
        assert validate_coordination_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            CoordinationSummary(blocked_members=-1)


class TestValidateCoordination:
    def test_valid_created(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        assert validate_coordination(coordination).valid

    def test_valid_with_members(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member())
        assert validate_coordination(coordination).valid

    def test_null(self) -> None:
        assert not validate_coordination(None).valid

    def test_mismatched_coordination_id(self) -> None:
        coordination = Coordination(
            coordination_id="coordination_wrong",
            objective=_objective(),
            group=CoordinationGroup(group_id="group_1"),
        )
        result = validate_coordination(coordination)
        assert not result.valid
        assert any(i.code == "coordination_id_mismatch" for i in result.issues)

    def test_dependency_unknown_member(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member())
        coordination = Coordination(
            coordination_id=coordination.coordination_id,
            objective=coordination.objective,
            group=coordination.group,
            state=coordination.state,
            dependencies=(
                CoordinationDependency(
                    dependency_id="d1",
                    source_member_id="member_1",
                    target_member_id="member_ghost",
                    kind=CoordinationDependencyKind.REQUIRES,
                ),
            ),
            summary=coordination.summary,
        )
        result = validate_coordination(coordination)
        assert not result.valid
        assert any(i.code == "dependency_unknown_target" for i in result.issues)

    def test_self_dependency(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member())
        coordination = Coordination(
            coordination_id=coordination.coordination_id,
            objective=coordination.objective,
            group=coordination.group,
            state=coordination.state,
            dependencies=(
                CoordinationDependency(
                    dependency_id="d1",
                    source_member_id="member_1",
                    target_member_id="member_1",
                    kind=CoordinationDependencyKind.REQUIRES,
                ),
            ),
            summary=coordination.summary,
        )
        result = validate_coordination(coordination)
        assert not result.valid
        assert any(i.code == "self_dependency" for i in result.issues)

    def test_incomplete_members_on_complete(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member())
        coordination = change_state(coordination, CoordinationState.ACTIVE)
        # The member reaches ACTIVE but not COMPLETE.
        coordination = update_member(
            coordination, "member_1", state=CoordinationState.ACTIVE
        )
        # Force a completion while a member remains non-complete.
        coordination = Coordination(
            coordination_id=coordination.coordination_id,
            objective=coordination.objective,
            group=coordination.group,
            state=CoordinationState.COMPLETE,
            dependencies=coordination.dependencies,
            summary=coordination.summary,
        )
        result = validate_coordination(coordination)
        assert not result.valid
        assert any(i.code == "incomplete_members_on_complete" for i in result.issues)

    def test_summary_consistency(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = Coordination(
            coordination_id=coordination.coordination_id,
            objective=coordination.objective,
            group=coordination.group,
            state=coordination.state,
            dependencies=coordination.dependencies,
            summary=CoordinationSummary(),
        )
        result = validate_coordination(coordination)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
