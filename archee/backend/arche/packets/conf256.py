"""CONF256 packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class CONF256Packet:
    """Confidence and belief packet.

    CONF256 carries the working confidence object; long evidence still belongs in
    Archive or sidecar records.
    """

    confidence_id: str = field(default_factory=lambda: str(uuid4()))
    linked_packet_id: str | None = None
    family: str = "CONF256"
    confidence_score: float = 0.0
    certainty_score: float = 0.0
    evidence_strength: float = 0.0
    counterevidence_strength: float = 0.0
    source_engines: tuple[str, ...] = ()
    disagreement: dict[str, float] = field(default_factory=dict)
    freshness: float = 1.0
    memory_backed: bool = False
    needs_review: bool = False
    sidecar_id: str | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable CONF256 packet."""
        return asdict(self)
