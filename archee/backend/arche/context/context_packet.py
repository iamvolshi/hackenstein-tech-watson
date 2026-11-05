"""ContextPacket contract for ARCHEngine."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from ..temporal import TemporalPacket
from ..transcript import TranscriptPacket


@dataclass(slots=True)
class ContextPacket:
    """Canonical context packet composed from ARCHE organs."""

    packet_id: str = field(default_factory=lambda: str(uuid4()))
    temporal: TemporalPacket | None = None
    transcript: TranscriptPacket | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.temporal:
            data["temporal"] = self.temporal.as_dict()
        if self.transcript:
            data["transcript"] = self.transcript.as_dict()
        return data
