"""Compatibility facade for continuity handoff helpers.

Continuity packet builders and read surfaces live in dedicated modules.
This facade preserves a stable public import surface.
Do not add continuity domain logic here.
"""

from __future__ import annotations

from .continuity_packet_compose import compose_continuity_handoff_packet
from .continuity_packet_from_state import (
    ContinuityHandoffPacket,
    build_continuity_handoff_packet,
)
from .continuity_packet_surface import (
    continuity_packet_ids,
    continuity_packet_payload,
    continuity_packet_summary,
)

__all__ = [
    "ContinuityHandoffPacket",
    "build_continuity_handoff_packet",
    "compose_continuity_handoff_packet",
    "continuity_packet_ids",
    "continuity_packet_payload",
    "continuity_packet_summary",
]
