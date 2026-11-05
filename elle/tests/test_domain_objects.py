"""Unit tests verifying core developmental domain semantics and models."""

from __future__ import annotations

import uuid
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone

import pytest
from conftest import SampleProcedure

from elle.domain import (
    Assessment,
    AssessmentVerdict,
    Bill,
    Concern,
    DevelopmentalObservation,
    Event,
    Gossip,
    GossipState,
    Parcel,
    Rule,
)
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import CognitiveRequest


def test_event_immutability() -> None:
    """Verify Event immutability prevents in-place attribute modification."""
    event = Event.create(
        event_type="browser.navigation",
        payload={"url": "https://example.com", "status": 200},
        metadata={"source": "test_runner"},
    )

    assert event.event_type == "browser.navigation"
    assert event.payload["url"] == "https://example.com"

    with pytest.raises((FrozenInstanceError, AttributeError)):
        event.event_type = "tampered.event"  # type: ignore[misc]

    with pytest.raises((FrozenInstanceError, AttributeError)):
        event.payload = {"url": "https://malicious.com"}  # type: ignore[misc]

    nested = {"details": {"enabled": True}}
    event_with_nested = Event.create("nested", payload=nested)
    nested["details"]["enabled"] = False
    assert event_with_nested.payload["details"]["enabled"] is True
    with pytest.raises(TypeError):
        event_with_nested.payload["details"]["enabled"] = False  # type: ignore[index]


def test_concern_authorization_and_procedure_gating() -> None:
    """Verify Concern enabled gating and Procedure applicability filtering before execution."""
    concern = Concern.create(
        name="NavigationSafety",
        dimension="safety",
        description="Ensures navigations pass domain constraints",
        enabled=True,
    )
    assert concern.enabled is True

    disabled_concern = concern.with_enabled(False)
    assert disabled_concern.enabled is False
    assert concern.enabled is True  # Immutability preserved

    proc = SampleProcedure(
        procedure_id="proc-nav-01",
        name="CheckTargetKey",
        concern_id=concern.concern_id,
        description="Checks for target_key presence in event payload",
    )
    assert proc.concern_id == concern.concern_id
    assert getattr(proc, "concern_id", None) == concern.concern_id

    # Parcel without target_key
    event_inapplicable = Event.create(event_type="test.event", payload={"other": 123})
    parcel_inapplicable = Parcel.create(event=event_inapplicable)

    assert proc.is_applicable(parcel_inapplicable) is False
    assessment_inapp = proc.evaluate(parcel_inapplicable)
    assert assessment_inapp.verdict == AssessmentVerdict.INCONCLUSIVE
    assert assessment_inapp.verdict != AssessmentVerdict.SATISFIED
    assert assessment_inapp.concern_id == proc.concern_id
    assert assessment_inapp.procedure_id == proc.procedure_id

    # Parcel with target_key
    event_applicable = Event.create(event_type="test.event", payload={"target_key": "valid_value"})
    parcel_applicable = Parcel.create(event=event_applicable)

    assert proc.is_applicable(parcel_applicable) is True
    assessment_app = proc.evaluate(parcel_applicable)
    assert assessment_app.verdict == AssessmentVerdict.SATISFIED
    assert assessment_app.confidence == 0.95
    assert assessment_app.concern_id == proc.concern_id
    assert assessment_app.procedure_id == proc.procedure_id


def test_assessment_attributable_linkage() -> None:
    """Verify Assessment maintains attributable linkage to Concern and Procedure."""
    assessment = Assessment.create(
        concern_id="concern-sec-01",
        procedure_id="proc-verify-01",
        verdict=AssessmentVerdict.SATISFIED,
        rationale="Cryptographic signature verified",
        confidence=1.0,
    )

    assert assessment.concern_id == "concern-sec-01"
    assert assessment.procedure_id == "proc-verify-01"
    assert assessment.verdict == AssessmentVerdict.SATISFIED
    assert assessment.rationale == "Cryptographic signature verified"
    assert assessment.confidence == 1.0
    assert assessment.id == assessment.assessment_id


def test_gossip_gray_default_and_state_transitions() -> None:
    """Verify Gossip defaults to GRAY and transitions between states cleanly."""
    gossip = Gossip.create(thesis="Users prefer dark mode under specific illumination threshold")

    assert gossip.state == GossipState.GRAY
    assert gossip.is_gray is True

    # Transition to CANDIDATE
    candidate_gossip = gossip.with_state(GossipState.ACTIVE)
    assert candidate_gossip.state == GossipState.ACTIVE
    assert candidate_gossip.is_gray is False
    assert gossip.is_gray is True  # Original remains unchanged

    # Add observation to gossip
    obs = DevelopmentalObservation(
        observation_id="obs-agent-1",
        event_type="telemetry.theme",
        scope=RuleScope.persona("agent-1"),
        payload={"dark_mode": True},
    )
    updated_gossip = candidate_gossip.add_observation(obs)
    assert len(updated_gossip.observations) == 1
    assert updated_gossip.observations[0].scope.scope_id == "agent-1"


