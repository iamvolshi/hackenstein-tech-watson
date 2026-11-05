import pytest

from backend.arche.communication_state_transition import (
    StateEvidence,
    TransitionDisposition,
    TransitionPolicy,
    TransitionRequest,
    evaluate_transition,
)


def evidence(signal: str, weight: float, confidence: float = 1.0) -> StateEvidence:
    return StateEvidence(signal=signal, weight=weight, confidence=confidence)


def test_same_state_holds_without_reentry():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="grounded_anchor",
            candidate_state_id="grounded_anchor",
            supporting_evidence=(evidence("continued overwhelm", 0.9),),
            turns_in_current_state=3,
        )
    )

    assert decision.disposition is TransitionDisposition.HOLD
    assert decision.entered is False
    assert "candidate matches current state" in decision.reasons


def test_normal_transition_requires_score_margin_and_dwell():
    request = TransitionRequest(
        current_state_id="warm_host",
        candidate_state_id="collaborative_spark",
        supporting_evidence=(
            evidence("user invites riffing", 0.45),
            evidence("safe exploratory context", 0.35),
        ),
        opposing_evidence=(evidence("minor ambiguity", 0.1),),
        turns_in_current_state=1,
    )

    decision = evaluate_transition(request)

    assert decision.disposition is TransitionDisposition.ENTER
    assert decision.entered is True
    assert decision.support_score == pytest.approx(0.8)
    assert decision.opposition_score == pytest.approx(0.1)
    assert decision.margin == pytest.approx(0.7)


def test_low_evidence_holds_transition():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="warm_host",
            candidate_state_id="clinical_strategist",
            supporting_evidence=(evidence("technical topic", 0.3),),
            turns_in_current_state=2,
        )
    )

    assert decision.disposition is TransitionDisposition.HOLD
    assert "support score below minimum" in decision.reasons


def test_dwell_guard_prevents_state_flapping():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="collaborative_spark",
            candidate_state_id="compassionate_challenger",
            supporting_evidence=(evidence("contradiction detected", 0.8),),
            turns_in_current_state=0,
        ),
        policy=TransitionPolicy(minimum_dwell_turns=2),
    )

    assert decision.disposition is TransitionDisposition.HOLD
    assert "minimum dwell time not satisfied" in decision.reasons


def test_high_pressure_state_requires_escalation_authority():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="clinical_strategist",
            candidate_state_id="tactical_commander",
            supporting_evidence=(evidence("user is blocked", 0.9),),
            turns_in_current_state=4,
        )
    )

    assert decision.disposition is TransitionDisposition.HOLD
    assert "high-pressure entry requires escalation authority" in decision.reasons


def test_urgent_high_confidence_entry_escalates():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="grounded_anchor",
            candidate_state_id="vigilant_guardian",
            supporting_evidence=(evidence("immediate safety risk", 0.95),),
            turns_in_current_state=0,
            urgent=True,
            source="tribunal",
        )
    )

    assert decision.disposition is TransitionDisposition.ESCALATE
    assert decision.entered is True
    assert decision.metadata["source"] == "tribunal"


def test_confidence_reduces_effective_evidence_weight():
    decision = evaluate_transition(
        TransitionRequest(
            current_state_id="warm_host",
            candidate_state_id="reverent_witness",
            supporting_evidence=(evidence("possible weighty moment", 0.9, confidence=0.4),),
            turns_in_current_state=2,
        )
    )

    assert decision.support_score == pytest.approx(0.36)
    assert decision.disposition is TransitionDisposition.HOLD


def test_invalid_evidence_and_policy_fail_safely():
    with pytest.raises(ValueError):
        StateEvidence(signal="", weight=0.5)

    with pytest.raises(ValueError):
        StateEvidence(signal="bad", weight=1.1)

    with pytest.raises(ValueError):
        TransitionPolicy(minimum_margin=-0.1)
