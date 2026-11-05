"""Bounded processor for persona modulation packets.

This module converts a PersonaModulationPacket into a typed resolved result.
It validates, normalizes, and bounds cartridge modulation data without
interpreting prompt semantics, selecting state, enforcing mode or governance,
or claiming Tribunal authority.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .packets.persona_modulation import PersonaModulationPacket


PROCESSOR_VERSION = "0.1.0"

_MAX_TUPLE_LENGTH = 8
_MAX_STRING_LENGTH = 200
_MAX_BOUNDARY_LENGTH = 500


@dataclass(frozen=True, slots=True)
class ModulationProvenance:
    """Provenance record for one modulation processing result."""

    packet_id: str
    cartridge_id: str
    cartridge_version: str
    state_id: str
    source_field: str
    processor: str
    result_type: str
    disposition: str
    reason: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "packet_id": self.packet_id,
            "cartridge_id": self.cartridge_id,
            "cartridge_version": self.cartridge_version,
            "state_id": self.state_id,
            "source_field": self.source_field,
            "processor": self.processor,
            "result_type": self.result_type,
            "disposition": self.disposition,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class ResolvedPersonaModulation:
    """Typed resolved result of modulation processing.

    This is the output of the modulation processor, not raw cartridge data.
    """

    preferred_moves: tuple[str, ...] = ()
    forbidden_moves: tuple[str, ...] = ()
    humor_boundary: str | None = None
    warmth_boundary: str | None = None
    provenance: tuple[ModulationProvenance, ...] = ()


def _normalize_tuple(values: tuple[str, ...], field_name: str) -> tuple[str, ...]:
    """Deduplicate, limit cardinality, and bound string length."""
    seen: set[str] = set()
    result: list[str] = []
    for v in values:
        stripped = v.strip()
        if not stripped:
            continue
        if stripped in seen:
            continue
        if len(stripped) > _MAX_STRING_LENGTH:
            stripped = stripped[:_MAX_STRING_LENGTH]
        seen.add(stripped)
        result.append(stripped)
    return tuple(result[:_MAX_TUPLE_LENGTH])


def _normalize_boundary(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None
    if len(stripped) > _MAX_BOUNDARY_LENGTH:
        return stripped[:_MAX_BOUNDARY_LENGTH]
    return stripped


def process_persona_modulation(
    packet: PersonaModulationPacket | None,
) -> ResolvedPersonaModulation:
    """Process a modulation packet into a typed resolved result.

    When the packet is None or contains no meaningful data, returns
    a neutral result with absent provenance.
    """
    provenance: list[ModulationProvenance] = []
    base = {
        "packet_id": packet.packet_id if packet else "",
        "cartridge_id": packet.cartridge_id if packet else "",
        "cartridge_version": packet.cartridge_version if packet else "",
        "state_id": packet.state_id if packet else "",
        "processor": f"persona_modulation_processor/{PROCESSOR_VERSION}",
    }

    if packet is None:
        provenance.append(
            ModulationProvenance(
                **base,
                source_field="",
                result_type="absent",
                disposition="absent",
                reason="no modulation packet provided",
            )
        )
        return ResolvedPersonaModulation(provenance=tuple(provenance))

    preferred = _normalize_tuple(packet.preferred_moves, "preferred_moves")
    forbidden = _normalize_tuple(packet.forbidden_moves, "forbidden_moves")
    humor = _normalize_boundary(packet.humor_boundary)
    warmth = _normalize_boundary(packet.warmth_boundary)

    if preferred:
        provenance.append(
            ModulationProvenance(
                **base,
                source_field="preferred_moves",
                result_type="preference",
                disposition="accepted",
                reason=f"{len(preferred)} persona-preferred moves",
            )
        )

    if forbidden:
        provenance.append(
            ModulationProvenance(
                **base,
                source_field="forbidden_moves",
                result_type="prohibition",
                disposition="accepted",
                reason=f"{len(forbidden)} persona-forbidden moves",
            )
        )

    if humor is not None:
        provenance.append(
            ModulationProvenance(
                **base,
                source_field="humor_boundary",
                result_type="boundary",
                disposition="accepted",
                reason=f"humor bounded: {humor[:80]}",
            )
        )

    if warmth is not None:
        provenance.append(
            ModulationProvenance(
                **base,
                source_field="warmth_boundary",
                result_type="boundary",
                disposition="accepted",
                reason=f"warmth bounded: {warmth[:80]}",
            )
        )

    if not provenance:
        provenance.append(
            ModulationProvenance(
                **base,
                source_field="",
                result_type="empty",
                disposition="absent",
                reason="all modulation fields are empty",
            )
        )

    return ResolvedPersonaModulation(
        preferred_moves=preferred,
        forbidden_moves=forbidden,
        humor_boundary=humor,
        warmth_boundary=warmth,
        provenance=tuple(provenance),
    )
