"""TemporalPacket contract for the ARCHE Temporal Organ."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class TemporalPacket:
    """Canonical time-awareness packet consumed by ARCHE subsystems."""

    packet_id: str = field(default_factory=lambda: str(uuid4()))
    now: datetime | None = None
    previous_interaction: datetime | None = None
    elapsed_seconds: float | None = None
    elapsed_silence: str = "unknown"
    momentum: str = "new"
    cooling: str = "none"
    trust: int = 5
    relationship_stage: str = "new"
    relationship_age_days: int = 0
    turn_count: int = 0
    time_decay: float = 0.0
    entropy_pressure: float = 0.0
    entropy_band: str = "stable"
    state_bias: str = "maintain"
    state_drift: tuple[str, str] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable representation."""
        data = asdict(self)
        if self.now:
            data["now"] = self.now.isoformat()
        if self.previous_interaction:
            data["previous_interaction"] = self.previous_interaction.isoformat()
        return data
