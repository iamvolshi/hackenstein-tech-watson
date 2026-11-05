from backend.arche.chamber import ChamberFrame, build_chamber_frame_from_observation
from backend.arche.observation import DetectedEvent, TriageDecision


def test_observation_trace_can_seed_chamber_frame():
    event = DetectedEvent(
        event_type="tone_shift",
        source="sniffer:test",
        packet_id="packet_123",
        confidence=0.82,
        metadata={"marker": "short_reply"},
    )
    triage = TriageDecision(
        packet_id="packet_123",
        disposition="review",
        attention_level=2,
        queue="chamber",
        reason="observed tone shift",
    )

    frame = ChamberFrame(
        packet_id="packet_123",
        triage=triage,
        events=[event],
        metadata={"handoff": "observation_to_chamber"},
    )

    data = frame.as_dict()

    assert data["packet_id"] == "packet_123"
    assert data["triage"]["queue"] == "chamber"
    assert data["triage"]["attention_level"] == 2
    assert data["events"][0]["event_type"] == "tone_shift"
    assert data["events"][0]["confidence"] == 0.82
    assert data["metadata"]["handoff"] == "observation_to_chamber"


def test_observation_handoff_helper_builds_chamber_frame():
    event = DetectedEvent(
        event_type="cadence_change",
        source="sniffer:test",
        packet_id="packet_456",
        confidence=0.91,
    )
    triage = TriageDecision(
        packet_id="packet_456",
        disposition="review",
        attention_level=3,
        queue="chamber",
    )

    frame = build_chamber_frame_from_observation(
        events=[event],
        triage=triage,
        metadata={"handoff": "helper"},
    )

    assert frame.packet_id == "packet_456"
    assert frame.triage is triage
    assert frame.events == [event]
    assert frame.metadata["handoff"] == "helper"
    assert frame.as_dict()["events"][0]["event_type"] == "cadence_change"
