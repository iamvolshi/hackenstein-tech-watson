"""Structured runtime provenance trace for persona state modulation.

Carries immutable execution trace data for persona state modulation
used during turn processing and prompt assembly.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from typing import Any

from .cartridge import CartridgeDescriptor, PersonaStateModulation
from .persona_modulation_processor import ResolvedPersonaModulation
from .persona_modulation_renderer import render_persona_state_modulation


@dataclass(frozen=True, slots=True)
class PersonaModulationTrace:
    """Immutable provenance record for persona state modulation used in a turn."""

    cartridge_id: str = ""
    cartridge_version: str = ""
    selected_state_id: str = ""
    has_modulation: bool = False
    normalized_modulation: dict[str, Any] = field(default_factory=dict)
    rendered_text: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe, JSON-compatible, defensively isolated dictionary."""
        return {
            "cartridge_id": self.cartridge_id,
            "cartridge_version": self.cartridge_version,
            "selected_state_id": self.selected_state_id,
            "has_modulation": self.has_modulation,
            "normalized_modulation": copy.deepcopy(self.normalized_modulation),
            "rendered_text": self.rendered_text,
            "metadata": copy.deepcopy(self.metadata),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> PersonaModulationTrace:
        """Construct a PersonaModulationTrace from a serialized dictionary."""
        return cls(
            cartridge_id=str(d.get("cartridge_id", "")),
            cartridge_version=str(d.get("cartridge_version", "")),
            selected_state_id=str(d.get("selected_state_id", "")),
            has_modulation=bool(d.get("has_modulation", False)),
            normalized_modulation=copy.deepcopy(d.get("normalized_modulation", {})),
            rendered_text=str(d.get("rendered_text", "")),
            metadata=copy.deepcopy(d.get("metadata", {})),
        )


def build_persona_modulation_trace(
    *,
    cartridge: CartridgeDescriptor | None,
    state_id: str,
    modulation: PersonaStateModulation | None,
    resolved: ResolvedPersonaModulation | None = None,
    state_ref: Any = None,
) -> PersonaModulationTrace:
    """Build an immutable PersonaModulationTrace snapshot."""
    cartridge_id = cartridge.id if cartridge else ""
    cartridge_version = cartridge.version if cartridge else ""
    target_state = state_ref if state_ref is not None else state_id

    rendered = render_persona_state_modulation(
        target_state, modulation, resolved=resolved
    )

    has_mod = modulation is not None or bool(rendered)

    norm_mod: dict[str, Any] = {}
    if modulation is not None:
        norm_mod = modulation.as_dict()

    return PersonaModulationTrace(
        cartridge_id=cartridge_id,
        cartridge_version=cartridge_version,
        selected_state_id=state_id,
        has_modulation=has_mod,
        normalized_modulation=norm_mod,
        rendered_text=rendered,
        metadata={
            "resolved_applied": resolved is not None,
        },
    )
