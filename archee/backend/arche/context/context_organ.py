"""Context Organ evaluator for ARCHEngine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..temporal import TemporalOrgan
from ..transcript import TranscriptOrgan
from .context_packet import ContextPacket


@dataclass(slots=True)
class ContextOrgan:
    """Compose temporal and transcript context into one packet."""

    temporal_organ: TemporalOrgan = field(default_factory=TemporalOrgan)
    transcript_organ: TranscriptOrgan = field(default_factory=TranscriptOrgan)

    def evaluate(
        self,
        session: dict[str, Any],
        query: str = "",
        history: list[dict[str, Any]] | None = None,
        current_time: datetime | None = None,
        current_zone: str | None = None,
        current_state: str | None = None,
        force_transcript: bool = False,
    ) -> ContextPacket:
        turns = history if history is not None else list(session.get("rk_history", []) or [])
        temporal = self.temporal_organ.evaluate(
            session=session,
            history=turns,
            current_time=current_time,
            current_zone=current_zone,
            current_state=current_state,
        )
        transcript = self.transcript_organ.evaluate(
            session=session,
            query=query,
            history=turns,
            force=force_transcript,
        )
        return ContextPacket(
            temporal=temporal,
            transcript=transcript,
            metadata={"source": "ContextOrgan", "organ_version": "0.1.0"},
        )
