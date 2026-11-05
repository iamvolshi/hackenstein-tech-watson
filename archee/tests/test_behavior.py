from backend.arche.behavior import (
    BehaviorActionKind,
    BehaviorCommitmentStatus,
    BehaviorSelectionReason,
    create_behavior_candidate,
    create_behavior_commitment,
    create_behavior_request,
    create_behavior_selection,
    create_behavior_surface,
    create_behavior_trace,
)
from backend.arche.attention_surface import (
    AttentionSelectionReason,
    create_attention_candidate,
    create_attention_selection,
)


def test_surface_creates_request_with_attention_selection():
    attention_candidate = create_attention_candidate("repair note", weight=0.8)
    attention_selection = create_attention_selection(
        attention_candidate,
        reason=AttentionSelectionReason.IMPORTANCE,
        confidence=0.7,
    )
    surface = create_behavior_surface(metadata={"mode": "commitment"})

    request = surface.request(
        "what becomes committed action",
        attention_selection=attention_selection,
    )

    assert surface.metadata == {"mode": "commitment"}
    assert request.subject == "what becomes committed action"
    assert request.attention_selection is attention_selection


def test_candidate_preserves_action_kind_weight_target_and_reasons():
    candidate = create_behavior_candidate(
        "focus repair paper",
        action_kind=BehaviorActionKind.FOCUS_WORKSPACE,
        target_id="paper-1",
        weight=0.9,
        reasons=[BehaviorSelectionReason.ATTENTION_SELECTION],
    )

    assert candidate.subject == "focus repair paper"
    assert candidate.action_kind == BehaviorActionKind.FOCUS_WORKSPACE
    assert candidate.target_id == "paper-1"
    assert candidate.weight == 0.9
    assert candidate.reasons == [BehaviorSelectionReason.ATTENTION_SELECTION]


def test_selection_preserves_candidate_reason_and_confidence():
    candidate = create_behavior_candidate(
        "respond to user",
        action_kind=BehaviorActionKind.RESPOND,
    )

    selection = create_behavior_selection(
        candidate,
        reason=BehaviorSelectionReason.USER_REQUEST,
        confidence=0.75,
    )

    assert selection.candidate is candidate
    assert selection.reason == BehaviorSelectionReason.USER_REQUEST
    assert selection.confidence == 0.75


def test_commitment_preserves_selection_status_and_reason_without_execution():
    candidate = create_behavior_candidate(
        "defer action",
        action_kind=BehaviorActionKind.DEFER,
    )
    selection = create_behavior_selection(candidate)

    commitment = create_behavior_commitment(
        selection,
        status=BehaviorCommitmentStatus.DEFERRED,
        reason="waiting for missing context",
    )

    assert commitment.selection is selection
    assert commitment.status == BehaviorCommitmentStatus.DEFERRED
    assert commitment.reason == "waiting for missing context"


def test_trace_accumulates_candidates_selections_and_commitments_without_executing():
    request = create_behavior_request("workspace pressure")
    trace = create_behavior_trace(
        request=request,
        notes=["records only; executes nothing"],
    )
    candidate = create_behavior_candidate(
        "update workspace",
        action_kind=BehaviorActionKind.MUTATE_WORKSPACE,
        target_id="paper-2",
        weight=0.6,
    )
    selection = create_behavior_selection(candidate, confidence=0.65)
    commitment = create_behavior_commitment(
        selection,
        status=BehaviorCommitmentStatus.COMMITTED,
        reason="selected by behavior surface",
    )

    assert trace.add_candidate(candidate) is candidate
    assert trace.add_selection(selection) is selection
    assert trace.add_commitment(commitment) is commitment
    assert trace.candidates == [candidate]
    assert trace.selections == [selection]
    assert trace.commitments == [commitment]
    assert trace.notes == ["records only; executes nothing"]


def test_surface_creates_trace_for_request():
    surface = create_behavior_surface()
    request = surface.request("commit to response")
    candidate = create_behavior_candidate(
        "respond",
        action_kind=BehaviorActionKind.RESPOND,
    )

    trace = surface.trace(request, candidates=[candidate])

    assert trace.request is request
    assert trace.candidates == [candidate]
    assert trace.selections == []
    assert trace.commitments == []


def test_behavior_records_are_serializable():
    request = create_behavior_request("answer user")
    candidate = create_behavior_candidate(
        "answer user",
        action_kind=BehaviorActionKind.RESPOND,
        weight=0.5,
    )
    selection = create_behavior_selection(candidate, confidence=0.6)
    commitment = create_behavior_commitment(
        selection,
        status=BehaviorCommitmentStatus.COMMITTED,
        reason="safe committed response",
    )
    trace = create_behavior_trace(
        request=request,
        candidates=[candidate],
        selections=[selection],
        commitments=[commitment],
    )

    assert request.as_dict()["subject"] == "answer user"
    assert candidate.as_dict()["action_kind"] == BehaviorActionKind.RESPOND
    assert selection.as_dict()["candidate"]["subject"] == "answer user"
    assert commitment.as_dict()["status"] == BehaviorCommitmentStatus.COMMITTED
    assert trace.as_dict()["commitments"][0]["reason"] == "safe committed response"
