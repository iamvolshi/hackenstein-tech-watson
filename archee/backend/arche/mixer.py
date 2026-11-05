"""Mixer boundary scaffold for ARCHEngine.

The mixer is the human-readable calibration surface for future seed settings.
It is not the compact runtime carrier and it does not edit live packets.

Layer split:
- CIS64 remains the compact runtime machine language.
- MixerPreset is a named saved profile of readable values.
- MixerConfig is the active loaded set of readable values.
- MixerSnapshot is the live meter/readout surface.

The source of truth for operator tuning stays legible. Runtime code may later
compile a MixerConfig into fast lookup tables, but the saved mixer language
should remain transparent to the operator.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


MIXER_VERSION = "0.1.0"
MIXER_DOMAINS = ("threat", "perception", "recall", "reason", "social", "reward")


@dataclass(slots=True)
class DomainMixerSettings:
    """Readable settings for one domain strip on the mixer."""

    domain: str
    input_gain: float = 1.0
    threshold: float = 0.5
    ratio: float = 1.0
    attack_ms: int = 0
    release_ms: int = 0
    ceiling: float = 1.0
    notes: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MixerPreset:
    """Named saved profile of human-readable mixer settings."""

    preset_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = "baseline_default"
    cartridge_id: str | None = None
    version: str = MIXER_VERSION
    domains: dict[str, DomainMixerSettings] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MixerConfig:
    """Active loaded mixer settings for one running instance."""

    config_id: str = field(default_factory=lambda: str(uuid4()))
    source_preset_id: str | None = None
    version: str = MIXER_VERSION
    domains: dict[str, DomainMixerSettings] = field(default_factory=dict)
    updated_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MixerSnapshot:
    """Read-only meter snapshot for the admin panel."""

    snapshot_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    config_id: str | None = None
    meters: dict[str, Any] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _default_domain_settings() -> dict[str, DomainMixerSettings]:
    return {name: DomainMixerSettings(domain=name) for name in MIXER_DOMAINS}


def default_mixer_preset(cartridge_id: str | None = None) -> MixerPreset:
    """Create the default named mixer preset."""
    return MixerPreset(
        name="baseline_default",
        cartridge_id=cartridge_id,
        domains=_default_domain_settings(),
        metadata={
            "scope": "human_readable_seed_settings",
            "packet_access": "read_only",
            "source_of_truth": "operator_legible_values",
        },
    )


def default_mixer_config(cartridge_id: str | None = None) -> MixerConfig:
    """Create an active config loaded from the default preset."""
    preset = default_mixer_preset(cartridge_id=cartridge_id)
    return MixerConfig(
        source_preset_id=preset.preset_id,
        domains=preset.domains,
        metadata={
            "scope": "future_seed_settings",
            "packet_access": "read_only",
            "loaded_from": preset.name,
        },
    )
