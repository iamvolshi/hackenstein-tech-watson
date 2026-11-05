"""Observation to Chamber handoff helper."""

from __future__ import annotations

from typing import Any

from ..observation import DetectedEvent, TriageDecision
from .chamber_frame import ChamberFrame


def build_chamber_frame_from_observation(
    *,
    packet_id: str | None = None,
    events: list[DetectedEvent] | None = None,
    triage: TriageDecision | None = None,
    metadata: dict[str, Any] | None = None,
) -> ChamberFrame:
    """Build a Chamber frame from observation-layer output."""
    resolved_packet_id = packet_id or (triage.packet_id if triage else None)
    return ChamberFrame(
        packet_id=resolved_packet_id,
        triage=triage,
        events=events or [],
        metadata=metadata or {},
    )
