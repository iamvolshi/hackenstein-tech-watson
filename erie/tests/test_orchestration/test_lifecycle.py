"""Tests for orchestration lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.orchestration import (
    add_participant,
    add_stage,
    change_state,
    create_identity,
    create_orchestration,
    derive_summary,
    transition,
    validate,
)
from erie.orchestration.exceptions import (
    OrchestrationCompositionError,
    OrchestrationIdentityError,
)
from erie.orchestration.models import (
    Orchestration,
    OrchestrationIdentity,
    OrchestrationParticipant,
    OrchestrationPolicy,
    OrchestrationStage,
    OrchestrationStageKind,
    OrchestrationState,
    OrchestrationSummary,
    OrchestrationTransition,
)
from erie.orchestration.validation import validate_orchestration


def _orchestration() -> Orchestration:
    return create_orchestration("runtime_1", "workflow_1")


def _participant(participant_id: str = "agent_1") -> OrchestrationParticipant:
    return OrchestrationParticipant(participant_id)


def _stage(stage_id: str = "stage_1", kind: OrchestrationStageKind = OrchestrationStageKind.PREPARED) -> OrchestrationStage:
    return OrchestrationStage(stage_id, kind)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("runtime_1", "workflow_1") == create_identity(
            "runtime_1", "workflow_1"
        )

    def test_prefix(self) -> None:
        assert create_identity("runtime_1", "workflow_1").startswith(
            "orchestration_"
        )

    def test_rejects_empty_runtime(self) -> None:
        with pytest.raises(OrchestrationIdentityError, match="required"):
            create_identity("", "workflow_1")


class TestCreateOrchestration:
    def test_creates_orchestration(self) -> None:
        orchestration = _orchestration()
        assert isinstance(orchestration, Orchestration)
        assert orchestration.state == OrchestrationState.CREATED
        assert orchestration.policy == OrchestrationPolicy.SERIAL
        assert orchestration.runtime_id == "runtime_1"
        assert orchestration.workflow_id == "workflow_1"

    def test_deterministic(self) -> None:
        o1 = _orchestration()
        o2 = _orchestration()
        assert o1.orchestration_id == o2.orchestration_id
        assert o1.summary == o2.summary

    def test_rejects_invalid_runtime(self) -> None:
        with pytest.raises(OrchestrationCompositionError, match="runtime_"):
            create_orchestration("workflow_1", "workflow_1")

    def test_rejects_invalid_workflow(self) -> None:
        with pytest.raises(OrchestrationCompositionError, match="workflow_"):
            create_orchestration("runtime_1", "runtime_1")

    def test_rejects_invalid_session(self) -> None:
        with pytest.raises(OrchestrationCompositionError, match="session_"):
            create_orchestration("runtime_1", "workflow_1", session_id="workflow_9")

    def test_rejects_invalid_policy(self) -> None:
        with pytest.raises(OrchestrationCompositionError, match="Invalid policy"):
            create_orchestration(
                "runtime_1",
                "workflow_1",
                policy="bogus",  # type: ignore[arg-type]
            )

    def test_schema_version_two_validation(self) -> None:
        orchestration = create_orchestration(
            "runtime_1", "workflow_1", schema_version=2
        )
        assert orchestration.schema_version == 2
        assert orchestration.orchestration_id != _orchestration().orchestration_id
        assert validate_orchestration(orchestration).valid


class TestAddParticipant:
    def test_adds_participant(self) -> None:
        orchestration = _orchestration()
        updated = add_participant(orchestration, _participant())
        assert len(updated.participants) == 1
        assert updated.summary.participant_count == 1
        assert validate(updated).valid

    def test_replaces_existing(self) -> None:
        orchestration = add_participant(_orchestration(), _participant("agent_1"))
        updated = add_participant(
            orchestration,
            OrchestrationParticipant("agent_1", role="coordinator"),
        )
        assert len(updated.participants) == 1
        assert updated.participants[0].role == "coordinator"

    def test_immutable(self) -> None:
        orchestration = _orchestration()
        add_participant(orchestration, _participant())
        assert len(orchestration.participants) == 0


class TestAddStage:
    def test_adds_stage(self) -> None:
        orchestration = _orchestration()
        updated = add_stage(orchestration, _stage())
        assert len(updated.stages) == 1
        assert updated.current_stage == "stage_1"
        assert updated.summary.stage_count == 1
        assert validate(updated).valid

    def test_duplicate_stage_rejected(self) -> None:
        orchestration = add_stage(_orchestration(), _stage())
        with pytest.raises(OrchestrationCompositionError, match="Duplicate stage_id"):
            add_stage(orchestration, _stage())

    def test_immutable(self) -> None:
        orchestration = _orchestration()
        add_stage(orchestration, _stage())
        assert len(orchestration.stages) == 0
        assert orchestration.current_stage == ""


class TestTransition:
    def test_transitions_between_stages(self) -> None:
        orchestration = add_stage(_orchestration(), _stage("stage_1"))
        orchestration = add_stage(
            orchestration,
            _stage("stage_2", OrchestrationStageKind.COORDINATING),
        )
        updated = transition(orchestration, "stage_2", "stage_1", "restart")
        assert len(updated.transitions) == 1
        assert updated.current_stage == "stage_1"
        assert updated.transitions[0].source_stage == "stage_2"
        assert updated.transitions[0].destination_stage == "stage_1"
        assert updated.summary.transition_count == 1
        assert validate(updated).valid

    def test_transition_requires_current_source(self) -> None:
        orchestration = add_stage(_orchestration(), _stage("stage_1"))
        orchestration = add_stage(
            orchestration,
            _stage("stage_2", OrchestrationStageKind.COORDINATING),
        )
        with pytest.raises(OrchestrationCompositionError, match="current stage"):
            transition(orchestration, "stage_1", "stage_2", "proceed")

    def test_transition_rejects_unresolved_destination(self) -> None:
        orchestration = add_stage(_orchestration(), _stage("stage_1"))
        with pytest.raises(OrchestrationCompositionError, match="does not resolve"):
            transition(orchestration, "stage_1", "stage_9", "proceed")

    def test_transition_rejects_terminal_stage(self) -> None:
        orchestration = add_stage(
            _orchestration(),
            _stage("stage_done", OrchestrationStageKind.COMPLETED),
        )
        orchestration = add_stage(
            orchestration,
            _stage("stage_next", OrchestrationStageKind.COORDINATING),
        )
        orchestration = transition(orchestration, "stage_next", "stage_done", "finish")
        with pytest.raises(OrchestrationCompositionError, match="terminal stage"):
            transition(orchestration, "stage_done", "stage_next", "regress")

    def test_immutable(self) -> None:
        orchestration = add_stage(_orchestration(), _stage("stage_1"))
        orchestration = add_stage(
            orchestration,
            _stage("stage_2", OrchestrationStageKind.COORDINATING),
        )
        transition(orchestration, "stage_2", "stage_1", "restart")
        assert len(orchestration.transitions) == 0
        assert orchestration.current_stage == "stage_2"


class TestChangeState:
    def test_changes_state(self) -> None:
        orchestration = _orchestration()
        updated = change_state(orchestration, OrchestrationState.PREPARED)
        assert updated.state == OrchestrationState.PREPARED
        assert updated.summary.current_state == OrchestrationState.PREPARED

    def test_completes_from_active(self) -> None:
        orchestration = change_state(_orchestration(), OrchestrationState.ACTIVE)
        updated = change_state(orchestration, OrchestrationState.COMPLETED)
        assert updated.state == OrchestrationState.COMPLETED

    def test_rejects_invalid_transition(self) -> None:
        orchestration = _orchestration()
        with pytest.raises(OrchestrationCompositionError, match="Cannot transition"):
            change_state(orchestration, OrchestrationState.COMPLETED)

    def test_terminal_never_regressed(self) -> None:
        orchestration = change_state(
            change_state(_orchestration(), OrchestrationState.ACTIVE),
            OrchestrationState.COMPLETED,
        )
        with pytest.raises(OrchestrationCompositionError, match="terminal"):
            change_state(orchestration, OrchestrationState.ACTIVE)

    def test_immutable(self) -> None:
        orchestration = _orchestration()
        change_state(orchestration, OrchestrationState.PREPARED)
        assert orchestration.state == OrchestrationState.CREATED


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        orchestration = add_participant(_orchestration(), _participant())
        orchestration = add_stage(orchestration, _stage("stage_1"))
        orchestration = change_state(orchestration, OrchestrationState.ACTIVE)
        summary = derive_summary(orchestration)
        assert isinstance(summary, OrchestrationSummary)
        assert summary.participant_count == 1
        assert summary.stage_count == 1
        assert summary.current_stage == "stage_1"
        assert summary.current_state == OrchestrationState.ACTIVE
        assert summary.policy == OrchestrationPolicy.SERIAL

    def test_rejects_none(self) -> None:
        with pytest.raises(OrchestrationCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_orchestration(self) -> None:
        assert validate(_orchestration()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = OrchestrationIdentity(
            orchestration_id=create_identity("runtime_1", "workflow_1"),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        assert validate(identity).valid

    def test_participant(self) -> None:
        assert validate(_participant()).valid

    def test_stage(self) -> None:
        assert validate(_stage()).valid

    def test_transition(self) -> None:
        transition_model = OrchestrationTransition("t1", "stage_1", "stage_2")
        assert validate(transition_model).valid
