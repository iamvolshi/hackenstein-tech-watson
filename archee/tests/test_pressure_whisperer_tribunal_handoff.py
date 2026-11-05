from backend.arche.pressure import PressurePacket, PressureStack
from backend.arche.tribunal_from_pressure import build_tribunal_verdict_from_pressure
from backend.arche.whisperers import WhispererField, WhispererSignal
from backend.arche.whisperers_from_pressure import (
    build_whisperer_field_from_pressure,
    whisperer_signal_from_pressure_packet,
)


def test_pressure_packet_can_become_whisperer_signal():
    packet = PressurePacket(
        source="Lord Novelty",
        domain="novelty",
        value=0.4,
        confidence=0.9,
        admissible=True,
        metadata={"packet_id": "packet_999"},
    )

    signal = whisperer_signal_from_pressure_packet(
        packet,
        whisperer="novelty",
        recommendation="review_new_signal",
    )

    assert isinstance(signal, WhispererSignal)
    assert signal.whisperer == "novelty"
    assert signal.packet_id == "packet_999"
    assert signal.pressure_packet is packet
    assert signal.recommendation == "review_new_signal"
    assert signal.confidence == 0.9
    assert signal.metadata["domain"] == "novelty"


def test_pressure_stack_builds_whisperer_field():
    stack = PressureStack(
        packet_id="packet_999",
        packets=[
            PressurePacket(source="Lord Novelty", domain="novelty", value=0.4, confidence=0.9),
            PressurePacket(source="Lord Drift", domain="drift", value=0.3, confidence=0.8),
            PressurePacket(source="Lord Social", domain="social", value=0.2, confidence=0.5),
        ],
        total_pressure=0.9,
        metadata={"handoff": "chamber_to_pressure"},
    )

    field = build_whisperer_field_from_pressure(stack)

    assert isinstance(field, WhispererField)
    assert field.packet_id == "packet_999"
    assert field.pressure_trace.stack is stack
    assert len(field.signals) == 3
    assert field.novelty.novelty_pressure == 0.4
    assert field.drift.drift_pressure == 0.3
    assert field.ego.resistance == 0.1
    assert field.metadata["source"] == "pressure_stack"
    assert field.metadata["handoff"] == "chamber_to_pressure"


def test_pressure_and_whisperers_build_tribunal_verdict():
    stack = PressureStack(
        packet_id="packet_999",
        packets=[
            PressurePacket(source="Lord Threat", domain="threat", value=0.7, confidence=0.8, admissible=True),
            PressurePacket(source="Lord Drift", domain="drift", value=0.4, confidence=0.8, admissible=False),
        ],
        total_pressure=1.1,
        admissible_pressure=0.7,
        metadata={"handoff": "pressure_to_tribunal"},
    )
    whisperers = build_whisperer_field_from_pressure(stack)

    verdict = build_tribunal_verdict_from_pressure(
        stack=stack,
        whisperers=whisperers,
        threshold=1.0,
    )

    assert verdict.packet_id == "packet_999"
    assert verdict.admissible is True
    assert verdict.authority.forced_transition is True
    assert verdict.authority.state_authorized is True
    assert verdict.authority.consensus_level == 2
    assert verdict.authority.admissible_pressure["total"] == 1.1
    assert verdict.authority.admissible_pressure["admissible"] == 0.7
    assert verdict.metadata["handoff"] == "pressure_to_tribunal"
    assert verdict.authority.member_recommendations[0].member == "ego"
    assert verdict.authority.member_recommendations[1].member == "drift"
