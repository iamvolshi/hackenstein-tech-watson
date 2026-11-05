"""Tests for orchestration validation — invariants."""

from __future__ import annotations

import pytest

from erie.orchestration import create_orchestration
from erie.orchestration.identity import canonical_orchestration_id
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
from erie.orchestration.validation import (
    ValidationIssue,
    ValidationResult,
    validate_orchestration,
    validate_orchestration_identity,
    validate_orchestration_participant,
    validate_orchestration_policy,
    validate_orchestration_stage,
    validate_orchestration_summary,
    validate_orchestration_transition,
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


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = OrchestrationIdentity(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        assert validate_orchestration_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_orchestration_identity(None).valid

    def test_invalid_runtime(self) -> None:
        identity = OrchestrationIdentity(
            orchestration_id=canonical_orchestration_id(
                "workflow_1", "workflow_1"
            ),
            runtime_id="workflow_1",
            workflow_id="workflow_1",
        )
        result = validate_orchestration_identity(identity)
        assert not result.valid
        assert any(i.code == "invalid_runtime" for i in result.issues)

    def test_invalid_workflow(self) -> None:
        identity = OrchestrationIdentity(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "runtime_1"
            ),
            runtime_id="runtime_1",
            workflow_id="runtime_1",
        )
        result = validate_orchestration_identity(identity)
        assert not result.valid
        assert any(i.code == "invalid_workflow" for i in result.issues)

    def test_wrong_orchestration_id(self) -> None:
        identity = OrchestrationIdentity(
            orchestration_id="orchestration_wrong",
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        result = validate_orchestration_identity(identity)
        assert not result.valid
        assert any(i.code == "orchestration_id_mismatch" for i in result.issues)


class TestValidateParticipant:
    def test_valid(self) -> None:
        assert validate_orchestration_participant(
            OrchestrationParticipant("agent_1")
        ).valid

    def test_null(self) -> None:
        assert not validate_orchestration_participant(None).valid

    def test_invalid_participant(self) -> None:
        result = validate_orchestration_participant(
            OrchestrationParticipant("objective_1")
        )
        assert not result.valid
        assert any(i.code == "invalid_participant" for i in result.issues)


class TestValidateStage:
    def test_valid(self) -> None:
        stage = OrchestrationStage("stage_1", OrchestrationStageKind.PREPARED)
        assert validate_orchestration_stage(stage).valid

    def test_null(self) -> None:
        assert not validate_orchestration_stage(None).valid

    def test_invalid_kind_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            OrchestrationStage(
                "stage_1", "bogus"  # type: ignore[arg-type]
            )


class TestValidateTransition:
    def test_valid(self) -> None:
        transition = OrchestrationTransition("t1", "stage_1", "stage_2")
        assert validate_orchestration_transition(transition).valid

    def test_null(self) -> None:
        assert not validate_orchestration_transition(None).valid

    def test_self_transition_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="must differ"):
            OrchestrationTransition("t1", "stage_1", "stage_1")


class TestValidatePolicyAndState:
    def test_valid_policy(self) -> None:
        assert validate_orchestration_policy(OrchestrationPolicy.CONSENSUS).valid

    def test_null_policy(self) -> None:
        assert not validate_orchestration_policy(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = OrchestrationSummary(
            orchestration_id="o1",
            participant_count=2,
            stage_count=3,
            transition_count=1,
            current_state=OrchestrationState.ACTIVE,
            policy=OrchestrationPolicy.PARALLEL,
        )
        assert validate_orchestration_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            OrchestrationSummary(transition_count=-1)


class TestValidateOrchestration:
    def test_valid_created(self) -> None:
        orchestration = create_orchestration("runtime_1", "workflow_1")
        assert validate_orchestration(orchestration).valid

    def test_null(self) -> None:
        assert not validate_orchestration(None).valid

    def test_mismatched_orchestration_id(self) -> None:
        orchestration = Orchestration(
            orchestration_id="orchestration_wrong",
            runtime_id="runtime_1",
            workflow_id="workflow_1",
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "orchestration_id_mismatch" for i in result.issues)

    def test_invalid_session(self) -> None:
        orchestration = Orchestration(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
            session_id="workflow_9",
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "invalid_session" for i in result.issues)

    def test_duplicate_participants(self) -> None:
        orchestration = Orchestration(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
            participants=(
                OrchestrationParticipant("agent_1"),
                OrchestrationParticipant("agent_1"),
            ),
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "duplicate_participant" for i in result.issues)

    def test_duplicate_stages(self) -> None:
        stage = OrchestrationStage("stage_1", OrchestrationStageKind.PREPARED)
        orchestration = Orchestration(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
            stages=(stage, stage),
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "duplicate_stage_id" for i in result.issues)

    def test_current_stage_unresolved(self) -> None:
        orchestration = Orchestration(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
            stages=(
                OrchestrationStage("stage_1", OrchestrationStageKind.PREPARED),
            ),
            current_stage="stage_9",
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "current_stage_unresolved" for i in result.issues)

    def test_transition_source_unresolved(self) -> None:
        orchestration = Orchestration(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
            stages=(
                OrchestrationStage("stage_1", OrchestrationStageKind.PREPARED),
                OrchestrationStage("stage_2", OrchestrationStageKind.COORDINATING),
            ),
            current_stage="stage_2",
            transitions=(
                OrchestrationTransition("t1", "stage_9", "stage_2"),
            ),
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "transition_source_unresolved" for i in result.issues)

    def test_terminal_stage_regressed(self) -> None:
        orchestration = Orchestration(
            orchestration_id=canonical_orchestration_id(
                "runtime_1", "workflow_1"
            ),
            runtime_id="runtime_1",
            workflow_id="workflow_1",
            stages=(
                OrchestrationStage("stage_1", OrchestrationStageKind.COMPLETED),
                OrchestrationStage("stage_2", OrchestrationStageKind.COORDINATING),
            ),
            current_stage="stage_2",
            transitions=(
                OrchestrationTransition("t1", "stage_1", "stage_2"),
            ),
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "terminal_stage_regressed" for i in result.issues)

    def test_summary_consistency(self) -> None:
        orchestration = create_orchestration("runtime_1", "workflow_1")
        orchestration = Orchestration(
            orchestration_id=orchestration.orchestration_id,
            runtime_id=orchestration.runtime_id,
            workflow_id=orchestration.workflow_id,
            session_id=orchestration.session_id,
            participants=orchestration.participants,
            stages=orchestration.stages,
            current_stage=orchestration.current_stage,
            transitions=orchestration.transitions,
            state=orchestration.state,
            policy=orchestration.policy,
            summary=OrchestrationSummary(),
        )
        result = validate_orchestration(orchestration)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
