from backend.arche.communication_state_from_tribunal import (
    evaluate_tribunal_state_change,
    recommendation_from_tribunal_verdict,
    transition_request_from_tribunal,
)
from backend.arche.communication_state_transition import (
    TransitionDisposition,
    TransitionPolicy,
)
from backend.arche.governance import (
    TribunalAuthority,
    TribunalMemberAuthority,
    TribunalVerdict,
)


def _member(
    name,
    state,
    *,
    confidence=0.9,
    pressure=0.8,
    admissible=True,
    signal=None,
):
    return TribunalMemberAuthority(
        member=name,
        watched_domains=("state",),
        recommended_state=state,
        confidence=confidence,
        pressure=pressure,
        admissible=admissible,
        rationale_packet={"signal": signal or f"{name} rationale"},
    )


def _verdict(selected_state, members, *, emergency=False, forced=False):
    return TribunalVerdict(
        packet_id="packet-tribunal-state-1",
        admissible=True,
        selected_state=selected_state,
        authority=TribunalAuthority(
            consensus_level=2,
            forced_transition=forced,
            state_authorized=True,
            emergency_authorized=emergency,
            member_recommendations=list(members),
        ),
        metadata={"source": "test_tribunal"},
    )


def test_bridge_requires_explicit_tribunal_selected_state():
    verdict = _verdict(None, ())

    try:
        recommendation_from_tribunal_verdict(verdict)
    except ValueError as exc:
        assert str(exc) == "tribunal verdict has no selected_state"
    else:
        raise AssertionError("expected missing selected_state to fail")


def test_bridge_resolves_canonical_slot_without_reselecting():
    verdict = _verdict(
        "St5",
        (_member("arbiter", "St5", signal="respectful friction is warranted"),),
    )

    recommendation = recommendation_from_tribunal_verdict(verdict)

    assert recommendation.state.state_id == "compassionate_challenger"
    assert recommendation.state.canonical_slot == "St5"
    assert recommendation.supporting_evidence[0].source == "arbiter"
    assert recommendation.supporting_evidence[0].signal == "respectful friction is warranted"


def test_bridge_preserves_support_and_opposition_from_admissible_members():
    verdict = _verdict(
        "reverent_witness",
        (
            _member("empath", "St9", signal="moment carries grief and legacy"),
            _member("arbiter", "St6", confidence=0.6, pressure=0.4, signal="analysis remains possible"),
            _member("sentinel", "St7", admissible=False, signal="excluded threat reading"),
        ),
    )

    recommendation = recommendation_from_tribunal_verdict(verdict)

    assert tuple(item.source for item in recommendation.supporting_evidence) == ("empath",)
    assert tuple(item.source for item in recommendation.opposing_evidence) == ("arbiter",)
    assert all(item.source != "sentinel" for item in recommendation.supporting_evidence)
    assert recommendation.metadata["consensus_level"] == 2


def test_bridge_creates_transition_request_but_does_not_bypass_guards():
    verdict = _verdict(
        "St8",
        (_member("sentinel", "St8", pressure=0.9, confidence=0.95, signal="deadline paralysis under real urgency"),),
    )

    request = transition_request_from_tribunal(
        verdict=verdict,
        current_state_id="St1",
        turns_in_current_state=2,
    )

    assert request.current_state_id == "warm_host"
    assert request.candidate_state_id == "tactical_commander"
    assert request.source == "tribunal"
    assert request.metadata["selected_slot"] == "St8"

    decision = evaluate_tribunal_state_change(
        verdict=verdict,
        current_state_id="St1",
        turns_in_current_state=2,
    )
    assert decision.disposition is TransitionDisposition.HOLD
    assert "high-pressure entry requires escalation authority" in decision.reasons


def test_emergency_authority_can_escalate_high_pressure_state_with_evidence():
    verdict = _verdict(
        "St7",
        (_member("sentinel", "St7", pressure=0.95, confidence=0.95, signal="immediate safety boundary required"),),
        emergency=True,
    )

    decision = evaluate_tribunal_state_change(
        verdict=verdict,
        current_state_id="St2",
        turns_in_current_state=0,
        policy=TransitionPolicy(emergency_threshold=0.8),
    )

    assert decision.disposition is TransitionDisposition.ESCALATE
    assert decision.to_state.state_id == "vigilant_guardian"


def test_tribunal_cannot_force_transition_without_sufficient_evidence():
    verdict = _verdict(
        "St8",
        (_member("sentinel", "St8", pressure=0.2, confidence=0.3, signal="weak urgency hint"),),
        forced=True,
    )

    decision = evaluate_tribunal_state_change(
        verdict=verdict,
        current_state_id="St1",
        turns_in_current_state=0,
    )

    assert decision.disposition is TransitionDisposition.HOLD
    assert "support score below minimum" in decision.reasons
