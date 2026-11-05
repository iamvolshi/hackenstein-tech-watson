"""Regression tests for strict enum type boundaries on Python 3.11+."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Callable

import pytest

from erie.chronos.models import WorldState
from erie.chronos.validation import (
    WORLD_STATE_TRANSITIONS,
    is_valid_world_state_transition,
    validate_state_transition as validate_chronos_transition,
)
from erie.coordination.models import CoordinationState
from erie.coordination.validation import (
    validate_state_transition as validate_coordination_transition,
)
from erie.execution.models import ExecutionState, ExecutionStep
from erie.execution.validation import (
    validate_state_transition as validate_execution_transition,
)
from erie.objective.models import ObjectiveState
from erie.objective.validation import (
    validate_state_transition as validate_objective_transition,
)
from erie.runtime.models import RuntimeState
from erie.runtime.validation import (
    validate_state_transition as validate_runtime_transition,
)
from erie.session.models import SessionState
from erie.session.validation import (
    validate_state_transition as validate_session_transition,
)
from erie.workflow.models import WorkflowPhase
from erie.workflow.validation import (
    validate_phase_transition as validate_workflow_transition,
)


@pytest.mark.parametrize(
    ("validate", "state"),
    [
        (validate_coordination_transition, next(iter(CoordinationState))),
        (validate_execution_transition, ExecutionState.PENDING),
        (validate_objective_transition, next(iter(ObjectiveState))),
        (validate_runtime_transition, next(iter(RuntimeState))),
        (validate_session_transition, next(iter(SessionState))),
        (validate_workflow_transition, next(iter(WorkflowPhase))),
    ],
)
def test_transition_validators_reject_raw_strings_matching_enum_values(
    validate: Callable[..., Any], state: StrEnum
) -> None:
    raw_value = state.value
    result = validate(raw_value, raw_value)
    assert not result.valid
    assert any(issue.code in {"invalid_state", "invalid_phase"} for issue in result.issues)


def test_chronos_helpers_reject_raw_enum_values_and_empty_transition_tables() -> None:
    raw_state = WorldState.CREATED.value
    assert not is_valid_world_state_transition(raw_state, raw_state)
    result = validate_chronos_transition(
        raw_state,
        raw_state,
        transitions=WORLD_STATE_TRANSITIONS,
    )
    assert not result.valid
    assert any(issue.code == "invalid_state" for issue in result.issues)

    empty = validate_chronos_transition("created", "active", transitions={})
    assert not empty.valid


def test_model_constructor_rejects_raw_string_matching_enum_value() -> None:
    with pytest.raises(ValueError, match="state is invalid"):
        ExecutionStep(
            step_id="step_1",
            state=ExecutionState.PENDING.value,  # type: ignore[arg-type]
        )
