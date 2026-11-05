"""Admin live-board override primitives for cartridge dynamics.

CD6 keeps the hierarchy intact:

Cartridge defines the default mix.
Admin adjusts the live board.
Engine executes the resolved values.

This module is dormant/internal. It does not mutate cartridge defaults, alter public
boot payloads, route model calls, change prompt assembly, or activate runtime
behavior by itself.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from typing import Any

from .cartridge_dynamics import (
    AdminLiveOverride,
    CartridgeDynamicsProfile,
    ChannelDynamics,
    ChannelSends,
    ExpressionPermissions,
    default_channel_dynamics,
)

SAFE_MODE_EXPRESSION_SEND_CEILING = 0.2
SAFE_MODE_SELF_REFERENCE_CEILING = 0.25


@dataclass(slots=True)
class AdminOverrideResolution:
    """Resolved profile after applying an inert admin live-board override."""

    cartridge_id: str
    adjusted_profile: CartridgeDynamicsProfile
    override: AdminLiveOverride
    applied: bool
    safe_mode_locked: bool = False
    reset_to_defaults: bool = False
    notes: tuple[str, ...] = ()
    metadata: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clamp(value: float, *, minimum: float = 0.0, maximum: float = 1.0) -> float:
    return max(minimum, min(maximum, float(value)))


def _number(value: Any, default: float, *, minimum: float = 0.0, maximum: float = 1.0) -> float:
    if value is None:
        return default
    try:
        return _clamp(float(value), minimum=minimum, maximum=maximum)
    except (TypeError, ValueError):
        return default


def _multiply_sends(sends: ChannelSends, multiplier: float) -> ChannelSends:
    return ChannelSends(
        expression=_clamp(sends.expression * multiplier),
        memory=_clamp(sends.memory * multiplier),
        state=_clamp(sends.state * multiplier),
        mode=_clamp(sends.mode * multiplier),
        governance=_clamp(sends.governance * multiplier),
    )


def _clamp_expression_send(sends: ChannelSends, ceiling: float) -> ChannelSends:
    return replace(sends, expression=min(sends.expression, _clamp(ceiling)))


def _clamp_memory_send(sends: ChannelSends, ceiling: float) -> ChannelSends:
    return replace(sends, memory=min(sends.memory, _clamp(ceiling)))


def _replace_sends_from_mapping(sends: ChannelSends, values: dict[str, Any]) -> ChannelSends:
    return ChannelSends(
        expression=_number(values.get("expression"), sends.expression),
        memory=_number(values.get("memory"), sends.memory),
        state=_number(values.get("state"), sends.state),
        mode=_number(values.get("mode"), sends.mode),
        governance=_number(values.get("governance"), sends.governance),
    )


def _apply_channel_override(dynamics: ChannelDynamics, override: dict[str, Any]) -> ChannelDynamics:
    adjusted = deepcopy(dynamics)

    if "enabled" in override:
        adjusted.enabled = bool(override["enabled"])
    if "noise_floor" in override:
        adjusted.noise_floor = _number(override.get("noise_floor"), adjusted.noise_floor)
    if "threshold" in override:
        adjusted.threshold = _number(override.get("threshold"), adjusted.threshold)
    if "expander" in override:
        adjusted.expander = _number(override.get("expander"), adjusted.expander)
    if "compressor_ratio" in override:
        adjusted.compressor_ratio = max(1.0, _number(override.get("compressor_ratio"), adjusted.compressor_ratio, maximum=20.0))
    if "ceiling" in override:
        adjusted.ceiling = _number(override.get("ceiling"), adjusted.ceiling)
    if "limiter" in override:
        adjusted.limiter = _number(override.get("limiter"), adjusted.limiter)

    multiplier = _number(override.get("volume_multiplier"), 1.0, maximum=2.0)
    if multiplier != 1.0:
        adjusted.sends = _multiply_sends(adjusted.sends, multiplier)

    send_values = override.get("sends")
    if isinstance(send_values, dict):
        adjusted.sends = _replace_sends_from_mapping(adjusted.sends, send_values)

    if "expression_send" in override:
        adjusted.sends = replace(adjusted.sends, expression=_number(override.get("expression_send"), adjusted.sends.expression))
    if "memory_send" in override:
        adjusted.sends = replace(adjusted.sends, memory=_number(override.get("memory_send"), adjusted.sends.memory))
    if "state_send" in override:
        adjusted.sends = replace(adjusted.sends, state=_number(override.get("state_send"), adjusted.sends.state))
    if "mode_send" in override:
        adjusted.sends = replace(adjusted.sends, mode=_number(override.get("mode_send"), adjusted.sends.mode))
    if "governance_send" in override:
        adjusted.sends = replace(adjusted.sends, governance=_number(override.get("governance_send"), adjusted.sends.governance))

    if "expression_ceiling" in override:
        adjusted.sends = _clamp_expression_send(adjusted.sends, _number(override.get("expression_ceiling"), 1.0))
    if "memory_ceiling" in override:
        adjusted.sends = _clamp_memory_send(adjusted.sends, _number(override.get("memory_ceiling"), 1.0))

    return adjusted


def _apply_safe_mode(profile: CartridgeDynamicsProfile) -> None:
    for channel, dynamics in profile.channel_dynamics.items():
        dynamics.sends = _clamp_expression_send(dynamics.sends, SAFE_MODE_EXPRESSION_SEND_CEILING)
        if channel == "self_reference":
            dynamics.ceiling = min(dynamics.ceiling, SAFE_MODE_SELF_REFERENCE_CEILING)
            dynamics.limiter = min(dynamics.limiter, SAFE_MODE_SELF_REFERENCE_CEILING)

    profile.expression_permissions = ExpressionPermissions(
        self_reference=False,
        sentience_language=False,
        emotional_language=profile.expression_permissions.emotional_language,
        symbolic_language=profile.expression_permissions.symbolic_language,
        sparring_partner=False,
        business_safe=True,
        metadata=dict(profile.expression_permissions.metadata),
    )
    profile.metadata = dict(profile.metadata)
    profile.metadata["admin_safe_mode"] = True


def apply_admin_live_override(
    profile: CartridgeDynamicsProfile,
    override: AdminLiveOverride,
) -> AdminOverrideResolution:
    """Return a new profile with admin live-board overrides applied.

    The original cartridge profile is never mutated. Reset returns a clean copy of
    the cartridge defaults. Safe mode clamps outward expression while preserving
    internal memory/perception pressure.
    """

    if override.target_cartridge_id not in {profile.cartridge_id, "*"}:
        raise ValueError(
            f"Override target {override.target_cartridge_id!r} does not match profile {profile.cartridge_id!r}."
        )

    adjusted = deepcopy(profile)
    notes: list[str] = []

    if override.reset_to_cartridge_defaults:
        return AdminOverrideResolution(
            cartridge_id=profile.cartridge_id,
            adjusted_profile=adjusted,
            override=override,
            applied=False,
            reset_to_defaults=True,
            notes=("reset_to_cartridge_defaults",),
            metadata={"cd": "CD6", "runtime_inert": True},
        )

    global_multiplier = _number(override.metadata.get("global_volume_multiplier"), 1.0, maximum=2.0)
    if global_multiplier != 1.0:
        for dynamics in adjusted.channel_dynamics.values():
            dynamics.sends = _multiply_sends(dynamics.sends, global_multiplier)
        notes.append("global_volume_multiplier")

    if "expression_ceiling" in override.metadata:
        ceiling = _number(override.metadata.get("expression_ceiling"), 1.0)
        for dynamics in adjusted.channel_dynamics.values():
            dynamics.sends = _clamp_expression_send(dynamics.sends, ceiling)
        notes.append("expression_ceiling")

    if "memory_ceiling" in override.metadata:
        ceiling = _number(override.metadata.get("memory_ceiling"), 1.0)
        for dynamics in adjusted.channel_dynamics.values():
            dynamics.sends = _clamp_memory_send(dynamics.sends, ceiling)
        notes.append("memory_ceiling")

    for channel, channel_override in override.channel_overrides.items():
        base = adjusted.channel_dynamics.get(channel, default_channel_dynamics(channel))
        adjusted.channel_dynamics[channel] = _apply_channel_override(base, channel_override)
        notes.append(f"channel:{channel}")

    if override.lock_safe_mode:
        _apply_safe_mode(adjusted)
        notes.append("safe_mode")

    return AdminOverrideResolution(
        cartridge_id=profile.cartridge_id,
        adjusted_profile=adjusted,
        override=override,
        applied=bool(notes),
        safe_mode_locked=override.lock_safe_mode,
        notes=tuple(notes),
        metadata={"cd": "CD6", "runtime_inert": True},
    )
