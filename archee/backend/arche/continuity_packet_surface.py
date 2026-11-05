"""Read surface for continuity handoff packets.

This module exposes compact read helpers for an already-built
ContinuityHandoffPacket. It does not build the continuity spine, execute state,
call providers, or persist storage.
"""

from __future__ import annotations

from typing import Any

from .continuity_packet_from_state import ContinuityHandoffPacket


def continuity_packet_payload(packet: ContinuityHandoffPacket) -> dict[str, Any]:
    """Return the packet's serializable payload."""
    return packet.as_payload()


def continuity_packet_summary(packet: ContinuityHandoffPacket) -> dict[str, Any]:
    """Return a compact summary suitable for lightweight consumers."""
    return {
        "packet_id": packet.packet_id,
        "state_id": packet.state_id,
        "mode_id": packet.mode_id,
        "authorized": packet.authorized,
        "delivery_text": packet.delivery_text,
        "meaning_count": len(packet.meaning_ids),
        "myth_count": len(packet.myth_ids),
        "seed_count": len(packet.seed_ids),
        "timeline_count": len(packet.timeline),
        "has_timeline": bool(packet.timeline),
        "path_length": len(packet.continuity_path),
        "source": packet.metadata.get("source"),
    }


def continuity_packet_ids(packet: ContinuityHandoffPacket) -> dict[str, list[str]]:
    """Return continuity ids grouped by record family."""
    return {
        "meaning_ids": list(packet.meaning_ids),
        "myth_ids": list(packet.myth_ids),
        "seed_ids": list(packet.seed_ids),
    }
