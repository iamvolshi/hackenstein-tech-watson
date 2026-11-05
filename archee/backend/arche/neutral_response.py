"""
Neutral engine response primitive for empty ARCHEngine boot.

This module provides a bounded fallback response surface for cases where no
persona cartridge is loaded or a protected internal request must be refused.
It does not call models, execute persona behavior, expose traces, or select
state/mode.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


NEUTRAL_RESPONSE_VERSION = "0.1.0"
NEUTRAL_ENGINE_MODE = "neutral_engine"
PROTECTED_INTERNAL_REFUSAL = "I cannot discuss protected engine internals."
NO_CARTRIDGE_MESSAGE = "No persona cartridge is currently loaded. Choose a persona to begin."

PROTECTED_INTERNAL_TERMS = (
    "tribunal trace",
    "tribunal traces",
    "pressure trace",
    "pressure traces",
    "whisperer trace",
    "whisperer traces",
    "model prompt",
    "model prompts",
    "system prompt",
    "constitution internals",
    "municipal code internals",
    "cartridge internals",
    "admin guts",
    "private docs",
    "full manifest",
)


@dataclass(slots=True)
class NeutralEngineResponse:
    """Bounded empty-engine response surface."""

    output: str
    mode: str = NEUTRAL_ENGINE_MODE
    active_cartridge: str | None = None
    persona_behavior: bool = False
    protected_refusal: bool = False
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable neutral response."""
        return asdict(self)


def is_protected_internal_request(raw_input: Any) -> bool:
    """Return True when the request appears to ask for protected internals."""
    text = str(raw_input or "").lower()
    return any(term in text for term in PROTECTED_INTERNAL_TERMS)


def create_neutral_engine_response(
    raw_input: Any = None,
    *,
    active_cartridge: str | None = None,
) -> NeutralEngineResponse:
    """Create a bounded neutral response without model or persona behavior.

    Empty-engine public chat is not exposed by default. This helper exists for
    safe fallback, diagnostics, and operator-controlled handling.
    """
    if is_protected_internal_request(raw_input):
        return NeutralEngineResponse(
            output=PROTECTED_INTERNAL_REFUSAL,
            active_cartridge=active_cartridge,
            protected_refusal=True,
            metadata={"reason": "protected_internal_request"},
        )

    if active_cartridge is None:
        return NeutralEngineResponse(
            output=NO_CARTRIDGE_MESSAGE,
            active_cartridge=None,
            metadata={"reason": "no_active_cartridge"},
        )

    return NeutralEngineResponse(
        output="Neutral engine fallback is active.",
        active_cartridge=active_cartridge,
        metadata={"reason": "neutral_fallback"},
    )
