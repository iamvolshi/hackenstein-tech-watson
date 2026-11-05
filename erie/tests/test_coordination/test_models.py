"""Tests for coordination models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.coordination.models import (
    Coordination,
    CoordinationDependency,
    CoordinationDependencyKind,
    CoordinationGroup,
    CoordinationMember,
    CoordinationMemberKind,
    CoordinationObjective,
    CoordinationObjectiveKind,
    CoordinationRole,
    CoordinationState,
    CoordinationSummary,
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
        role=CoordinationRole.PRIMARY,
    )


class TestCoordinationState:
    def test_members(self) -> None:
        expected = {
            "forming",
            "active",
            "waiting",
            "blocked",
            "complete",
            "failed",
            "cancelled",
        }
        assert {s.value for s in CoordinationState} == expected


class TestCoordinationObjective:
    def test_construct(self) -> None:
        objective = _objective()
        assert objective.objective_id == "objective_1"
        assert objective.kind == CoordinationObjectiveKind.RESOLVE_INVESTIGATION

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="objective_id is required"):
            CoordinationObjective(
                objective_id="", kind=CoordinationObjectiveKind.COMPLETE_WORKFLOW
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            CoordinationObjective(
                objective_id="o1", kind="bogus"  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        objective = _objective()
        with pytest.raises(AttributeError):
            objective.description = "x"  # type: ignore[misc]


class TestCoordinationMember:
    def test_construct(self) -> None:
        member = _member()
        assert member.role == CoordinationRole.PRIMARY
        assert member.state == CoordinationState.FORMING

    def test_rejects_empty_member_id(self) -> None:
        with pytest.raises(ValueError, match="member_id is required"):
            CoordinationMember(
                member_id="",
                kind=CoordinationMemberKind.PLAN,
                reference="plan_1",
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            CoordinationMember(
                member_id="m1",
                kind="bogus",  # type: ignore[arg-type]
                reference="r1",
            )

    def test_rejects_invalid_role(self) -> None:
        with pytest.raises(ValueError, match="role"):
            CoordinationMember(
                member_id="m1",
                kind=CoordinationMemberKind.PLAN,
                reference="r1",
                role="bogus",  # type: ignore[arg-type]
            )

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="state"):
            CoordinationMember(
                member_id="m1",
                kind=CoordinationMemberKind.PLAN,
                reference="r1",
                state="bogus",  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        member = _member()
        with pytest.raises(AttributeError):
            member.state = CoordinationState.ACTIVE  # type: ignore[misc]


class TestCoordinationDependency:
    def test_construct(self) -> None:
        dependency = CoordinationDependency(
            dependency_id="dep_1",
            source_member_id="member_a",
            target_member_id="member_b",
            kind=CoordinationDependencyKind.REQUIRES,
        )
        assert dependency.kind == CoordinationDependencyKind.REQUIRES

    def test_rejects_empty_source(self) -> None:
        with pytest.raises(ValueError, match="source_member_id is required"):
            CoordinationDependency(
                dependency_id="d1",
                source_member_id="",
                target_member_id="b",
                kind=CoordinationDependencyKind.DEPENDS_ON,
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            CoordinationDependency(
                dependency_id="d1",
                source_member_id="a",
                target_member_id="b",
                kind="bogus",  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        dependency = CoordinationDependency(
            dependency_id="d1",
            source_member_id="a",
            target_member_id="b",
            kind=CoordinationDependencyKind.INDEPENDENT,
        )
        with pytest.raises(AttributeError):
            dependency.kind = CoordinationDependencyKind.REQUIRES  # type: ignore[misc]


class TestCoordinationGroup:
    def test_construct(self) -> None:
        group = CoordinationGroup(group_id="group_1", members=(_member(),))
        assert len(group.members) == 1

    def test_rejects_empty_group_id(self) -> None:
        with pytest.raises(ValueError, match="group_id is required"):
            CoordinationGroup(group_id="")

    def test_frozen(self) -> None:
        group = CoordinationGroup(group_id="g1")
        with pytest.raises(AttributeError):
            group.members = ()  # type: ignore[misc]


class TestCoordinationSummary:
    def test_defaults(self) -> None:
        summary = CoordinationSummary()
        assert summary.member_count == 0
        assert summary.overall_state == CoordinationState.FORMING

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            CoordinationSummary(member_count=-1)

    def test_frozen(self) -> None:
        summary = CoordinationSummary()
        with pytest.raises(AttributeError):
            summary.overall_state = CoordinationState.ACTIVE  # type: ignore[misc]


class TestCoordination:
    def test_construct(self) -> None:
        coordination = Coordination(
            coordination_id="coordination_abc",
            objective=_objective(),
            group=CoordinationGroup(group_id="group_1"),
        )
        assert coordination.state == CoordinationState.FORMING
        assert coordination.dependencies == ()

    def test_str(self) -> None:
        coordination = Coordination(
            coordination_id="coordination_abc",
            objective=_objective(),
            group=CoordinationGroup(group_id="group_1"),
        )
        assert str(coordination) == "coordination_abc"

    def test_frozen(self) -> None:
        coordination = Coordination(
            coordination_id="coordination_abc",
            objective=_objective(),
            group=CoordinationGroup(group_id="group_1"),
        )
        with pytest.raises(AttributeError):
            coordination.state = CoordinationState.ACTIVE  # type: ignore[misc]
