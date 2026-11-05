"""Build pressure structures from Chamber output."""

from __future__ import annotations

from .chamber import ChamberFrame, LordOpinion
from .pressure import PressurePacket, PressureStack


def pressure_packet_from_lord_opinion(opinion: LordOpinion) -> PressurePacket:
    """Convert a Lord opinion into a pressure packet."""
    if opinion.pressure_packet is not None:
        return opinion.pressure_packet
    return PressurePacket(
        source=opinion.lord,
        domain=opinion.domain,
        value=opinion.weight,
        confidence=opinion.confidence,
        admissible=None,
        metadata={
            "opinion_id": opinion.opinion_id,
            "packet_id": opinion.packet_id,
            "position": opinion.position,
            **opinion.metadata,
        },
    )


def build_pressure_stack_from_chamber(frame: ChamberFrame) -> PressureStack:
    """Build a candidate pressure stack from Chamber Lord opinions."""
    packets = [pressure_packet_from_lord_opinion(opinion) for opinion in frame.opinions]
    total_pressure = sum(packet.value for packet in packets)
    admissible_pressure = sum(packet.value for packet in packets if packet.admissible is True)
    return PressureStack(
        packet_id=frame.packet_id,
        packets=packets,
        total_pressure=total_pressure,
        admissible_pressure=admissible_pressure,
        metadata={"source": "chamber", **frame.metadata},
    )
