"""
Cartridge dynamics loader primitive.

CD4 implements the inert loader contract from CD3.

The loader resolves a cartridge dynamics profile from an explicit cartridge id,
a cartridge descriptor, or a simple mapping. It does not execute runtime behavior,
apply Packet Broker shaping, change public boot payloads, mutate engine state,
or apply admin live-board overrides.

Cartridge populates values.
Loader resolves values.
Engine may consume them later.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from backend.arche.cartridge_dynamics import (
    CartridgeDynamicsProfile,
    brunel_commercial_dynamics,
    brunel_lab_rk_dynamics,
    neutral_channel_map,
    psyrene_dynamics,
)

DynamicsFactory = Callable[[], CartridgeDynamicsProfile]


@dataclass(frozen=True, slots=True)
class CartridgeDynamicsResolution:
    """Result envelope returned by the loader.

    The envelope is descriptive only. It tells callers what profile resolved and
    whether the loader had to fall back to neutral dynamics.
    """

    requested_cartridge_id: str | None
    profile: CartridgeDynamicsProfile
    source: str
    fallback_used: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def resolved_cartridge_id(self) -> str:
        return self.profile.cartridge_id


_ALIAS_TO_PROFILE_ID: dict[str, str] = {
    "brunel": "brunel-commercial",
    "brunel-commercial": "brunel-commercial",
    "brunel_commercial": "brunel-commercial",
    "brunel-lab": "brunel-lab-rk",
    "brunel_lab": "brunel-lab-rk",
    "brunel-rk": "brunel-lab-rk",
    "brunel_rk": "brunel-lab-rk",
    "brunel-lab-rk": "brunel-lab-rk",
    "brunel_lab_rk": "brunel-lab-rk",
    "rk": "brunel-lab-rk",
    "psyrene": "psyrene-lab",
    "psyrene-lab": "psyrene-lab",
    "psyrene_lab": "psyrene-lab",
}

_PROFILE_FACTORIES: dict[str, DynamicsFactory] = {
    "brunel-commercial": brunel_commercial_dynamics,
    "brunel-lab-rk": brunel_lab_rk_dynamics,
    "psyrene-lab": psyrene_dynamics,
}


def canonicalize_cartridge_id(cartridge_id: str | None) -> str | None:
    """Normalize a cartridge id without guessing dynamics from prose."""

    if cartridge_id is None:
        return None

    normalized = str(cartridge_id).strip().lower()
    if not normalized:
        return None

    return _ALIAS_TO_PROFILE_ID.get(normalized, normalized)


def neutral_dynamics_profile(cartridge_id: str | None = None) -> CartridgeDynamicsProfile:
    """Return neutral dynamics for missing or unknown cartridges.

    Missing dynamics must not break persona loading. The neutral profile is the
    compatibility fallback for cartridges that do not yet provide a Channel
    Dynamics Map.
    """

    normalized = canonicalize_cartridge_id(cartridge_id)
    safe_id = normalized or "neutral"
    return CartridgeDynamicsProfile(
        cartridge_id=safe_id,
        label="Neutral Cartridge Dynamics",
        channel_dynamics=neutral_channel_map(),
        metadata={
            "fallback": True,
            "reason": "No cartridge dynamics profile registered.",
        },
    )


def registered_dynamics_profile_ids() -> tuple[str, ...]:
    """Return explicit profile ids registered with the loader."""

    return tuple(_PROFILE_FACTORIES.keys())


def load_cartridge_dynamics(cartridge_id: str | None) -> CartridgeDynamicsResolution:
    """Resolve a cartridge dynamics profile by id.

    Known cartridge ids resolve to dormant example profiles. Unknown or missing
    ids resolve to neutral fallback dynamics.
    """

    canonical_id = canonicalize_cartridge_id(cartridge_id)
    if canonical_id in _PROFILE_FACTORIES:
        profile = _PROFILE_FACTORIES[canonical_id]()
        return CartridgeDynamicsResolution(
            requested_cartridge_id=cartridge_id,
            profile=profile,
            source="registered_profile",
            fallback_used=False,
            metadata={"canonical_cartridge_id": canonical_id},
        )

    return CartridgeDynamicsResolution(
        requested_cartridge_id=cartridge_id,
        profile=neutral_dynamics_profile(canonical_id),
        source="neutral_fallback",
        fallback_used=True,
        metadata={"canonical_cartridge_id": canonical_id},
    )


def _extract_descriptor_value(descriptor: Any, key: str) -> Any:
    """Read a descriptor value from mappings or simple descriptor objects."""

    if isinstance(descriptor, Mapping):
        return descriptor.get(key)

    return getattr(descriptor, key, None)


def load_cartridge_dynamics_from_descriptor(descriptor: Any) -> CartridgeDynamicsResolution:
    """Resolve dynamics from a cartridge descriptor or descriptor-like mapping.

    Supported descriptor fields, in order:
    - dynamics_profile_id
    - dynamics_id
    - cartridge_id
    - id
    - persona_id

    This avoids inferring compressor values from personality text. The loader
    only reads explicit ids.
    """

    for key in ("dynamics_profile_id", "dynamics_id", "cartridge_id", "id", "persona_id"):
        value = _extract_descriptor_value(descriptor, key)
        if value:
            resolution = load_cartridge_dynamics(str(value))
            resolution.metadata["descriptor_field"] = key
            return resolution

    return CartridgeDynamicsResolution(
        requested_cartridge_id=None,
        profile=neutral_dynamics_profile(None),
        source="neutral_fallback",
        fallback_used=True,
        metadata={"descriptor_field": None},
    )
