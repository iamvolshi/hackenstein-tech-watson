"""Tests for runtime validation — invariants."""

from __future__ import annotations

from dataclasses import replace

import pytest

from erie.runtime import create_runtime
from erie.runtime.identity import canonical_runtime_id
from erie.runtime.models import (
    Runtime,
    RuntimeContext,
    RuntimeExecution,
    RuntimeIdentity,
    RuntimeSnapshot,
    RuntimeState,
    RuntimeSummary,
)
from erie.runtime.validation import (
    STATE_TRANSITIONS,
    ValidationIssue,
    ValidationResult,
    is_valid_state_transition,
    validate_runtime,
    validate_runtime_context,
    validate_runtime_execution,
    validate_runtime_identity,
    validate_runtime_snapshot,
    validate_runtime_summary,
    validate_state_transition,
)


def _context() -> RuntimeContext:
    return RuntimeContext(
        context_id="ctx_1",
        session_reference="session_1",
        workflow_ids=("workflow_1",),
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
        assert is_valid_state_transition(RuntimeState.INITIALIZING, RuntimeState.READY)
        assert is_valid_state_transition(RuntimeState.READY, RuntimeState.RUNNING)
        assert is_valid_state_transition(RuntimeState.RUNNING, RuntimeState.PAUSED)
        assert is_valid_state_transition(RuntimeState.STOPPING, RuntimeState.STOPPED)

    def test_invalid_transitions(self) -> None:
        assert not is_valid_state_transition(RuntimeState.INITIALIZING, RuntimeState.RUNNING)
        assert not is_valid_state_transition(RuntimeState.STOPPED, RuntimeState.READY)
        assert not is_valid_state_transition(RuntimeState.FAILED, RuntimeState.READY)

    def test_terminal_states_have_no_transitions(self) -> None:
        for state in (RuntimeState.STOPPED, RuntimeState.FAILED):
            assert STATE_TRANSITIONS[state] == frozenset()

    def test_validate_state_transition_invalid(self) -> None:
        result = validate_state_transition(RuntimeState.STOPPED, RuntimeState.READY)
        assert not result.valid
        assert any(i.code == "invalid_transition" for i in result.issues)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = RuntimeIdentity(
            runtime_id=canonical_runtime_id("session_1"),
            session_id="session_1",
        )
        assert validate_runtime_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_runtime_identity(None).valid

    def test_wrong_runtime_id(self) -> None:
        identity = RuntimeIdentity(
            runtime_id="runtime_wrong",
            session_id="session_1",
        )
        result = validate_runtime_identity(identity)
        assert not result.valid
        assert any(i.code == "runtime_id_mismatch" for i in result.issues)


class TestValidateContext:
    def test_valid(self) -> None:
        assert validate_runtime_context(_context()).valid

    def test_null(self) -> None:
        assert not validate_runtime_context(None).valid

    def test_empty_context_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="context_id is required"):
            RuntimeContext(context_id="")


class TestValidateExecution:
    def test_valid(self) -> None:
        execution = RuntimeExecution(execution_id="execution_1")
        assert validate_runtime_execution(execution).valid

    def test_null(self) -> None:
        assert not validate_runtime_execution(None).valid


class TestValidateSnapshot:
    def test_valid(self) -> None:
        snapshot = RuntimeSnapshot(
            snapshot_id="snapshot_1",
            state=RuntimeState.READY,
            context=_context(),
        )
        assert validate_runtime_snapshot(snapshot).valid

    def test_null(self) -> None:
        assert not validate_runtime_snapshot(None).valid


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = RuntimeSummary(
            runtime_id="r1",
            state=RuntimeState.RUNNING,
            execution_count=2,
        )
        assert validate_runtime_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            RuntimeSummary(execution_count=-1)


class TestValidateRuntime:
    def test_valid_created(self) -> None:
        runtime = create_runtime("session_1")
        assert validate_runtime(runtime).valid

    def test_null(self) -> None:
        assert not validate_runtime(None).valid

    def test_mismatched_runtime_id(self) -> None:
        runtime = Runtime(runtime_id="runtime_wrong", session_id="session_1")
        result = validate_runtime(runtime)
        assert not result.valid
        assert any(i.code == "runtime_id_mismatch" for i in result.issues)

    def test_duplicate_executions(self) -> None:
        execution = RuntimeExecution(execution_id="execution_1")
        runtime = create_runtime("session_1")
        runtime = Runtime(
            runtime_id=runtime.runtime_id,
            session_id=runtime.session_id,
            state=runtime.state,
            context=runtime.context,
            executions=(execution, execution),
            snapshots=runtime.snapshots,
            summary=runtime.summary,
        )
        result = validate_runtime(runtime)
        assert not result.valid
        assert any(i.code == "duplicate_execution_id" for i in result.issues)

    def test_execution_workflow_not_in_context(self) -> None:
        runtime = create_runtime("session_1")
        execution = RuntimeExecution(execution_id="execution_1", workflow_id="workflow_ghost")
        runtime = Runtime(
            runtime_id=runtime.runtime_id,
            session_id=runtime.session_id,
            state=runtime.state,
            context=runtime.context,
            executions=(execution,),
            snapshots=runtime.snapshots,
            summary=runtime.summary,
        )
        result = validate_runtime(runtime)
        assert not result.valid
        assert any(i.code == "execution_workflow_not_in_context" for i in result.issues)

    def test_summary_consistency(self) -> None:
        runtime = create_runtime("session_1")
        runtime = Runtime(
            runtime_id=runtime.runtime_id,
            session_id=runtime.session_id,
            state=runtime.state,
            context=runtime.context,
            executions=runtime.executions,
            snapshots=runtime.snapshots,
            summary=RuntimeSummary(),
        )
        result = validate_runtime(runtime)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)


class TestMalformedRuntimeValidation:
    @pytest.mark.parametrize(
        ("field", "value", "issue_code"),
        [
            ("executions", (None,), "missing_execution"),
            ("snapshots", (None,), "missing_snapshot"),
            ("executions", None, "invalid_executions"),
            ("snapshots", None, "invalid_snapshots"),
            ("summary", "invalid", "invalid_summary_type"),
            ("context", "invalid", "invalid_context_type"),
        ],
    )
    def test_malformed_runtime_returns_issues(
        self, field: str, value: object, issue_code: str
    ) -> None:
        runtime = replace(create_runtime("session_1"), **{field: value})
        result = validate_runtime(runtime)
        assert not result.valid
        assert any(issue.code == issue_code for issue in result.issues)

    def test_invalid_context_reference_collection_returns_issue(self) -> None:
        runtime = create_runtime("session_1")
        context = replace(runtime.context, workflow_ids=None)
        result = validate_runtime(replace(runtime, context=context))
        assert not result.valid
        assert any(
            issue.code == "invalid_reference_collection" for issue in result.issues
        )

    def test_non_runtime_value_returns_issue(self) -> None:
        result = validate_runtime("invalid")  # type: ignore[arg-type]
        assert not result.valid
        assert any(issue.code == "invalid_runtime_type" for issue in result.issues)
