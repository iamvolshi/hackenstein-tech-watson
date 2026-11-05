"""Build Whisperer structures from pressure output."""

from __future__ import annotations

from .pressure import PressurePacket, PressureStack, PressureTrace
from .whisperers import WhispererField, WhispererSignal


def whisperer_signal_from_pressure_packet(
    packet: PressurePacket,
    *,
    whisperer: str,
    recommendation: str | None = None,
) -> WhispererSignal:
    """Convert a pressure packet into a Whisperer signal."""
    return WhispererSignal(
        whisperer=whisperer,
        packet_id=packet.metadata.get("packet_id"),
        pressure_packet=packet,
        recommendation=recommendation,
        confidence=packet.confidence,
        metadata={
            "source": packet.source,
            "domain": packet.domain,
            "pressure_id": packet.pressure_id,
        },
    )


def build_whisperer_field_from_pressure(stack: PressureStack) -> WhispererField:
    """Build a structural Whisperer field from a pressure stack."""
    field = WhispererField(
        packet_id=stack.packet_id,
        pressure_trace=PressureTrace(packet_id=stack.packet_id, stack=stack),
        metadata={"source": "pressure_stack", **stack.metadata},
    )

    for packet in stack.packets:
        if packet.domain == "novelty":
            field.novelty.novelty_pressure += packet.value
            field.signals.append(
                whisperer_signal_from_pressure_packet(packet, whisperer="novelty", recommendation="review_new_signal")
            )
        elif packet.domain == "drift":
            field.drift.drift_pressure += packet.value
            field.signals.append(
                whisperer_signal_from_pressure_packet(packet, whisperer="drift", recommendation="review_drift")
            )
        else:
            field.ego.resistance += max(0.0, 1.0 - packet.confidence) * packet.value
            field.signals.append(
                whisperer_signal_from_pressure_packet(packet, whisperer="ego", recommendation="preserve_stability")
            )

    field.novelty.ignored_signal_count = len([signal for signal in field.signals if signal.whisperer == "novelty"])
    field.drift.mismatch_count = len([signal for signal in field.signals if signal.whisperer == "drift"])
    return field
