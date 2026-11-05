"""Request assembler for ARCHEngine.

This module assembles model-facing requests from engine context,
cartridge configuration, and user input.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .cartridge import CartridgeDescriptor
from .providers.base import ProviderRequest


@dataclass(slots=True)
class AssemblerContext:
    """Context for assembling a provider request."""

    packet_id: str
    user_input: str
    cartridge: CartridgeDescriptor | None = None
    session_metadata: dict[str, Any] = field(default_factory=dict)
    system_prompt_override: str | None = None
    history: tuple[tuple[str, str | None], ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


def build_default_system_prompt(cartridge: CartridgeDescriptor | None = None) -> str:
    """Build a default system prompt based on cartridge configuration.

    Args:
        cartridge: Optional cartridge descriptor for persona-specific prompts.

    Returns:
        A system prompt string.
    """
    if cartridge is None:
        return "You are a helpful assistant."

    if cartridge.system_prompt:
        return cartridge.system_prompt

    name = cartridge.name or cartridge.id
    values = cartridge.values or {}
    disposition = cartridge.disposition or {}

    parts = [f"You are {name}."]

    if values:
        values_str = ", ".join(str(v) for v in values.values())
        parts.append(f"Your values include: {values_str}.")

    if disposition:
        disp_str = ", ".join(str(d) for d in disposition.values())
        parts.append(f"Your disposition: {disp_str}.")

    return " ".join(parts)


def assemble_provider_request(
    ctx: AssemblerContext,
    temperature: float = 0.7,
    max_tokens: int | None = None,
) -> ProviderRequest:
    """Assemble a provider request from context.

    Args:
        ctx: The assembler context containing all necessary information.
        temperature: Model temperature setting.
        max_tokens: Maximum tokens to generate.

    Returns:
        A ProviderRequest ready to be sent to a provider.
    """
    system_prompt = ctx.system_prompt_override or build_default_system_prompt(ctx.cartridge)

    # Build the user-facing prompt by combining context with user input
    prompt_parts = []

    if ctx.session_metadata:
        context_lines = "\n".join(f"{k}: {v}" for k, v in ctx.session_metadata.items())
        prompt_parts.append(f"Context:\n{context_lines}")

    if ctx.history:
        history_lines = []
        for user_message, response_content in ctx.history:
            history_lines.append(f"User: {user_message}")
            if response_content is not None:
                history_lines.append(f"Assistant: {response_content}")
        prompt_parts.append("Conversation so far:\n" + "\n".join(history_lines))

    prompt_parts.append(ctx.user_input)

    prompt = "\n\n".join(prompt_parts)

    return ProviderRequest(
        packet_id=ctx.packet_id,
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=temperature,
        max_tokens=max_tokens,
        metadata=ctx.metadata,
    )