def test_parcel_immutability_and_accumulation() -> None:
    """Verify Parcel accumulates observations, assessments, and gossip without altering original Event."""
    original_event = Event.create(
        event_type="agent.action",
        payload={"step": 1, "action": "click"},
    )
    parcel = Parcel.create(event=original_event)

    assert parcel.event == original_event
    assert len(parcel.assessments) == 0
    assert len(parcel.observations) == 0
    assert len(parcel.gossip_references) == 0

    assessment = Assessment.create(
        concern_id="concern-ui-01",
        procedure_id="proc-click-01",
        verdict=AssessmentVerdict.SATISFIED,
        rationale="Valid target clicked",
    )
    obs = DevelopmentalObservation(
        observation_id="obs-agent-observer",
        event_type="ui.latency",
        scope=RuleScope.project("project-ui"),
        payload={"duration_ms": 45},
    )

    p_with_assessment = parcel.add_assessment(assessment)
    p_with_obs = p_with_assessment.add_observation(obs)
    p_with_gossip = p_with_obs.attach_gossip("gossip-123")

    assert len(p_with_gossip.assessments) == 1
    assert len(p_with_gossip.observations) == 1
    assert len(p_with_gossip.gossip_references) == 1
    assert p_with_gossip.gossip_references[0] == "gossip-123"

    # Ensure original Event and base Parcel are untouched
    assert p_with_gossip.event == original_event
    assert original_event.payload == {"step": 1, "action": "click"}
    assert len(parcel.assessments) == 0
    assert len(parcel.observations) == 0


def test_string_sequence_inputs_are_rejected_not_character_split() -> None:
    """A bare string where a sequence is expected must raise, not silently
    explode into single characters (tuple("abc") == ("a", "b", "c"))."""
    scope = RuleScope.project("seq-guard")
    with pytest.raises(TypeError, match="not a single string"):
        Rule.create(directive="No char splitting", scope=scope, tags="python")
    with pytest.raises(TypeError, match="not a single string"):
        Concern.create(name="C", dimension="d", description="", tags="safety")
    with pytest.raises(TypeError, match="not a single string"):
        Gossip.create(thesis="t", provenance_references="ref-1")
    with pytest.raises(TypeError, match="not a single string"):
        Parcel.create(event=Event.create("e"), gossip_references="gossip-1")
    with pytest.raises(TypeError, match="not a single string"):
        Bill.create(title="T", proposition="P", scope=scope, originating_observation_ids="obs-1")
    with pytest.raises(TypeError, match="not a single string"):
        CognitiveRequest(messages=(), stop_sequences="END")  # type: ignore[arg-type]


def test_freeze_passes_through_known_immutable_scalars() -> None:
    """Datetimes, UUIDs, and Decimals are immutable and safe to embed; the
    deep freeze must accept them while still rejecting unknown mutable types."""
    run_id = uuid.uuid4()
    at = datetime(2025, 6, 1, 12, 0, 0, tzinfo=timezone.utc)
    event = Event.create("telemetry", payload={"run_id": run_id, "at": at})
    assert event.payload["run_id"] == run_id
    assert event.payload["at"] == at
    with pytest.raises(TypeError, match="unsupported"):
        Event.create("telemetry", payload={"engine": object()})


def test_boundary_validation_gaps_reject_bad_inputs() -> None:
    """Compact guard for entity-level validation: empty authority sources,
    duplicate bill observation refs, non-string finish reasons, and boolean
    sequence numbers must all fail loudly."""
    from datetime import datetime
    from datetime import timezone as tz

    from elle.domain.observation import DevelopmentalObservation as DO
    from elle.interfaces.cognitive import CognitiveResponse
    from elle.learning.fast_path import AuthoritativeInstruction

    scope = RuleScope.project("validation")
    with pytest.raises(ValueError, match="authority_source"):
        AuthoritativeInstruction.create(directive="d", scope=scope, authority_source="  ")
    with pytest.raises(ValueError, match="duplicates"):
        Bill.create(
            title="T",
            proposition="P",
            scope=scope,
            originating_observation_ids=["obs-1", "obs-1"],
        )
    with pytest.raises(TypeError, match="finish_reason"):
        CognitiveResponse(content="ok", finish_reason=1.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="sequence_number"):
        DO(
            observation_id="o",
            event_type="e",
            scope=scope,
            sequence_number=True,  # type: ignore[arg-type]
            recorded_at=datetime(2025, 1, 1, tzinfo=tz.utc),
        )


def test_gossip_and_parcel_reject_duplicate_observation_and_assessment_ids() -> None:
    """Append-only accumulation is idempotent per identifier: re-adding the
    same immutable fact must not double-count it in later signal computation."""
    scope = RuleScope.project("dedup")
    obs = DevelopmentalObservation(observation_id="obs-dedup", event_type="test", scope=scope)
    gossip = Gossip.create("thesis")
    once = gossip.add_observation(obs)
    twice = once.add_observation(obs)
    assert twice is once
    assert len(twice.observations) == 1

    assessment = Assessment.create(
        concern_id="c", procedure_id="p", verdict=AssessmentVerdict.SATISFIED, rationale="r"
    )
    parcel = Parcel.create(event=Event.create("e"))
    parcel_once = parcel.add_assessment(assessment).add_observation(obs)
    parcel_twice = parcel_once.add_assessment(assessment).add_observation(obs)
    assert len(parcel_twice.assessments) == 1
    assert len(parcel_twice.observations) == 1
