"""Tests for objective lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.objective import (
    add_dependency,
    change_priority,
    change_state,
    create_identity,
    create_objective,
    derive_summary,
    link_decision,
    link_investigation,
    link_plan,
    link_workflow,
    validate,
)
from erie.objective.exceptions import (
    ObjectiveCompositionError,
    ObjectiveIdentityError,
    ObjectiveStateError,
)
from erie.objective.identity import objective_identity
from erie.objective.models import (
    Objective,
    ObjectiveDependency,
    ObjectiveDependencyKind,
    ObjectiveIdentity,
    ObjectiveKind,
    ObjectivePriority,
    ObjectiveState,
    ObjectiveSummary,
)


def _objective() -> Objective:
    return create_objective("case-1", ObjectiveKind.RESOLVE_INVESTIGATION)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("case-1", ObjectiveKind.RESOLVE_INVESTIGATION) == (
            create_identity("case-1", ObjectiveKind.RESOLVE_INVESTIGATION)
        )

    def test_prefix(self) -> None:
        assert create_identity("case-1", ObjectiveKind.RESOLVE_INVESTIGATION).startswith(
            "objective_"
        )

    def test_rejects_empty_investigation(self) -> None:
        with pytest.raises(ObjectiveIdentityError, match="required"):
            create_identity("", ObjectiveKind.RESOLVE_INVESTIGATION)


class TestCreateObjective:
    def test_creates_objective(self) -> None:
        objective = _objective()
        assert isinstance(objective, Objective)
        assert objective.state == ObjectiveState.DEFINED
        assert objective.priority == ObjectivePriority.MEDIUM

    def test_deterministic(self) -> None:
        o1 = create_objective("case-1", ObjectiveKind.RESOLVE_INVESTIGATION)
        o2 = create_objective("case-1", ObjectiveKind.RESOLVE_INVESTIGATION)
        assert o1.objective_id == o2.objective_id
        assert o1.summary == o2.summary

    def test_rejects_empty_investigation(self) -> None:
        with pytest.raises(ObjectiveCompositionError, match="investigation id"):
            create_objective("", ObjectiveKind.RESOLVE_INVESTIGATION)

    def test_custom_priority(self) -> None:
        objective = create_objective(
            "case-1",
            ObjectiveKind.ESTABLISH_CHRONOLOGY,
            priority=ObjectivePriority.CRITICAL,
        )
        assert objective.priority == ObjectivePriority.CRITICAL


class TestSchemaVersion:
    def test_v2_objective_validates(self) -> None:
        objective = create_objective(
            "case-1", ObjectiveKind.RESOLVE_INVESTIGATION, schema_version=2
        )
        assert objective.schema_version == 2
        assert validate(objective).valid

    def test_v2_identity_bundle_validates(self) -> None:
        identity = objective_identity(
            "case-1", ObjectiveKind.RESOLVE_INVESTIGATION, schema_version=2
        )
        assert identity.schema_version == 2
        assert validate(identity).valid


class TestLinkPlan:
    def test_links_plan(self) -> None:
        objective = link_plan(_objective(), "plan_1")
        assert objective.summary.linked_plan_count == 1

    def test_no_duplicate_reference(self) -> None:
        objective = link_plan(_objective(), "plan_1")
        updated = link_plan(objective, "plan_1")
        assert updated.summary.linked_plan_count == 1

    def test_immutable(self) -> None:
        objective = _objective()
        link_plan(objective, "plan_1")
        assert objective.summary.linked_plan_count == 0


class TestLinkWorkflow:
    def test_links_workflow(self) -> None:
        objective = link_workflow(_objective(), "workflow_1")
        assert objective.summary.linked_workflow_count == 1


class TestLinkDecision:
    def test_links_decision(self) -> None:
        objective = link_decision(_objective(), "decision_1")
        assert objective.summary.linked_decision_count == 1


class TestLinkInvestigation:
    def test_links_investigation(self) -> None:
        objective = link_investigation(_objective(), "investigation_1")
        assert objective.summary.linked_investigation_count == 1


class TestAddDependency:
    def test_adds_dependency(self) -> None:
        objective = _objective()
        updated = add_dependency(
            objective,
            ObjectiveDependency(
                dependency_id="dep_1",
                source_objective_id=objective.objective_id,
                target_objective_id="objective_chrono",
                kind=ObjectiveDependencyKind.REQUIRES,
            ),
        )
        assert len(updated.dependencies) == 1
        assert updated.summary.dependency_count == 1

    def test_rejects_wrong_source(self) -> None:
        objective = _objective()
        with pytest.raises(ObjectiveCompositionError, match="source"):
            add_dependency(
                objective,
                ObjectiveDependency(
                    dependency_id="dep_1",
                    source_objective_id="objective_other",
                    target_objective_id="objective_b",
                    kind=ObjectiveDependencyKind.REQUIRES,
                ),
            )

    def test_rejects_self_dependency(self) -> None:
        objective = _objective()
        with pytest.raises(ObjectiveCompositionError, match="depend on itself"):
            add_dependency(
                objective,
                ObjectiveDependency(
                    dependency_id="dep_1",
                    source_objective_id=objective.objective_id,
                    target_objective_id=objective.objective_id,
                    kind=ObjectiveDependencyKind.REQUIRES,
                ),
            )

    def test_immutable(self) -> None:
        objective = _objective()
        add_dependency(
            objective,
            ObjectiveDependency(
                dependency_id="dep_1",
                source_objective_id=objective.objective_id,
                target_objective_id="objective_b",
                kind=ObjectiveDependencyKind.REQUIRES,
            ),
        )
        assert len(objective.dependencies) == 0


class TestChangeState:
    def test_advances_state(self) -> None:
        objective = _objective()
        updated = change_state(objective, ObjectiveState.ACTIVE)
        assert updated.state == ObjectiveState.ACTIVE
        assert updated.summary.current_state == ObjectiveState.ACTIVE

    def test_invalid_transition(self) -> None:
        objective = _objective()
        with pytest.raises(ObjectiveStateError, match="not a valid transition"):
            change_state(objective, ObjectiveState.ACHIEVED)

    def test_terminal_no_regress(self) -> None:
        objective = _objective()
        objective = change_state(objective, ObjectiveState.CANCELLED)
        with pytest.raises(ObjectiveStateError, match="not a valid transition"):
            change_state(objective, ObjectiveState.ACTIVE)

    def test_immutable(self) -> None:
        objective = _objective()
        change_state(objective, ObjectiveState.ACTIVE)
        assert objective.state == ObjectiveState.DEFINED


class TestChangePriority:
    def test_changes_priority(self) -> None:
        objective = _objective()
        updated = change_priority(objective, ObjectivePriority.CRITICAL)
        assert updated.priority == ObjectivePriority.CRITICAL
        assert updated.summary.priority == ObjectivePriority.CRITICAL


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        objective = _objective()
        objective = link_plan(objective, "plan_1")
        objective = link_workflow(objective, "workflow_1")
        objective = link_decision(objective, "decision_1")
        summary = derive_summary(objective)
        assert isinstance(summary, ObjectiveSummary)
        assert summary.linked_plan_count == 1
        assert summary.linked_workflow_count == 1
        assert summary.linked_decision_count == 1
        assert summary.objective_kind == ObjectiveKind.RESOLVE_INVESTIGATION

    def test_rejects_none(self) -> None:
        with pytest.raises(ObjectiveCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_objective(self) -> None:
        assert validate(_objective()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = ObjectiveIdentity(
            objective_id=create_identity(
                "case-1", ObjectiveKind.RESOLVE_INVESTIGATION
            ),
            investigation_id="case-1",
            objective_kind=ObjectiveKind.RESOLVE_INVESTIGATION,
        )
        assert validate(identity).valid

    def test_reference(self) -> None:
        objective = link_plan(_objective(), "plan_1")
        assert validate(objective.references[0]).valid

    def test_dependency(self) -> None:
        objective = _objective()
        objective = add_dependency(
            objective,
            ObjectiveDependency(
                dependency_id="dep_1",
                source_objective_id=objective.objective_id,
                target_objective_id="objective_b",
                kind=ObjectiveDependencyKind.INDEPENDENT,
            ),
        )
        assert validate(objective.dependencies[0]).valid
