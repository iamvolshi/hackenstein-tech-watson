"""Persona modulation packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


PERSONA_MODULATION_PACKET_VERSION = "0.1.0"


@dataclass(frozen=True, slots=True)
class PersonaModulationPacket:
    """Canonical packet carrying cartridge state-modulation data.

    This packet is produced when the engine resolves a cartridge's
    PersonaStateModulation for the active Communication State. It is
    consumed by the modulation processor, not by Prompt Assembly directly.
    """

    packet_id: str
    created_ts: str
    cartridge_id: str
    cartridge_version: str
    state_id: str
    preferred_moves: tuple[str, ...] = ()
    forbidden_moves: tuple[str, ...] = ()
    humor_boundary: str | None = None
    warmth_boundary: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_persona_modulation_packet(
    *,
    cartridge_id: str,
    cartridge_version: str,
    state_id: str,
    preferred_moves: tuple[str, ...] = (),
    forbidden_moves: tuple[str, ...] = (),
    humor_boundary: str | None = None,
    warmth_boundary: str | None = None,
) -> PersonaModulationPacket:
    """Build a validated modulation packet from cartridge data."""
    return PersonaModulationPacket(
        packet_id=str(uuid4()),
        created_ts=datetime.now(timezone.utc).isoformat(),
        cartridge_id=cartridge_id,
        cartridge_version=cartridge_version,
        state_id=state_id,
        preferred_moves=preferred_moves,
        forbidden_moves=forbidden_moves,
        humor_boundary=humor_boundary,
        warmth_boundary=warmth_boundary,
    )
