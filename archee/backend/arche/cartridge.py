"""ARCHE cartridge descriptors."""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping

from .cartridge_governance import CartridgeGovernanceProfile


CARTRIDGE_DESCRIPTOR_VERSION = "0.4.0"


class CartridgeDescriptorError(ValueError):
    """Raised when a cartridge descriptor declares malformed defaults or meaning."""


@dataclass(frozen=True, slots=True)
class PersonaStateModulation:
    """Persona-owned biases and boundaries applied while inhabiting a state.

    This is cartridge-owned modulation, not final expression instructions.
    """

    # Identity-preserving characteristics
    voice_texture: tuple[str, ...] = ()
    signature_phrasing: tuple[str, ...] = ()

    # Persona-specific behavioral biases and constraints
    preferred_moves: tuple[str, ...] = ()
    forbidden_moves: tuple[str, ...] = ()
    lexical_bias: tuple[str, ...] = ()
    metaphor_bias: tuple[str, ...] = ()
    humor_boundary: str | None = None
    warmth_boundary: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible, defensively isolated dictionary representation."""
        return {
            "voice_texture": tuple(self.voice_texture),
            "signature_phrasing": tuple(self.signature_phrasing),
            "preferred_moves": tuple(self.preferred_moves),
            "forbidden_moves": tuple(self.forbidden_moves),
            "lexical_bias": tuple(self.lexical_bias),
            "metaphor_bias": tuple(self.metaphor_bias),
            "humor_boundary": self.humor_boundary,
            "warmth_boundary": self.warmth_boundary,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> PersonaStateModulation:
        """Construct a PersonaStateModulation from a serialized dictionary or mapping."""
        def _to_str_tuple(val: Any) -> tuple[str, ...]:
            if not val:
                return ()
            if isinstance(val, (list, tuple)):
                return tuple(str(x) for x in val)
            return ()

        humor = d.get("humor_boundary")
        warmth = d.get("warmth_boundary")

        return cls(
            voice_texture=_to_str_tuple(d.get("voice_texture")),
            signature_phrasing=_to_str_tuple(d.get("signature_phrasing")),
            preferred_moves=_to_str_tuple(d.get("preferred_moves")),
            forbidden_moves=_to_str_tuple(d.get("forbidden_moves")),
            lexical_bias=_to_str_tuple(d.get("lexical_bias")),
            metaphor_bias=_to_str_tuple(d.get("metaphor_bias")),
            humor_boundary=str(humor) if humor is not None else None,
            warmth_boundary=str(warmth) if warmth is not None else None,
        )


def _safe_mapping(value: dict[str, Any] | None) -> dict[str, Any]:
    return dict(value or {})


_PERSONA_STATE_MODULATION_FIELDS = frozenset(
    {
        "voice_texture",
        "signature_phrasing",
        "preferred_moves",
        "forbidden_moves",
        "lexical_bias",
        "metaphor_bias",
        "humor_boundary",
        "warmth_boundary",
    }
)

_ENGINE_OWNED_STATE_FIELDS = frozenset(
    {
        "state_id",
        "canonical_slot",
        "name",
        "core_function",
        "closeness",
        "pressure",
        "risk_posture",
        "expressive_temperature",
        "relationship_contract",
        "enter_when",
        "avoid_when",
        "forbid",
    }
)


def _normalize_state_modulations(
    value: Mapping[str, Any] | None,
) -> dict[str, PersonaStateModulation]:
    """Validate and convert raw manifest data into state modulation objects."""
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise CartridgeDescriptorError("state_modulations must be an object")

    from .communication_state import get_communication_state, get_communication_state_by_slot

    def _resolve_state_id(state_ref: str) -> str:
        if state_ref.startswith("St"):
            return get_communication_state_by_slot(state_ref).state_id
        return get_communication_state(state_ref).state_id

    resolved: dict[str, PersonaStateModulation] = {}
    for state_ref, raw in value.items():
        if not isinstance(state_ref, str):
            raise CartridgeDescriptorError("state modulation keys must be strings")
        if not isinstance(raw, Mapping):
            raise CartridgeDescriptorError("state modulation value must be an object")

        if isinstance(raw, PersonaStateModulation):
            state_id = _resolve_state_id(state_ref)
            if state_id in resolved:
                raise CartridgeDescriptorError(f"duplicate modulation for state: {state_id}")
            resolved[state_id] = raw
            continue

        unknown = set(raw) - _PERSONA_STATE_MODULATION_FIELDS
        if unknown:
            if _ENGINE_OWNED_STATE_FIELDS.intersection(unknown):
                raise CartridgeDescriptorError(
                    f"cartridge cannot redefine engine-owned fields: {sorted(_ENGINE_OWNED_STATE_FIELDS.intersection(unknown))}"
                )
            raise CartridgeDescriptorError(f"unsupported modulation fields: {sorted(unknown)}")

        tuple_fields = (
            "voice_texture",
            "signature_phrasing",
            "preferred_moves",
            "forbidden_moves",
            "lexical_bias",
            "metaphor_bias",
        )
        kwargs: dict[str, Any] = {}
        for field_name in tuple_fields:
            raw_val = raw.get(field_name, ())
            if not isinstance(raw_val, (list, tuple)) or not all(isinstance(item, str) for item in raw_val):
                raise CartridgeDescriptorError(f"{field_name} must be a list of strings")
            kwargs[field_name] = tuple(raw_val)

        for field_name in ("humor_boundary", "warmth_boundary"):
            val = raw.get(field_name)
            if val is not None and not isinstance(val, str):
                raise CartridgeDescriptorError(f"{field_name} must be a string or null")
            kwargs[field_name] = val

        state_id = _resolve_state_id(state_ref)
        if state_id in resolved:
            raise CartridgeDescriptorError(f"duplicate modulation for state: {state_id}")
        resolved[state_id] = PersonaStateModulation(**kwargs)

    return resolved


@dataclass(slots=True)
class CartridgeDescriptor:
    """First-class cartridge descriptor with optional meaning sections."""

    id: str
    name: str | None = None
    version: str = CARTRIDGE_DESCRIPTOR_VERSION
    active: bool = True
    system_prompt: str | None = None
    default_temperature: float | None = None
    default_max_tokens: int | None = None
    default_history_limit: int | None = None
    governance_profile: CartridgeGovernanceProfile | None = None
    values: dict[str, Any] | None = None
    disposition: dict[str, Any] | None = None
    mythology: dict[str, Any] | None = None
    culture: dict[str, Any] | None = None
    preferences: dict[str, Any] | None = None
    boundaries: dict[str, Any] | None = None
    relationships: dict[str, Any] | None = None
    goals: dict[str, Any] | None = None
    state_modulations: Mapping[str, Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._validate_defaults()

        if self.governance_profile is None:
            self.governance_profile = CartridgeGovernanceProfile(cartridge_id=self.id)

        self.values = _safe_mapping(self.values)
        self.disposition = _safe_mapping(self.disposition)
        self.mythology = _safe_mapping(self.mythology)
        self.culture = _safe_mapping(self.culture)
        self.preferences = _safe_mapping(self.preferences)
        self.boundaries = _safe_mapping(self.boundaries)
        self.relationships = _safe_mapping(self.relationships)
        self.goals = _safe_mapping(self.goals)
        if self.state_modulations is not None and all(
            isinstance(item, PersonaStateModulation) for item in self.state_modulations.values()
        ):
            self.state_modulations = dict(self.state_modulations)
        else:
            self.state_modulations = _normalize_state_modulations(self.state_modulations)

    def _validate_defaults(self) -> None:
        """Validate optional engine-honored defaults with small, safe checks."""
        if self.system_prompt is not None and not isinstance(self.system_prompt, str):
            raise CartridgeDescriptorError("system_prompt must be a string if set")

        if self.default_temperature is not None:
            if isinstance(self.default_temperature, bool) or not isinstance(
                self.default_temperature, (int, float)
            ):
                raise CartridgeDescriptorError("default_temperature must be numeric if set")

        if self.default_max_tokens is not None:
            if isinstance(self.default_max_tokens, bool) or not isinstance(
                self.default_max_tokens, int
            ):
                raise CartridgeDescriptorError("default_max_tokens must be an integer if set")
            if self.default_max_tokens <= 0:
                raise CartridgeDescriptorError("default_max_tokens must be positive if set")

        if self.default_history_limit is not None:
            if isinstance(self.default_history_limit, bool) or not isinstance(
                self.default_history_limit, int
            ):
                raise CartridgeDescriptorError(
                    "default_history_limit must be an integer if set"
                )
            if self.default_history_limit < 0:
                raise CartridgeDescriptorError(
                    "default_history_limit must be >= 0 if set"
                )

    def meaning_sections(self) -> dict[str, dict[str, Any]]:
        sections = {
            "values": self.values or {},
            "disposition": self.disposition or {},
            "mythology": self.mythology or {},
            "culture": self.culture or {},
            "preferences": self.preferences or {},
            "boundaries": self.boundaries or {},
            "relationships": self.relationships or {},
            "goals": self.goals or {},
        }
        if self.state_modulations:
            sections["state_modulations"] = {
                state_id: asdict(modulation)
                for state_id, modulation in self.state_modulations.items()
            }
        return sections

    def modulation_for_state(self, state_ref: str) -> PersonaStateModulation | None:
        """Return this cartridge's modulation for a canonical state, when declared."""
        from .communication_state import get_communication_state, get_communication_state_by_slot

        if state_ref.startswith("St"):
            state_id = get_communication_state_by_slot(state_ref).state_id
        else:
            state_id = get_communication_state(state_ref).state_id
        return (self.state_modulations or {}).get(state_id)

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if self.state_modulations:
            d["state_modulations"] = {
                k: v.as_dict() if isinstance(v, PersonaStateModulation) else (v.as_dict() if hasattr(v, "as_dict") else copy.deepcopy(v))
                for k, v in self.state_modulations.items()
            }
        return d


def cartridge_from_id(cartridge_id: str) -> CartridgeDescriptor:
    return CartridgeDescriptor(id=cartridge_id)
