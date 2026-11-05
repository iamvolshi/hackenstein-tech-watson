"""Tests for orchestration models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.orchestration.models import (
    Orchestration,
    OrchestrationParticipant,
    OrchestrationParticipantState,
    OrchestrationPolicy,
    OrchestrationResponsibility,
    OrchestrationResponsibilityKind,
    OrchestrationStage,
    OrchestrationStageKind,
    OrchestrationState,
    OrchestrationSummary,
    OrchestrationTransition,
)


class TestOrchestrationState:
    def test_members(self) -> None:
        assert OrchestrationState.CREATED.value == "created"
        assert OrchestrationState.PREPARED.value == "prepared"
        assert OrchestrationState.ACTIVE.value == "active"
        assert OrchestrationState.WAITING.value == "waiting"
        assert OrchestrationState.REVIEWING.value == "reviewing"
        assert OrchestrationState.COMPLETED.value == "completed"
        assert OrchestrationState.FAILED.value == "failed"
        assert OrchestrationState.CANCELLED.value == "cancelled"
        assert len(OrchestrationState) >= 8


class TestOrchestrationPolicy:
    def test_members(self) -> None:
        assert OrchestrationPolicy.SERIAL.value == "serial"
        assert OrchestrationPolicy.PARALLEL.value == "parallel"
        assert OrchestrationPolicy.CONSENSUS.value == "consensus"
        assert OrchestrationPolicy.APPROVAL_REQUIRED.value == "approval_required"
        assert OrchestrationPolicy.INDEPENDENT.value == "independent"
        assert len(OrchestrationPolicy) >= 5


class TestOrchestrationStageKind:
    def test_members(self) -> None:
        assert OrchestrationStageKind.INITIALIZED.value == "initialized"
        assert OrchestrationStageKind.PREPARED.value == "prepared"
        assert OrchestrationStageKind.COORDINATING.value == "coordinating"
        assert OrchestrationStageKind.WAITING.value == "waiting"
        assert OrchestrationStageKind.REVIEWING.value == "reviewing"
        assert OrchestrationStageKind.COMPLETED.value == "completed"
        assert len(OrchestrationStageKind) >= 6


class TestOrchestrationResponsibility:
    def test_construct(self) -> None:
        responsibility = OrchestrationResponsibility(
            "r1", OrchestrationResponsibilityKind.OBJECTIVE, "objective_1"
        )
        assert responsibility.kind == OrchestrationResponsibilityKind.OBJECTIVE

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="responsibility_id is required"):
            OrchestrationResponsibility(
                "", OrchestrationResponsibilityKind.OBJECTIVE, "objective_1"
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            OrchestrationResponsibility(
                "r1", "bogus", "objective_1"  # type: ignore[arg-type]
            )

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            OrchestrationResponsibility(
                "r1", OrchestrationResponsibilityKind.WORKFLOW, ""
            )

    def test_frozen(self) -> None:
        responsibility = OrchestrationResponsibility(
            "r1", OrchestrationResponsibilityKind.SESSION, "session_1"
        )
        with pytest.raises(AttributeError):
            responsibility.reference = "session_2"  # type: ignore[misc]


class TestOrchestrationParticipant:
    def test_construct(self) -> None:
        participant = OrchestrationParticipant("agent_1", role="coordinator")
        assert participant.participation_state == OrchestrationParticipantState.INVITED

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="participant_id is required"):
            OrchestrationParticipant("")

    def test_rejects_empty_role(self) -> None:
        with pytest.raises(ValueError, match="role is required"):
            OrchestrationParticipant("agent_1", role="")

    def test_rejects_invalid_participation_state(self) -> None:
        with pytest.raises(ValueError, match="participation_state"):
            OrchestrationParticipant("agent_1", participation_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        participant = OrchestrationParticipant("agent_1")
        with pytest.raises(AttributeError):
            participant.role = "analyst"  # type: ignore[misc]


class TestOrchestrationStage:
    def test_construct(self) -> None:
        stage = OrchestrationStage("stage_1", OrchestrationStageKind.INITIALIZED)
        assert stage.kind == OrchestrationStageKind.INITIALIZED

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="stage_id is required"):
            OrchestrationStage("", OrchestrationStageKind.PREPARED)

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            OrchestrationStage("stage_1", "bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        stage = OrchestrationStage("stage_1", OrchestrationStageKind.WAITING)
        with pytest.raises(AttributeError):
            stage.kind = OrchestrationStageKind.COMPLETED  # type: ignore[misc]


class TestOrchestrationTransition:
    def test_construct(self) -> None:
        transition = OrchestrationTransition(
            "t1", "stage_1", "stage_2", rationale="proceed"
        )
        assert transition.source_stage == "stage_1"
        assert transition.destination_stage == "stage_2"

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="transition_id is required"):
            OrchestrationTransition("", "stage_1", "stage_2")

    def test_rejects_self_transition(self) -> None:
        with pytest.raises(ValueError, match="must differ"):
            OrchestrationTransition("t1", "stage_1", "stage_1")

    def test_frozen(self) -> None:
        transition = OrchestrationTransition("t1", "stage_1", "stage_2")
        with pytest.raises(AttributeError):
            transition.destination_stage = "stage_3"  # type: ignore[misc]


class TestOrchestrationSummary:
    def test_defaults(self) -> None:
        summary = OrchestrationSummary()
        assert summary.participant_count == 0
        assert summary.stage_count == 0
        assert summary.current_state == OrchestrationState.CREATED
        assert summary.policy == OrchestrationPolicy.SERIAL

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            OrchestrationSummary(participant_count=-1)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="current_state"):
            OrchestrationSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_rejects_invalid_policy(self) -> None:
        with pytest.raises(ValueError, match="policy"):
            OrchestrationSummary(policy="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = OrchestrationSummary()
        with pytest.raises(AttributeError):
            summary.transition_count = 1  # type: ignore[misc]


class TestOrchestration:
    def test_construct(self) -> None:
        orchestration = Orchestration(
            orchestration_id="orchestration_abc",
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        assert orchestration.state == OrchestrationState.CREATED
        assert orchestration.policy == OrchestrationPolicy.SERIAL

    def test_str(self) -> None:
        orchestration = Orchestration(
            orchestration_id="orchestration_abc",
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        assert str(orchestration) == "orchestration_abc"

    def test_frozen(self) -> None:
        orchestration = Orchestration(
            orchestration_id="orchestration_abc",
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        with pytest.raises(AttributeError):
            orchestration.state = OrchestrationState.ACTIVE  # type: ignore[misc]
