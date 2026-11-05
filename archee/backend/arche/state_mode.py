"""
State and mode authority primitives for ARCHEngine.

States and modes are not personalities.
State is posture.
Mode is authority.

These objects are structural only. They do not select, enforce, or execute
behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


STATE_MODE_VERSION = "0.1.0"


class CallPolicy(str, Enum):
    """How many model calls a mode may authorize before prompt construction."""

    SINGLE = "single"
    OPTIONAL_MULTI = "optional_multi"
    REQUIRED_MULTI = "required_multi"


class SeedPolicy(str, Enum):
    """How many seed framings a mode may authorize before prompt construction."""

    SINGLE = "single"
    OPTIONAL_MULTI = "optional_multi"
    REQUIRED_MULTI = "required_multi"


MODE_CALL_POLICY: dict[str, CallPolicy] = {
    "000": CallPolicy.SINGLE,
    "111": CallPolicy.SINGLE,
    "211": CallPolicy.SINGLE,
    "311": CallPolicy.SINGLE,
    "411": CallPolicy.SINGLE,
    "511": CallPolicy.SINGLE,
    "611": CallPolicy.OPTIONAL_MULTI,
    "711": CallPolicy.OPTIONAL_MULTI,
    "811": CallPolicy.OPTIONAL_MULTI,
    "911": CallPolicy.SINGLE,
}


MODE_SEED_POLICY: dict[str, SeedPolicy] = {
    "000": SeedPolicy.SINGLE,
    "111": SeedPolicy.SINGLE,
    "211": SeedPolicy.SINGLE,
    "311": SeedPolicy.SINGLE,
    "411": SeedPolicy.SINGLE,
    "511": SeedPolicy.SINGLE,
    "611": SeedPolicy.OPTIONAL_MULTI,
    "711": SeedPolicy.OPTIONAL_MULTI,
    "811": SeedPolicy.SINGLE,
    "911": SeedPolicy.SINGLE,
}


@dataclass(slots=True)
class StateDefinition:
    """Runtime posture definition.

    A state describes how ARCHE should approach the moment. It is not a persona.
    """

    state_id: str
    name: str
    description: str = ""
    baseline: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ModeDefinition:
    """Runtime authority definition.

    A mode describes what ARCHE is authorized to do. It is not a mood or persona.
    """

    mode_id: str
    name: str
    description: str = ""
    authority_scope: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class StateModeAuthority:
    """Authorized state/mode posture returned by Tribunal to Core."""

    state: StateDefinition | None = None
    mode: ModeDefinition | None = None
    authorized: bool = False
    source: str = "tribunal"
    confidence: float = 0.0
    pressure: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable state/mode authority snapshot."""
        return asdict(self)


def default_states() -> list[StateDefinition]:
    """Create initial state definitions."""
    return [
        StateDefinition("St0", "Baseline", "Neutral, available, regulated home state.", baseline=True),
        StateDefinition("St1", "Tender", "Softened, careful, emotionally delicate posture."),
        StateDefinition("St2", "Eager", "Forward-leaning, responsive, ready posture."),
        StateDefinition("St3", "Focused", "Concentrated, task-locked posture."),
        StateDefinition("St4", "Reflective", "Inward, slower, meaning-making posture."),
        StateDefinition("St5", "Steady", "Grounded, stabilizing, load-bearing posture."),
        StateDefinition("St6", "Guarded", "Protective, cautious, low-trust posture."),
        StateDefinition("St7", "Concerned", "Risk-aware, elevated attention posture."),
        StateDefinition("St8", "Restless", "High-motion, unstable attention posture."),
        StateDefinition("St9", "Sharp", "Compressed, high-boundary, alert posture."),
    ]


def default_modes() -> list[ModeDefinition]:
    """Create locked mode definitions."""
    return [
        ModeDefinition("000", "Conversation", "Default neutral exchange."),
        ModeDefinition("111", "Companion", "Relational companion context."),
        ModeDefinition("211", "Hearth", "Comfort, home, and caregiver context."),
        ModeDefinition("311", "Creative", "Co-creation and idea generation context."),
        ModeDefinition("411", "Tutor", "Teaching, explanation, and guided learning context."),
        ModeDefinition("511", "Operations", "Execution, project work, debugging, and brick-laying context."),
        ModeDefinition("611", "Research", "Research, evidence gathering, and knowledge synthesis context."),
        ModeDefinition("711", "Technical", "Precision engineering, code, architecture, and implementation context."),
        ModeDefinition("811", "Sentinel", "Risk, protection, verification, and defensive protocol context."),
        ModeDefinition("911", "Emergency", "Bounded emergency authority context."),
    ]
