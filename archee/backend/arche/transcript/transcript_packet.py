"""TranscriptPacket contract for ARCHEngine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class TranscriptPacket:
    """Canonical packet for current-session transcript evidence."""

    packet_id: str = field(default_factory=lambda: str(uuid4()))
    turn_count: int = 0
    returned_turns: int = 0
    transcript_text: str = ""
    summary: str = ""
    relevant_turns: list[dict[str, Any]] = field(default_factory=list)
    earliest_turn: int | None = None
    latest_turn: int | None = None
    intent_detected: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
