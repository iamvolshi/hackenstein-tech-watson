"""Packet Broker primitives for ARCHEngine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import UUID

from .cartridge_dynamics import (
    CartridgeDynamicsProfile,
    ChannelDynamics,
    default_channel_dynamics,
)
from .observation_packet import ObservationHeader, ObservationPacket


class PacketBroker:
    """Factory for observation packets."""

    def create_packet(
        self,
        *,
        thread_id: UUID,
        raw_input: str | None = None,
        origin: str = "user_text",
    ) -> ObservationPacket:
        """Create an empty observation packet for downstream observers."""
        packet = ObservationPacket(header=ObservationHeader(thread_id=thread_id))
        packet.metadata["origin"] = origin
        if raw_input is not None:
            packet.metadata["raw_input"] = raw_input
        return packet


@dataclass(slots=True)
class SignalPacket:
    """One normalized channel signal for inert CD5 shaping."""

    channel: str
    signal_value: float
    source: str = "conversation"
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ShapedSignalPacket:
    """One shaped signal and its send values."""

    channel: str
    raw_value: float
    confidence: float
    shaped_value: float
    expression_value: float
    memory_value: float
    state_value: float
    mode_value: float
    governance_value: float
    blocked: bool = False
    reason: str | None = None
    source: str = "conversation"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PacketBrokerResult:
    """Envelope returned by the inert CD5 shaper."""

    cartridge_id: str
    packet: ShapedSignalPacket
    channel_dynamics: ChannelDynamics
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clamp(value: float, *, minimum: float = 0.0, maximum: float = 1.0) -> float:
    return max(minimum, min(maximum, value))


def _channel_for_profile(
    profile: CartridgeDynamicsProfile,
    channel: str,
) -> ChannelDynamics:
    return profile.channel_dynamics.get(channel, default_channel_dynamics(channel))


def shape_value_with_channel_dynamics(
    value: float,
    dynamics: ChannelDynamics,
    *,
    confidence: float = 1.0,
) -> tuple[float, bool, str | None]:
    """Shape a normalized signal value with one channel profile."""

    shaped = _clamp(value) * _clamp(confidence)

    if not dynamics.enabled:
        return 0.0, True, "channel_disabled"

    if shaped < _clamp(dynamics.noise_floor):
        return 0.0, True, "below_noise_floor"

    threshold = _clamp(dynamics.threshold)
    if shaped < threshold:
        if dynamics.gate == "hard":
            return 0.0, True, "below_hard_gate_threshold"
        if dynamics.gate == "soft":
            shaped *= _clamp(dynamics.expander, minimum=0.0, maximum=1.0)

    ratio = max(1.0, dynamics.compressor_ratio)
    if shaped > threshold and ratio > 1.0:
        shaped = threshold + ((shaped - threshold) / ratio)

    shaped = min(shaped, _clamp(dynamics.ceiling))
    shaped = min(shaped, _clamp(dynamics.limiter))
    return _clamp(shaped), False, None


def shape_signal_packet(
    packet: SignalPacket,
    profile: CartridgeDynamicsProfile,
) -> PacketBrokerResult:
    """Shape one signal packet with matching cartridge channel dynamics."""

    dynamics = _channel_for_profile(profile, packet.channel)
    shaped_value, blocked, reason = shape_value_with_channel_dynamics(
        packet.signal_value,
        dynamics,
        confidence=packet.confidence,
    )
    sends = dynamics.sends

    shaped_packet = ShapedSignalPacket(
        channel=packet.channel,
        raw_value=_clamp(packet.signal_value),
        confidence=_clamp(packet.confidence),
        shaped_value=shaped_value,
        expression_value=_clamp(shaped_value * sends.expression),
        memory_value=_clamp(shaped_value * sends.memory),
        state_value=_clamp(shaped_value * sends.state),
        mode_value=_clamp(shaped_value * sends.mode),
        governance_value=_clamp(shaped_value * sends.governance),
        blocked=blocked,
        reason=reason,
        source=packet.source,
        metadata=dict(packet.metadata),
    )

    return PacketBrokerResult(
        cartridge_id=profile.cartridge_id,
        packet=shaped_packet,
        channel_dynamics=dynamics,
        metadata={"cd": "CD5", "runtime_inert": True},
    )
