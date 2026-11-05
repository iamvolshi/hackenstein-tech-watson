"""Core seed scaffold for ARCHEngine.

Core assembles intent.
Core does not reason.
Core does not express.
Core emits ResponseSeed.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

from .persona_modulation_processor import ResolvedPersonaModulation


@dataclass(slots=True)
class ResponseSeed:
    state: str
    mode: str
    mediator_posture: str

    tribunal_summary: str = ""
    delivery_policy: dict[str, Any] = field(default_factory=dict)
    signals: dict[str, float] = field(default_factory=dict)
    memory_context: str = ""
    meaning_sections: dict[str, dict[str, Any]] = field(default_factory=dict)
    confidence: float = 0.0
    constraints: list[str] = field(default_factory=list)
    resolved_persona_modulation: ResolvedPersonaModulation | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {seed_field.name: getattr(self, seed_field.name) for seed_field in fields(self)}


class Core:
    """Intent assembly organ."""

    def assemble_seed(
        self,
        *,
        state: str,
        mode: str,
        mediator_posture: str,
        tribunal_summary: str = "",
        delivery_policy: dict[str, Any] | None = None,
        signals: dict[str, float] | None = None,
        memory_context: str = "",
        meaning_sections: dict[str, dict[str, Any]] | None = None,
        confidence: float = 0.0,
        constraints: list[str] | None = None,
        resolved_persona_modulation: ResolvedPersonaModulation | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ResponseSeed:

        return ResponseSeed(
            state=state,
            mode=mode,
            mediator_posture=mediator_posture,
            tribunal_summary=tribunal_summary,
            delivery_policy=delivery_policy or {},
            signals=signals or {},
            memory_context=memory_context,
            meaning_sections=meaning_sections or {},
            confidence=confidence,
            constraints=constraints or [],
            resolved_persona_modulation=resolved_persona_modulation,
            metadata=metadata or {},
        )
