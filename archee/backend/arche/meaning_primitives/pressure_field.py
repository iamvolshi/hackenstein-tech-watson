"""Meaning pressure field primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .meaning_pressure import MeaningPressure
from .shared import now_utc_iso


@dataclass(slots=True)
class MeaningPressureField:
    """Inert pressure boundary.

    The field records pressure structure only. It does not allocate attention,
    focus papers, select behavior, or mutate meaning records.
    """

    field_id: str = field(default_factory=lambda: str(uuid4()))
    pressures: list[MeaningPressure] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pressure field snapshot."""
        return asdict(self)

    def add_pressure(self, pressure: MeaningPressure) -> MeaningPressure:
        """Append a pressure signal without applying it downstream."""
        self.pressures.append(pressure)
        return pressure


def create_meaning_pressure_field(
    *,
    pressures: list[MeaningPressure] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> MeaningPressureField:
    """Create an inert meaning pressure field."""
    return MeaningPressureField(
        pressures=list(pressures or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )
