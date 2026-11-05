"""Tests for workflow models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.investigation import create_investigation
from erie.planning import build_plan
from erie.workflow.models import (
    Workflow,
    WorkflowHistory,
    WorkflowPhase,
    WorkflowProgress,
    WorkflowState,
    WorkflowSummary,
)


class TestWorkflowPhase:
    def test_members(self) -> None:
        expected = {
            "planned",
            "ready",
            "executing",
            "paused",
            "completed",
            "failed",
            "cancelled",
        }
        assert {p.value for p in WorkflowPhase} == expected


class TestWorkflowState:
    def test_every_state_maps_to_a_phase(self) -> None:
        from erie.workflow.validation import STATE_TO_PHASE

        assert set(STATE_TO_PHASE) == set(WorkflowState)


class TestWorkflowHistory:
    def test_construct(self) -> None:
        entry = WorkflowHistory(
            entry_id="history_1",
            phase=WorkflowPhase.PLANNED,
            state=WorkflowState.CREATED,
            description="created",
            marker="caller-marker",
        )
        assert entry.entry_id == "history_1"
        assert entry.marker == "caller-marker"

    def test_rejects_empty_entry_id(self) -> None:
        with pytest.raises(ValueError, match="entry_id is required"):
            WorkflowHistory(
                entry_id="",
                phase=WorkflowPhase.PLANNED,
                state=WorkflowState.CREATED,
            )

    def test_rejects_invalid_phase(self) -> None:
        with pytest.raises(ValueError, match="phase"):
            WorkflowHistory(
                entry_id="h1",
                phase="bogus",  # type: ignore[arg-type]
                state=WorkflowState.CREATED,
            )

    def test_frozen(self) -> None:
        entry = WorkflowHistory(
            entry_id="h1",
            phase=WorkflowPhase.PLANNED,
            state=WorkflowState.CREATED,
        )
        with pytest.raises(AttributeError):
            entry.marker = "x"  # type: ignore[misc]


class TestWorkflowProgress:
    def test_defaults(self) -> None:
        progress = WorkflowProgress()
        assert progress.completion_percentage == 0.0
        assert progress.total_steps == 0

    def test_rejects_percentage_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="in \\[0, 100\\]"):
            WorkflowProgress(completion_percentage=101.0)

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            WorkflowProgress(completed_steps=-1)

    def test_frozen(self) -> None:
        progress = WorkflowProgress()
        with pytest.raises(AttributeError):
            progress.total_steps = 3  # type: ignore[misc]


class TestWorkflowSummary:
    def test_defaults(self) -> None:
        summary = WorkflowSummary()
        assert summary.phase == WorkflowPhase.PLANNED
        assert summary.state == WorkflowState.CREATED
        assert summary.has_execution is False

    def test_rejects_invalid_phase(self) -> None:
        with pytest.raises(ValueError, match="phase"):
            WorkflowSummary(phase="bogus")  # type: ignore[arg-type]

    def test_rejects_invalid_execution_state(self) -> None:
        with pytest.raises(ValueError, match="execution_state"):
            WorkflowSummary(execution_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = WorkflowSummary()
        with pytest.raises(AttributeError):
            summary.phase = WorkflowPhase.READY  # type: ignore[misc]


class TestWorkflow:
    def test_construct(self) -> None:
        inv = create_investigation("case-wf")
        plan = build_plan(inv)
        workflow = Workflow(
            workflow_id="workflow_abc",
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            plan=plan,
        )
        assert workflow.workflow_id == "workflow_abc"
        assert workflow.execution is None
        assert workflow.phase == WorkflowPhase.PLANNED

    def test_str(self) -> None:
        inv = create_investigation("case-wf")
        plan = build_plan(inv)
        workflow = Workflow(
            workflow_id="workflow_abc",
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            plan=plan,
        )
        assert str(workflow) == "workflow_abc"

    def test_frozen(self) -> None:
        inv = create_investigation("case-wf")
        plan = build_plan(inv)
        workflow = Workflow(
            workflow_id="workflow_abc",
            plan_id=plan.plan_id,
            investigation_id=plan.investigation_id,
            investigation_canonical_id=plan.investigation_canonical_id,
            plan=plan,
        )
        with pytest.raises(AttributeError):
            workflow.phase = WorkflowPhase.READY  # type: ignore[misc]
