"""Shared ARCHE signal contract.

Every sniffer domain emits this small shape instead of returning private
structures directly into Core, Tribunal, or Delivery. Text sniffers, network
sniffers, memory sniffers, and later system/runtime sniffers can all speak this
format.

This is the bridge between detection and V13 attention / triage / judgment.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal


SIGNAL_CONTRACT_VERSION = "0.2.0"

SignalDomain = Literal["text", "network", "memory", "system", "packet", "unknown"]


@dataclass(slots=True)
class Signal:
    """Normalized ARCHE signal emitted by any sniffer domain."""

    source_domain: SignalDomain
    signal_type: str
    weight: float
    confidence: float = 1.0
    source_id: str = "local"
    evidence: str | None = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.weight = _clamp01(self.weight)
        self.confidence = _clamp01(self.confidence)

    @property
    def effective_weight(self) -> float:
        """Weight after confidence is applied."""
        return round(self.weight * self.confidence, 4)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable signal."""
        data = asdict(self)
        data["effective_weight"] = self.effective_weight
        return data


@dataclass(slots=True)
class SignalBatch:
    """Collection wrapper for signals from one input/event."""

    packet_id: str | None = None
    signals: list[Signal] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def add(self, signal: Signal) -> None:
        self.signals.append(signal)

    def extend(self, signals: list[Signal]) -> None:
        self.signals.extend(signals)

    def by_domain(self, domain: SignalDomain) -> list[Signal]:
        return [signal for signal in self.signals if signal.source_domain == domain]

    def by_type(self, signal_type: str) -> list[Signal]:
        return [signal for signal in self.signals if signal.signal_type == signal_type]

    def total_effective_weight(self) -> float:
        return round(sum(signal.effective_weight for signal in self.signals), 4)

    def as_dict(self) -> dict[str, Any]:
        return {
            "packet_id": self.packet_id,
            "signals": [signal.as_dict() for signal in self.signals],
            "total_effective_weight": self.total_effective_weight(),
            "metadata": self.metadata,
        }


def risk_points_to_weight(points: int | float, ceiling: int | float = 100) -> float:
    """Convert legacy 0-100 risk points into normalized signal weight."""
    if ceiling <= 0:
        return 0.0
    return _clamp01(float(points) / float(ceiling))


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
