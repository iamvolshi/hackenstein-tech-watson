from backend.arche.chamber import LordOpinion, build_chamber_frame_from_observation
from backend.arche.observation import DetectedEvent, TriageDecision
from backend.arche.pressure import PressurePacket
from backend.arche.pressure_from_chamber import (
    build_pressure_stack_from_chamber,
    pressure_packet_from_lord_opinion,
)


def test_lord_opinion_can_become_pressure_packet():
    opinion = LordOpinion(
        lord="Lord Threat",
        domain="threat",
        packet_id="packet_789",
        weight=0.6,
        confidence=0.75,
        position={"concern": "possible mismatch"},
    )

    packet = pressure_packet_from_lord_opinion(opinion)

    assert isinstance(packet, PressurePacket)
    assert packet.source == "Lord Threat"
    assert packet.domain == "threat"
    assert packet.value == 0.6
    assert packet.confidence == 0.75
    assert packet.metadata["packet_id"] == "packet_789"
    assert packet.metadata["position"] == {"concern": "possible mismatch"}


def test_chamber_frame_builds_pressure_stack_from_lord_opinions():
    frame = build_chamber_frame_from_observation(
        packet_id="packet_789",
        events=[
            DetectedEvent(
                event_type="cadence_change",
                source="sniffer:test",
                packet_id="packet_789",
                confidence=0.88,
            )
        ],
        triage=TriageDecision(
            packet_id="packet_789",
            disposition="review",
            attention_level=3,
            queue="chamber",
        ),
        metadata={"handoff": "observation_to_chamber"},
    )
    frame.opinions.append(
        LordOpinion(
            lord="Lord Social",
            domain="social",
            packet_id="packet_789",
            weight=0.35,
            confidence=0.8,
        )
    )
    frame.opinions.append(
        LordOpinion(
            lord="Lord Reason",
            domain="reason",
            packet_id="packet_789",
            weight=0.25,
            confidence=0.7,
        )
    )

    stack = build_pressure_stack_from_chamber(frame)

    assert stack.packet_id == "packet_789"
    assert len(stack.packets) == 2
    assert stack.total_pressure == 0.6
    assert stack.admissible_pressure == 0.0
    assert stack.metadata["source"] == "chamber"
    assert stack.metadata["handoff"] == "observation_to_chamber"
    assert stack.packets[0].source == "Lord Social"
    assert stack.packets[1].domain == "reason"
