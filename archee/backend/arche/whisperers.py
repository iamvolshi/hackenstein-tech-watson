"""
Whisperer primitives for ARCHEngine.

Whisperers are long-horizon pressure influences. They do not create primary
evidence and they do not hold final authority. They shape pressure before
Tribunal review.

Current Whisperers:
- Ego: stability / resistance to unnecessary state change
- Novelty: adaptation / attention to new signal
- Drift: long-horizon mismatch pressure

These objects are structural only. They do not calculate, enforce, or execute
behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .pressure import PressurePacket, PressureTrace


WHISPERER_VERSION = "0.1.0"


@dataclass(slots=True)
class WhispererSignal:
    """Signal emitted by a Whisperer.

    This signal can shape pressure, but it is not primary evidence and does not
    decide authority.
    """

    signal_id: str = field(default_factory=lambda: str(uuid4()))
    whisperer: str = "unknown"
    packet_id: str | None = None
    pressure_packet: PressurePacket | None = None
    recommendation: str | None = None
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Whisperer signal."""
        return asdict(self)


@dataclass(slots=True)
class EgoWhisperer:
    """Ego Whisperer.

    Ego maintains stability and resists unnecessary state change.
    """

    name: str = "ego"
    stability_bias: float = 0.0
    resistance: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Ego Whisperer snapshot."""
        return asdict(self)


@dataclass(slots=True)
class NoveltyWhisperer:
    """Novelty Whisperer.

    Novelty tracks new, unexplored, or ignored signals that may deserve
    adaptation.
    """

    name: str = "novelty"
    novelty_pressure: float = 0.0
    ignored_signal_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Novelty Whisperer snapshot."""
        return asdict(self)


@dataclass(slots=True)
class DriftWhisperer:
    """Drift Whisperer.

    Drift tracks long-horizon mismatch between current posture and accumulated
    reality.
    """

    name: str = "drift"
    drift_pressure: float = 0.0
    mismatch_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Drift Whisperer snapshot."""
        return asdict(self)


@dataclass(slots=True)
class WhispererField:
    """Active Whisperer field for a packet or runtime moment."""

    packet_id: str | None = None
    ego: EgoWhisperer = field(default_factory=EgoWhisperer)
    novelty: NoveltyWhisperer = field(default_factory=NoveltyWhisperer)
    drift: DriftWhisperer = field(default_factory=DriftWhisperer)
    signals: list[WhispererSignal] = field(default_factory=list)
    pressure_trace: PressureTrace = field(default_factory=PressureTrace)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Whisperer field."""
        return asdict(self)
