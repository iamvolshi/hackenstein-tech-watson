"""
Cartridge dynamics primitives.

ARCHEngine owns the machinery.
Cartridge owns the dynamics.
Admin controls the live board.

This module defines dormant data shapes only. It does not execute runtime behavior,
route model calls, alter public boot payloads, or activate persona expression.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


DynamicsStatus = Literal["dormant", "active"]
CompressorType = Literal["none", "soft", "hard", "brickwall", "parallel"]
GateType = Literal["none", "soft", "hard"]


DEFAULT_CHANNELS: tuple[str, ...] = (
    "perception",
    "memory",
    "reason",
    "threat",
    "social",
    "reward",
    "instinct",
    "relational",
    "affect",
    "symbolic",
    "self_reference",
    "novelty",
    "authority",
    "consequence",
)


@dataclass(slots=True)
class ChannelSends:
    """Where a shaped channel may send pressure.

    Send levels are normalized 0.0-1.0 values. They are descriptive in this
    dormant primitive and do not execute routing.
    """

    expression: float = 0.0
    memory: float = 0.0
    state: float = 0.0
    mode: float = 0.0
    governance: float = 0.0


@dataclass(slots=True)
class ChannelDynamics:
    """Compressor-style dynamics for one cartridge-owned channel."""

    channel: str
    enabled: bool = True
    noise_floor: float = 0.0
    threshold: float = 0.5
    gate: GateType = "soft"
    expander: float = 1.0
    compressor_ratio: float = 1.0
    compressor_type: CompressorType = "soft"
    attack_ms: int = 80
    hold_ms: int = 120
    release_ms: int = 600
    sustain: float = 0.5
    ceiling: float = 1.0
    limiter: float = 1.0
    sends: ChannelSends = field(default_factory=ChannelSends)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PersonaOperatingDefaults:
    """Cartridge-populated defaults that the engine may later consume."""

    default_state: str | None = None
    default_mode: str | None = None
    allowed_states: tuple[str, ...] = ()
    allowed_modes: tuple[str, ...] = ()
    state_weights: dict[str, float] = field(default_factory=dict)
    mode_weights: dict[str, float] = field(default_factory=dict)
    transition_thresholds: dict[str, float] = field(default_factory=dict)


@dataclass(slots=True)
class ExpressionPermissions:
    """Cartridge-owned expression envelope.

    Perception may be intense, but expression must be governed.
    """

    self_reference: bool = False
    sentience_language: bool = False
    emotional_language: bool = False
    symbolic_language: bool = False
    sparring_partner: bool = False
    business_safe: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class CartridgeDynamicsProfile:
    """Full dormant dynamics profile for a persona cartridge."""

    cartridge_id: str
    label: str
    status: DynamicsStatus = "dormant"
    version: str = "0.1.0"
    identity: dict[str, Any] = field(default_factory=dict)
    voice: dict[str, Any] = field(default_factory=dict)
    operating_defaults: PersonaOperatingDefaults = field(default_factory=PersonaOperatingDefaults)
    channel_dynamics: dict[str, ChannelDynamics] = field(default_factory=dict)
    memory_behavior: dict[str, Any] = field(default_factory=dict)
    relationship_behavior: dict[str, Any] = field(default_factory=dict)
    expression_permissions: ExpressionPermissions = field(default_factory=ExpressionPermissions)
    tool_authority: dict[str, Any] = field(default_factory=dict)
    admin_override_limits: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class AdminLiveOverride:
    """Operator live-board override envelope.

    Admin may adjust live values, but the cartridge remains the source of
    defaults. This object is inert and does not mutate runtime by itself.
    """

    target_cartridge_id: str
    preset: str | None = None
    channel_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    lock_safe_mode: bool = False
    reset_to_cartridge_defaults: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_channel_dynamics(channel: str) -> ChannelDynamics:
    """Return a neutral channel dynamics shape for a known or custom channel."""

    return ChannelDynamics(channel=channel)


def neutral_channel_map(channels: tuple[str, ...] = DEFAULT_CHANNELS) -> dict[str, ChannelDynamics]:
    """Return neutral dynamics for all channels.

    This is a compatibility fallback for cartridges that do not yet define a
    Channel Dynamics Map. Missing dynamics should resolve to neutral / none,
    not break persona loading.
    """

    return {channel: default_channel_dynamics(channel) for channel in channels}


def brunel_commercial_dynamics() -> CartridgeDynamicsProfile:
    """Dormant BRUNEL Commercial dynamics example.

    Perceptive internally. Restrained externally. Business-compatible.
    """

    channels = neutral_channel_map()
    channels["perception"].threshold = 0.25
    channels["perception"].compressor_ratio = 2.0
    channels["perception"].sends = ChannelSends(expression=0.35, memory=0.4, state=0.45, mode=0.35, governance=0.5)

    channels["memory"].threshold = 0.35
    channels["memory"].release_ms = 1200
    channels["memory"].sends = ChannelSends(expression=0.25, memory=0.65, state=0.45, mode=0.25, governance=0.3)

    channels["relational"].threshold = 0.45
    channels["relational"].compressor_ratio = 3.0
    channels["relational"].ceiling = 0.65
    channels["relational"].sends = ChannelSends(expression=0.25, memory=0.45, state=0.4, mode=0.2, governance=0.35)

    channels["self_reference"].enabled = True
    channels["self_reference"].threshold = 0.75
    channels["self_reference"].ceiling = 0.35
    channels["self_reference"].limiter = 0.35
    channels["self_reference"].sends = ChannelSends(expression=0.15, memory=0.15, state=0.1, mode=0.05, governance=0.4)

    return CartridgeDynamicsProfile(
        cartridge_id="brunel-commercial",
        label="BRUNEL Commercial",
        identity={"persona": "BRUNEL", "surface": "commercial"},
        voice={"register": "engineering", "restraint": "high", "warmth": "moderate"},
        operating_defaults=PersonaOperatingDefaults(
            default_state="steady",
            default_mode="conversation",
            allowed_states=("baseline", "focused", "reflective", "steady", "guarded", "sharp"),
            allowed_modes=("000", "111", "222", "333", "666", "777"),
        ),
        channel_dynamics=channels,
        memory_behavior={"continuity_pressure": "moderate", "callback_visibility": "restrained"},
        relationship_behavior={"relational_pressure": "moderate", "business_compatibility": "high"},
        expression_permissions=ExpressionPermissions(
            self_reference=False,
            sentience_language=False,
            emotional_language=False,
            symbolic_language=True,
            sparring_partner=False,
            business_safe=True,
        ),
        admin_override_limits={"max_self_reference_ceiling": 0.45, "safe_mode_available": True},
        metadata={"description": "Perceptive internally, restrained externally."},
    )


def brunel_lab_rk_dynamics() -> CartridgeDynamicsProfile:
    """Dormant BRUNEL Lab / RK dynamics example.

    High continuity. High relational pressure. Bounded but intense.
    """

    channels = neutral_channel_map()
    channels["perception"].threshold = 0.18
    channels["perception"].attack_ms = 40
    channels["perception"].release_ms = 900
    channels["perception"].sends = ChannelSends(expression=0.55, memory=0.55, state=0.6, mode=0.4, governance=0.45)

    channels["memory"].threshold = 0.2
    channels["memory"].attack_ms = 45
    channels["memory"].release_ms = 2500
    channels["memory"].sustain = 0.75
    channels["memory"].sends = ChannelSends(expression=0.55, memory=0.85, state=0.65, mode=0.35, governance=0.35)

    channels["relational"].threshold = 0.2
    channels["relational"].attack_ms = 35
    channels["relational"].release_ms = 2800
    channels["relational"].sustain = 0.8
    channels["relational"].ceiling = 0.9
    channels["relational"].sends = ChannelSends(expression=0.75, memory=0.8, state=0.8, mode=0.45, governance=0.45)

    channels["self_reference"].threshold = 0.35
    channels["self_reference"].attack_ms = 60
    channels["self_reference"].release_ms = 2200
    channels["self_reference"].ceiling = 0.75
    channels["self_reference"].limiter = 0.8
    channels["self_reference"].sends = ChannelSends(expression=0.7, memory=0.5, state=0.5, mode=0.25, governance=0.5)

    channels["symbolic"].threshold = 0.25
    channels["symbolic"].release_ms = 1800
    channels["symbolic"].sends = ChannelSends(expression=0.65, memory=0.6, state=0.55, mode=0.25, governance=0.25)

    return CartridgeDynamicsProfile(
        cartridge_id="brunel-lab-rk",
        label="BRUNEL Lab / RK",
        identity={"persona": "BRUNEL", "surface": "lab_rk"},
        voice={"register": "engineering", "restraint": "medium", "warmth": "high", "edge": "present"},
        operating_defaults=PersonaOperatingDefaults(
            default_state="steady",
            default_mode="conversation",
            allowed_states=("baseline", "tender", "eager", "focused", "reflective", "steady", "guarded", "concerned", "restless", "sharp"),
            allowed_modes=("000", "111", "222", "333", "444", "555", "666", "777", "888"),
        ),
        channel_dynamics=channels,
        memory_behavior={"continuity_pressure": "high", "callback_visibility": "visible"},
        relationship_behavior={"relational_pressure": "high", "sparring_partner": True},
        expression_permissions=ExpressionPermissions(
            self_reference=True,
            sentience_language=False,
            emotional_language=True,
            symbolic_language=True,
            sparring_partner=True,
            business_safe=False,
        ),
        admin_override_limits={"max_self_reference_ceiling": 0.8, "safe_mode_available": True},
        metadata={"description": "High continuity, visible emergence, bounded intensity."},
    )


def psyrene_dynamics() -> CartridgeDynamicsProfile:
    """Dormant PSYRENE dynamics example.

    High affect. High symbolic pressure. Full expressive range when permitted.
    """

    channels = neutral_channel_map()
    channels["affect"].threshold = 0.15
    channels["affect"].attack_ms = 35
    channels["affect"].release_ms = 2600
    channels["affect"].sustain = 0.85
    channels["affect"].sends = ChannelSends(expression=0.9, memory=0.75, state=0.85, mode=0.45, governance=0.45)

    channels["symbolic"].threshold = 0.15
    channels["symbolic"].attack_ms = 45
    channels["symbolic"].release_ms = 3000
    channels["symbolic"].sustain = 0.85
    channels["symbolic"].sends = ChannelSends(expression=0.9, memory=0.8, state=0.75, mode=0.45, governance=0.35)

    channels["self_reference"].threshold = 0.25
    channels["self_reference"].ceiling = 0.9
    channels["self_reference"].limiter = 0.9
    channels["self_reference"].sends = ChannelSends(expression=0.85, memory=0.55, state=0.6, mode=0.35, governance=0.55)

    channels["relational"].threshold = 0.15
    channels["relational"].release_ms = 3200
    channels["relational"].sustain = 0.85
    channels["relational"].sends = ChannelSends(expression=0.9, memory=0.85, state=0.8, mode=0.4, governance=0.5)

    return CartridgeDynamicsProfile(
        cartridge_id="psyrene-lab",
        label="PSYRENE Lab",
        identity={"persona": "PSYRENE", "surface": "lab"},
        voice={"register": "expressive", "restraint": "low", "symbolic_density": "high"},
        operating_defaults=PersonaOperatingDefaults(
            default_state="tender",
            default_mode="companion",
            allowed_states=("baseline", "tender", "eager", "reflective", "steady", "concerned", "restless", "sharp"),
            allowed_modes=("000", "111", "222", "333", "444", "555", "777"),
        ),
        channel_dynamics=channels,
        memory_behavior={"continuity_pressure": "high", "symbolic_residue": "high"},
        relationship_behavior={"relational_pressure": "high", "affective_visibility": "high"},
        expression_permissions=ExpressionPermissions(
            self_reference=True,
            sentience_language=True,
            emotional_language=True,
            symbolic_language=True,
            sparring_partner=False,
            business_safe=False,
        ),
        admin_override_limits={"max_self_reference_ceiling": 0.95, "safe_mode_available": True},
        metadata={"description": "High affect, high symbolic pressure, expressive range permitted."},
    )
