"""
Myth Interface primitives for ARCHEngine.

MIF is the Myth Interface layer that converts accumulated memory residue,
archive snapshots, seed evidence, and repeated patterns into governed meaning
pressure.

MIF does not retrieve raw memory, fabricate certainty, or execute behavior.
It turns stored evidence into meaning-bearing pressure for Agents, Whisperers,
Tribunal, and Core Assembly.

Memory remembers.
Archive preserves evidence.
Seeds keep questions alive.
Myth tells the engine what patterns mean without inventing certainty.

These objects are structural only. They do not retrieve, infer, enforce, or
execute behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .pressure import PressurePacket
from .seeds import SeedEvidence


MYTH_INTERFACE_VERSION = "0.1.0"


@dataclass(slots=True)
class MythResidue:
    """Meaning residue accumulated from repeated evidence or experience."""

    residue_id: str = field(default_factory=lambda: str(uuid4()))
    source: str = "unknown"
    label: str | None = None
    summary: str | None = None
    weight: float = 0.0
    confidence: float = 0.0
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable myth residue record."""
        return asdict(self)


@dataclass(slots=True)
class MythPattern:
    """Recurring pattern recognized across residue, archive, and seeds."""

    pattern_id: str = field(default_factory=lambda: str(uuid4()))
    label: str | None = None
    residues: list[MythResidue] = field(default_factory=list)
    seed_evidence: list[SeedEvidence] = field(default_factory=list)
    weight: float = 0.0
    confidence: float = 0.0
    status: str = "emerging"
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable myth pattern."""
        return asdict(self)


@dataclass(slots=True)
class MeaningPressure:
    """Governed meaning pressure produced by MIF.

    Meaning pressure may bias Agents, Whisperers, Tribunal, or Core Assembly,
    but it is not primary evidence and does not force certainty.
    """

    pressure_id: str = field(default_factory=lambda: str(uuid4()))
    packet_id: str | None = None
    pattern: MythPattern | None = None
    pressure_packet: PressurePacket | None = None
    target: str | None = None
    confidence: float = 0.0
    admissible: bool | None = None
    created_ts: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable meaning pressure record."""
        return asdict(self)


@dataclass(slots=True)
class MythInterfaceTrace:
    """Operator-visible Myth Interface trace."""

    packet_id: str | None = None
    residues: list[MythResidue] = field(default_factory=list)
    patterns: list[MythPattern] = field(default_factory=list)
    meaning_pressure: list[MeaningPressure] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Myth Interface trace."""
        return asdict(self)
