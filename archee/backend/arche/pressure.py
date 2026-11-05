"""
Pressure primitives for ARCHEngine.

ARCHE is an attention allocation and pressure management architecture.
Observations create packets. Packets create pressure. Pressure accumulates.
Tribunal determines admissibility and authority.

These objects are structural only. They do not calculate, enforce, or execute
behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


PRESSURE_VERSION = "0.1.0"


@dataclass(slots=True)
class PressurePacket:
    """Atomic pressure record created from admissible or candidate evidence."""

    pressure_id: str = field(default_factory=lambda: str(uuid4()))
    source: str = "unknown"
    domain: str | None = None
    value: float = 0.0
    confidence: float = 0.0
    admissible: bool | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pressure packet."""
        return asdict(self)


@dataclass(slots=True)
class PressureStack:
    """Accumulated pressure held for governance review."""

    packet_id: str | None = None
    packets: list[PressurePacket] = field(default_factory=list)
    total_pressure: float = 0.0
    admissible_pressure: float = 0.0
    resistance: float = 0.0
    rupture_threshold: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pressure stack."""
        return asdict(self)


@dataclass(slots=True)
class PressurePot:
    """State-lock prevention container.

    Pressure Pot tracks accumulated mismatch pressure so Ego cannot indefinitely
    freeze the system in an unproductive posture.
    """

    packet_id: str | None = None
    ego_resistance: float = 0.0
    novelty_pressure: float = 0.0
    drift_pressure: float = 0.0
    accumulated_pressure: float = 0.0
    rupture_threshold: float = 1.0
    ruptured: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pressure pot snapshot."""
        return asdict(self)


@dataclass(slots=True)
class PressureTrace:
    """Operator-visible pressure trace for diagnostics."""

    packet_id: str | None = None
    stack: PressureStack = field(default_factory=PressureStack)
    pot: PressurePot = field(default_factory=PressurePot)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pressure trace."""
        return asdict(self)
