from backend.arche.behavior import (
    BehaviorActionKind,
    BehaviorCommitmentStatus,
    create_behavior_candidate,
    create_behavior_commitment,
    create_behavior_selection,
)
from backend.arche.execution import (
    EffectKind,
    ExecutionStatus,
    create_effect_record,
    create_execution_attempt,
    create_execution_request,
    create_execution_result,
    create_execution_surface,
    create_execution_trace,
)


def test_surface_creates_request_with_behavior_commitment():
    behavior_candidate = create_behavior_candidate(
        "respond to user",
        action_kind=BehaviorActionKind.RESPOND,
    )
    behavior_selection = create_behavior_selection(behavior_candidate, confidence=0.8)
    behavior_commitment = create_behavior_commitment(
        behavior_selection,
        status=BehaviorCommitmentStatus.COMMITTED,
        reason="safe response selected",
    )
    surface = create_execution_surface(metadata={"mode": "effects"})

    request = surface.request(
        "what effects are attempted",
        behavior_commitment=behavior_commitment,
    )

    assert surface.metadata == {"mode": "effects"}
    assert request.subject == "what effects are attempted"
    assert request.behavior_commitment is behavior_commitment


def test_effect_record_preserves_kind_target_payload_and_metadata():
    effect = create_effect_record(
        "emit response",
        kind=EffectKind.EMIT_RESPONSE,
        target_id="conversation-1",
        payload={"text": "hello"},
        metadata={"source": "test"},
    )

    assert effect.subject == "emit response"
    assert effect.kind == EffectKind.EMIT_RESPONSE
    assert effect.target_id == "conversation-1"
    assert effect.payload == {"text": "hello"}
    assert effect.metadata == {"source": "test"}


def test_attempt_preserves_effect_status_and_reason_without_side_effects():
    effect = create_effect_record(
        "focus paper",
        kind=EffectKind.FOCUS_WORKSPACE,
        target_id="paper-1",
    )

    attempt = create_execution_attempt(
        effect,
        status=ExecutionStatus.ATTEMPTED,
        reason="effect recorded for later runner",
    )

    assert attempt.effect is effect
    assert attempt.status == ExecutionStatus.ATTEMPTED
    assert attempt.reason == "effect recorded for later runner"


def test_result_preserves_attempt_status_and_observed_payload():
    effect = create_effect_record("noop", kind=EffectKind.NOOP)
    attempt = create_execution_attempt(effect, status=ExecutionStatus.SKIPPED)

    result = create_execution_result(
        attempt,
        status=ExecutionStatus.SKIPPED,
        observed={"changed": False},
    )

    assert result.attempt is attempt
    assert result.status == ExecutionStatus.SKIPPED
    assert result.observed == {"changed": False}


def test_trace_accumulates_effects_attempts_and_results_without_executing():
    request = create_execution_request("committed behavior")
    trace = create_execution_trace(
        request=request,
        notes=["records only; performs nothing"],
    )
    effect = create_effect_record(
        "mutate workspace",
        kind=EffectKind.MUTATE_WORKSPACE,
        target_id="paper-2",
        payload={"append": "note"},
    )
    attempt = create_execution_attempt(effect, status=ExecutionStatus.PENDING)
    result = create_execution_result(
        attempt,
        status=ExecutionStatus.PENDING,
        observed={},
    )

    assert trace.add_effect(effect) is effect
    assert trace.add_attempt(attempt) is attempt
    assert trace.add_result(result) is result
    assert trace.effects == [effect]
    assert trace.attempts == [attempt]
    assert trace.results == [result]
    assert trace.notes == ["records only; performs nothing"]


def test_surface_creates_trace_for_request():
    surface = create_execution_surface()
    request = surface.request("execute committed response")
    effect = create_effect_record(
        "emit response",
        kind=EffectKind.EMIT_RESPONSE,
    )

    trace = surface.trace(request, effects=[effect])

    assert trace.request is request
    assert trace.effects == [effect]
    assert trace.attempts == []
    assert trace.results == []


def test_execution_records_are_serializable():
    request = create_execution_request("answer user")
    effect = create_effect_record(
        "answer user",
        kind=EffectKind.EMIT_RESPONSE,
        payload={"text": "yes"},
    )
    attempt = create_execution_attempt(
        effect,
        status=ExecutionStatus.ATTEMPTED,
        reason="attempt record only",
    )
    result = create_execution_result(
        attempt,
        status=ExecutionStatus.SUCCEEDED,
        observed={"delivered": True},
    )
    trace = create_execution_trace(
        request=request,
        effects=[effect],
        attempts=[attempt],
        results=[result],
    )

    assert request.as_dict()["subject"] == "answer user"
    assert effect.as_dict()["kind"] == EffectKind.EMIT_RESPONSE
    assert attempt.as_dict()["effect"]["subject"] == "answer user"
    assert result.as_dict()["observed"] == {"delivered": True}
    assert trace.as_dict()["results"][0]["status"] == ExecutionStatus.SUCCEEDED
