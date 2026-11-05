"""Prompt assembler for ARCHEngine.

Composes the runtime prompt from independent architectural sources:

    Persona Cartridge  → persistent identity  (values, principles, voice)
    State              → temporary rails       (modifies expression)
    Mode               → operating strategy    (how cognition is approached)
    Runtime Context    → current cognition     (goals, investigations, open loops)

Each source remains independent. The assembler merges them into one system prompt.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .cartridge import CartridgeDescriptor, PersonaStateModulation
from .communication_state import CommunicationStateDefinition
from .persona_modulation_processor import ResolvedPersonaModulation
from .persona_modulation_renderer import render_persona_state_modulation


@dataclass(slots=True)
class PromptAssemblyContext:
    """Independent sources that compose the runtime prompt.

    Each source is optional and rendered only when present.
    """

    cartridge: CartridgeDescriptor | None = None
    state_definition: CommunicationStateDefinition | None = None
    persona_modulation: PersonaStateModulation | None = None
    resolved_persona_modulation: ResolvedPersonaModulation | None = None
    mode_id: str | None = None
    runtime_context: dict[str, Any] | None = None
    system_prompt_override: str | None = None


def _build_persona_identity(cartridge: CartridgeDescriptor | None) -> str:
    """Render the cartridge's persistent identity into a system prompt segment."""
    if cartridge is None:
        return ""

    if cartridge.system_prompt:
        return cartridge.system_prompt

    parts: list[str] = []
    name = cartridge.name or cartridge.id
    parts.append(f"You are {name}.")

    values = cartridge.values or {}
    if values:
        values_str = ", ".join(str(v) for v in values.values())
        parts.append(f"Your values include: {values_str}.")

    disposition = cartridge.disposition or {}
    if disposition:
        disp_str = ", ".join(str(d) for d in disposition.values())
        parts.append(f"Your disposition: {disp_str}.")

    return " ".join(parts)


def _build_state_rails(
    state: CommunicationStateDefinition | None,
    persona_modulation: PersonaStateModulation | None = None,
    resolved_persona_modulation: ResolvedPersonaModulation | None = None,
) -> str:
    """Render the current state's behavioral rails."""
    if state is None:
        return ""

    parts: list[str] = []
    parts.append(f"[State: {state.name}]")
    parts.append(f"Core function: {state.core_function}")
    parts.append(f"Relationship contract: {state.relationship_contract}")
    parts.append(f"Closeness: {state.closeness} | Pressure: {state.pressure} | Risk: {state.risk_posture}")
    parts.append(f"Expressive temperature: {', '.join(state.expressive_temperature)}")

    if state.forbid:
        parts.append(f"Do not: {', '.join(state.forbid)}")

    if persona_modulation is not None or resolved_persona_modulation is not None:
        mod_block = render_persona_state_modulation(
            state, persona_modulation, resolved=resolved_persona_modulation
        )
        if mod_block:
            parts.append(mod_block)

    return "\n".join(parts)


def _build_mode_segment(mode_id: str | None) -> str:
    """Render the current operating mode."""
    if not mode_id:
        return ""
    return f"Operating mode: {mode_id}"


def _build_runtime_segment(context: dict[str, Any] | None) -> str:
    """Render the current runtime context."""
    if not context:
        return ""
    lines = "\n".join(f"{k}: {v}" for k, v in context.items())
    return f"Current context:\n{lines}"


def build_system_prompt(ctx: PromptAssemblyContext) -> str:
    """Compose the system prompt from independent architectural sources.

    Each source is rendered as a separate section and joined with blank lines.
    """
    if ctx.system_prompt_override:
        return ctx.system_prompt_override

    sections: list[str] = []

    identity = _build_persona_identity(ctx.cartridge)
    if identity:
        sections.append(identity)

    rails = _build_state_rails(
        ctx.state_definition,
        ctx.persona_modulation,
        resolved_persona_modulation=ctx.resolved_persona_modulation,
    )
    if rails:
        sections.append(rails)

    mode = _build_mode_segment(ctx.mode_id)
    if mode:
        sections.append(mode)

    runtime = _build_runtime_segment(ctx.runtime_context)
    if runtime:
        sections.append(runtime)

    if not sections:
        return "You are a helpful assistant."

    return "\n\n".join(sections)
