"""SYS64 packet primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class SYS64Packet:
    """Fast behavioral control packet.

    SYS64 carries shadows and pointers, not full explanations.
    """

    packet_id: str
    family: str = "SYS64"
    state: str | None = None
    mode: str | None = None
    attention_priority: int = 0
    risk_score: float = 0.0
    trust_score: float = 0.0
    confidence_score: float = 0.0
    novelty_score: float = 0.0
    contradiction_score: float = 0.0
    memory_hit_score: float = 0.0
    tribunal_bits: int = 0
    routing_hint: str | None = None
    outcome_id: str | None = None
    sidecar_id: str | None = None
    flags: dict[str, bool] = field(default_factory=dict)
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable SYS64 packet."""
        return asdict(self)
