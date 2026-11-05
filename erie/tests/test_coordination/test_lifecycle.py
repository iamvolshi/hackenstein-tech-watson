"""Tests for coordination lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.coordination import (
    add_dependency,
    add_member,
    change_state,
    create_coordination,
    create_identity,
    derive_summary,
    update_member,
    validate,
)
from erie.coordination.exceptions import (
    CoordinationCompositionError,
    CoordinationIdentityError,
    CoordinationNotFoundError,
    CoordinationStateError,
)
from erie.coordination.identity import coordination_identity
from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationDependencyKind,
    CoordinationIdentity,
    CoordinationMember,
    CoordinationMemberKind,
    CoordinationObjectiveKind,
    CoordinationRole,
    CoordinationState,
    CoordinationSummary,
)


def _member(member_id: str = "member_1") -> CoordinationMember:
    return CoordinationMember(
        member_id=member_id,
        kind=CoordinationMemberKind.WORKFLOW,
        reference="workflow_1",
    )


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("objective_1") == create_identity("objective_1")

    def test_prefix(self) -> None:
        assert create_identity("objective_1").startswith("coordination_")

    def test_rejects_empty(self) -> None:
        with pytest.raises(CoordinationIdentityError, match="required"):
            create_identity("")


class TestCreateCoordination:
    def test_creates_coordination(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        assert isinstance(coordination, Coordination)
        assert coordination.state == CoordinationState.FORMING
        assert coordination.group.group_id == "group_1"

    def test_deterministic(self) -> None:
        c1 = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        c2 = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        assert c1.coordination_id == c2.coordination_id
        assert c1.summary == c2.summary

    def test_rejects_empty_objective(self) -> None:
        with pytest.raises(CoordinationCompositionError, match="objective id"):
            create_coordination("", CoordinationObjectiveKind.COMPLETE_WORKFLOW)

    def test_objective_recorded(self) -> None:
        coordination = create_coordination(
            "objective_1",
            CoordinationObjectiveKind.STRENGTHEN_CONFIDENCE,
            description="Strengthen confidence.",
        )
        assert coordination.objective.kind == CoordinationObjectiveKind.STRENGTHEN_CONFIDENCE
        assert coordination.objective.description == "Strengthen confidence."


class TestSchemaVersion:
    def test_v2_coordination_validates(self) -> None:
        coordination = create_coordination(
            "objective_1",
            CoordinationObjectiveKind.RESOLVE_INVESTIGATION,
            schema_version=2,
        )
        assert coordination.schema_version == 2
        assert validate(coordination).valid

    def test_v2_identity_bundle_validates(self) -> None:
        identity = coordination_identity("objective_1", schema_version=2)
        assert identity.schema_version == 2
        assert validate(identity).valid


class TestAddMember:
    def test_adds_member(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        updated = add_member(coordination, _member())
        assert len(updated.group.members) == 1
        assert updated.summary.member_count == 1

    def test_replaces_existing(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_1"))
        updated = add_member(
            coordination,
            CoordinationMember(
                member_id="member_1",
                kind=CoordinationMemberKind.STRATEGY,
                reference="strategy_1",
                role=CoordinationRole.PRIMARY,
            ),
        )
        assert len(updated.group.members) == 1
        assert updated.group.members[0].kind == CoordinationMemberKind.STRATEGY

    def test_immutable(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        add_member(coordination, _member())
        assert len(coordination.group.members) == 0

    def test_rejects_none_member(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        with pytest.raises(CoordinationCompositionError, match="None"):
            add_member(coordination, None)  # type: ignore[arg-type]


class TestAddDependency:
    def test_adds_dependency(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_a"))
        coordination = add_member(
            coordination,
            CoordinationMember(
                member_id="member_b",
                kind=CoordinationMemberKind.PLAN,
                reference="plan_1",
            ),
        )
        updated = add_dependency(
            coordination,
            CoordinationDependency(
                dependency_id="dep_1",
                source_member_id="member_b",
                target_member_id="member_a",
                kind=CoordinationDependencyKind.REQUIRES,
            ),
        )
        assert len(updated.dependencies) == 1
        assert updated.summary.dependency_count == 1

    def test_rejects_unknown_source(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_a"))
        with pytest.raises(CoordinationCompositionError, match="not a known member"):
            add_dependency(
                coordination,
                CoordinationDependency(
                    dependency_id="dep_1",
                    source_member_id="member_ghost",
                    target_member_id="member_a",
                    kind=CoordinationDependencyKind.DEPENDS_ON,
                ),
            )

    def test_immutable(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_a"))
        coordination = add_member(
            coordination,
            CoordinationMember(
                member_id="member_b",
                kind=CoordinationMemberKind.PLAN,
                reference="plan_1",
            ),
        )
        before = len(coordination.dependencies)
        add_dependency(
            coordination,
            CoordinationDependency(
                dependency_id="dep_1",
                source_member_id="member_b",
                target_member_id="member_a",
                kind=CoordinationDependencyKind.REQUIRES,
            ),
        )
        assert len(coordination.dependencies) == before


class TestChangeState:
    def test_advances_state(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        updated = change_state(coordination, CoordinationState.ACTIVE)
        assert updated.state == CoordinationState.ACTIVE
        assert updated.summary.overall_state == CoordinationState.ACTIVE

    def test_invalid_transition(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        with pytest.raises(CoordinationStateError, match="not a valid transition"):
            change_state(coordination, CoordinationState.COMPLETE)

    def test_terminal_no_regress(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = change_state(coordination, CoordinationState.CANCELLED)
        with pytest.raises(CoordinationStateError, match="not a valid transition"):
            change_state(coordination, CoordinationState.ACTIVE)

    def test_immutable(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        change_state(coordination, CoordinationState.ACTIVE)
        assert coordination.state == CoordinationState.FORMING


class TestUpdateMember:
    def test_updates_state(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_1"))
        updated = update_member(
            coordination, "member_1", state=CoordinationState.ACTIVE
        )
        target = next(m for m in updated.group.members if m.member_id == "member_1")
        assert target.state == CoordinationState.ACTIVE

    def test_invalid_member_transition(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_1"))
        with pytest.raises(CoordinationStateError, match="not a valid transition"):
            update_member(coordination, "member_1", state=CoordinationState.COMPLETE)

    def test_member_not_found(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        with pytest.raises(CoordinationNotFoundError, match="not found"):
            update_member(coordination, "member_missing", state=CoordinationState.ACTIVE)

    def test_complete_path(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_1"))
        coordination = change_state(coordination, CoordinationState.ACTIVE)
        coordination = update_member(
            coordination, "member_1", state=CoordinationState.ACTIVE
        )
        coordination = update_member(
            coordination, "member_1", state=CoordinationState.COMPLETE
        )
        coordination = change_state(coordination, CoordinationState.COMPLETE)
        assert coordination.summary.completed_members == 1
        assert coordination.summary.overall_state == CoordinationState.COMPLETE
        assert validate(coordination).valid


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        coordination = add_member(coordination, _member("member_1"))
        coordination = add_member(
            coordination,
            CoordinationMember(
                member_id="member_2",
                kind=CoordinationMemberKind.EXECUTION,
                reference="execution_1",
            ),
        )
        coordination = update_member(
            coordination, "member_2", state=CoordinationState.ACTIVE
        )
        coordination = update_member(
            coordination, "member_2", state=CoordinationState.BLOCKED
        )
        summary = derive_summary(coordination)
        assert isinstance(summary, CoordinationSummary)
        assert summary.member_count == 2
        assert summary.blocked_members == 1

    def test_rejects_none(self) -> None:
        with pytest.raises(CoordinationCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_coordination(self) -> None:
        coordination = create_coordination(
            "objective_1", CoordinationObjectiveKind.RESOLVE_INVESTIGATION
        )
        assert validate(coordination).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = CoordinationIdentity(
            coordination_id=create_identity("objective_1"),
            objective_id="objective_1",
        )
        assert validate(identity).valid

    def test_member(self) -> None:
        assert validate(_member()).valid

    def test_dependency(self) -> None:
        dependency = CoordinationDependency(
            dependency_id="d1",
            source_member_id="a",
            target_member_id="b",
            kind=CoordinationDependencyKind.SYNCHRONIZED_WITH,
        )
        assert validate(dependency).valid
