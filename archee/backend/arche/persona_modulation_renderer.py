"""Canonical persona state modulation renderer for ARCHEngine.

Renders cartridge-owned persona state modulation into a deterministic,
canonical string block for prompt assembly and runtime provenance.
"""

from __future__ import annotations

from typing import Any

from .cartridge import PersonaStateModulation
from .communication_state import CommunicationStateDefinition
from .persona_modulation_processor import ResolvedPersonaModulation


def _resolve_state_label(state_ref: Any) -> str:
    if isinstance(state_ref, CommunicationStateDefinition):
        return state_ref.name

    if isinstance(state_ref, str):
        from .communication_state import (
            get_communication_state,
            get_communication_state_by_slot,
        )

        try:
            if state_ref.startswith("St"):
                return get_communication_state_by_slot(state_ref).name
            return get_communication_state(state_ref).name
        except KeyError:
            pass

        return state_ref.replace("_", " ").title()

    return str(state_ref)


def render_persona_state_modulation(
    state_ref: Any,
    modulation: PersonaStateModulation | None,
    resolved: ResolvedPersonaModulation | None = None,
) -> str:
    """Render a deterministic persona state modulation block.

    Fields are rendered in a fixed order:
      1. Voice Texture
      2. Signature Phrasing
      3. Preferred Moves
      4. Forbidden Moves
      5. Lexical Bias
      6. Metaphor Bias
      7. Humor Boundary
      8. Warmth Boundary

    Omits empty fields. Returns empty string if no fields are present.
    """
    if modulation is None and resolved is None:
        return ""

    voice_texture = modulation.voice_texture if modulation else ()
    signature_phrasing = modulation.signature_phrasing if modulation else ()
    preferred_moves = (
        resolved.preferred_moves
        if resolved and resolved.preferred_moves
        else (modulation.preferred_moves if modulation else ())
    )
    forbidden_moves = (
        resolved.forbidden_moves
        if resolved and resolved.forbidden_moves
        else (modulation.forbidden_moves if modulation else ())
    )
    lexical_bias = modulation.lexical_bias if modulation else ()
    metaphor_bias = modulation.metaphor_bias if modulation else ()
    humor_boundary = (
        resolved.humor_boundary
        if resolved and resolved.humor_boundary is not None
        else (modulation.humor_boundary if modulation else None)
    )
    warmth_boundary = (
        resolved.warmth_boundary
        if resolved and resolved.warmth_boundary is not None
        else (modulation.warmth_boundary if modulation else None)
    )

    lines: list[str] = []

    tuple_specs = [
        ("Voice Texture", voice_texture),
        ("Signature Phrasing", signature_phrasing),
        ("Preferred Moves", preferred_moves),
        ("Forbidden Moves", forbidden_moves),
        ("Lexical Bias", lexical_bias),
        ("Metaphor Bias", metaphor_bias),
    ]

    for label, items in tuple_specs:
        valid_items = [str(i).strip() for i in items if str(i).strip()]
        if valid_items:
            lines.append(f"{label}: {', '.join(valid_items)}")

    if humor_boundary is not None and humor_boundary.strip():
        lines.append(f"Humor Boundary: {humor_boundary.strip()}")

    if warmth_boundary is not None and warmth_boundary.strip():
        lines.append(f"Warmth Boundary: {warmth_boundary.strip()}")

    if not lines:
        return ""

    state_label = _resolve_state_label(state_ref)
    heading = f"[Persona State Modulation: {state_label}]"
    return f"{heading}\n" + "\n".join(lines)
