"""Read-only diagnostics for cartridge dynamics.

CD7 exposes internal, inert diagnostic snapshots for resolved cartridge dynamics,
admin live-board overrides, and packet broker shaping.

This module does not mutate cartridge defaults, alter public boot payloads, route
model calls, change prompt assembly, or activate runtime behavior by itself.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .cartridge_dynamics import CartridgeDynamicsProfile
from .cartridge_dynamics_loader import CartridgeDynamicsResolution
from .cartridge_dynamics_overrides import AdminOverrideResolution
from .packet_broker import PacketBrokerResult


@dataclass(slots=True)
class CartridgeDynamicsDiagnosticSnapshot:
    """Read-only diagnostic view of a cartridge dynamics profile."""

    cartridge_id: str
    label: str
    status: str
    version: str
    channel_count: int
    enabled_channels: tuple[str, ...]
    disabled_channels: tuple[str, ...]
    expression_permissions: dict[str, Any]
    memory_behavior: dict[str, Any]
    relationship_behavior: dict[str, Any]
    admin_override_limits: dict[str, Any]
    channel_summary: dict[str, dict[str, Any]]
    metadata: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CartridgeDynamicsRuntimeDiagnostic:
    """Read-only internal diagnostic packet for current dynamics resolution."""

    cartridge_id: str
    resolved_cartridge_id: str | None
    fallback_used: bool
    source: str
    profile: CartridgeDynamicsDiagnosticSnapshot
    override: dict[str, Any] | None = None
    last_packet_result: dict[str, Any] | None = None
    public_safe: bool = False
    runtime_inert: bool = True
    metadata: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _channel_summary(profile: CartridgeDynamicsProfile) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for channel, dynamics in sorted(profile.channel_dynamics.items()):
        summary[channel] = {
            "enabled": dynamics.enabled,
            "noise_floor": dynamics.noise_floor,
            "threshold": dynamics.threshold,
            "gate": dynamics.gate,
            "compressor_ratio": dynamics.compressor_ratio,
            "compressor_type": dynamics.compressor_type,
            "ceiling": dynamics.ceiling,
            "limiter": dynamics.limiter,
            "attack_ms": dynamics.attack_ms,
            "hold_ms": dynamics.hold_ms,
            "release_ms": dynamics.release_ms,
            "sustain": dynamics.sustain,
            "sends": dynamics.sends.as_dict() if hasattr(dynamics.sends, "as_dict") else asdict(dynamics.sends),
        }
    return summary


def dynamics_profile_snapshot(profile: CartridgeDynamicsProfile) -> CartridgeDynamicsDiagnosticSnapshot:
    """Return a read-only diagnostic snapshot of a cartridge dynamics profile."""

    enabled_channels = tuple(sorted(channel for channel, dynamics in profile.channel_dynamics.items() if dynamics.enabled))
    disabled_channels = tuple(sorted(channel for channel, dynamics in profile.channel_dynamics.items() if not dynamics.enabled))

    return CartridgeDynamicsDiagnosticSnapshot(
        cartridge_id=profile.cartridge_id,
        label=profile.label,
        status=profile.status,
        version=profile.version,
        channel_count=len(profile.channel_dynamics),
        enabled_channels=enabled_channels,
        disabled_channels=disabled_channels,
        expression_permissions=asdict(profile.expression_permissions),
        memory_behavior=dict(profile.memory_behavior),
        relationship_behavior=dict(profile.relationship_behavior),
        admin_override_limits=dict(profile.admin_override_limits),
        channel_summary=_channel_summary(profile),
        metadata=dict(profile.metadata),
    )


def _packet_result_view(result: PacketBrokerResult) -> dict[str, Any]:
    """Return a read-only diagnostic view of a packet broker result.

    Keeps the pre-shaping signal identity under ``packet`` and the full shaped
    output under ``shaped_packet`` so diagnostics can show both sides of the lane.
    """

    shaped = result.packet
    return {
        "cartridge_id": result.cartridge_id,
        "packet": {
            "channel": shaped.channel,
            "raw_value": shaped.raw_value,
            "confidence": shaped.confidence,
            "source": shaped.source,
        },
        "shaped_packet": shaped.as_dict(),
        "runtime_inert": bool(result.metadata.get("runtime_inert", True)),
        "metadata": dict(result.metadata),
    }


def dynamics_runtime_diagnostic(
    resolution: CartridgeDynamicsResolution,
    *,
    override_resolution: AdminOverrideResolution | None = None,
    packet_result: PacketBrokerResult | None = None,
) -> CartridgeDynamicsRuntimeDiagnostic:
    """Return an internal diagnostic view for the current dynamics lane.

    Diagnostics are intentionally not public-safe. They expose internal cartridge
    dynamics, send levels, admin override details, and packet shaping values.
    """

    profile = override_resolution.adjusted_profile if override_resolution is not None else resolution.profile

    if override_resolution is None and resolution.fallback_used:
        cartridge_id = "neutral"
    else:
        cartridge_id = profile.cartridge_id

    return CartridgeDynamicsRuntimeDiagnostic(
        cartridge_id=cartridge_id,
        resolved_cartridge_id=resolution.resolved_cartridge_id,
        fallback_used=resolution.fallback_used,
        source=resolution.source,
        profile=dynamics_profile_snapshot(profile),
        override=override_resolution.as_dict() if override_resolution is not None else None,
        last_packet_result=_packet_result_view(packet_result) if packet_result is not None else None,
        public_safe=False,
        runtime_inert=True,
        metadata={"cd": "CD7", "diagnostic_only": True},
    )
