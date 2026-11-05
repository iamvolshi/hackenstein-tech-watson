"""Consumer-ready view for public continuity packet data.

This module accepts only plain continuity payload, summary, and id dictionaries.
It does not import internal continuity packet modules.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ContinuityConsumerView:
    """Minimal downstream view of a continuity handoff."""

    packet_id: str
    state_id: str
    mode_id: str
    authorized: bool
    delivery_text: str
    meaning_ids: list[str] = field(default_factory=list)
    myth_ids: list[str] = field(default_factory=list)
    seed_ids: list[str] = field(default_factory=list)
    timeline_count: int = 0
    timeline_lines: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_prompt_lines(self) -> list[str]:
        """Return stable, compact lines for downstream context assembly."""
        lines = [
            f"packet_id={self.packet_id}",
            f"state_id={self.state_id}",
            f"mode_id={self.mode_id}",
            f"authorized={self.authorized}",
            f"delivery_text={self.delivery_text}",
            f"meaning_ids={','.join(self.meaning_ids)}",
            f"myth_ids={','.join(self.myth_ids)}",
            f"seed_ids={','.join(self.seed_ids)}",
            f"timeline_count={self.timeline_count}",
        ]
        lines.extend(self.timeline_lines)
        return lines


def build_continuity_consumer_view(
    *,
    payload: dict[str, Any],
    summary: dict[str, Any],
    ids: dict[str, list[str]],
) -> ContinuityConsumerView:
    """Build a consumer view from public continuity API outputs."""
    state = payload.get("state", {})
    continuity = payload.get("continuity", {})
    chronology = payload.get("chronology", {})
    timeline_lines = list(chronology.get("timeline_lines", []))
    timeline_count = int(summary.get("timeline_count", len(timeline_lines)) or 0)
    return ContinuityConsumerView(
        packet_id=str(summary.get("packet_id") or payload.get("packet_id") or ""),
        state_id=str(summary.get("state_id") or state.get("state_id") or ""),
        mode_id=str(summary.get("mode_id") or state.get("mode_id") or ""),
        authorized=bool(summary.get("authorized") if "authorized" in summary else state.get("authorized", False)),
        delivery_text=str(summary.get("delivery_text") or continuity.get("delivery_text") or ""),
        meaning_ids=list(ids.get("meaning_ids", [])),
        myth_ids=list(ids.get("myth_ids", [])),
        seed_ids=list(ids.get("seed_ids", [])),
        timeline_count=timeline_count,
        timeline_lines=timeline_lines,
        metadata={"source": "continuity_public_api", "packet_source": summary.get("source")},
    )
