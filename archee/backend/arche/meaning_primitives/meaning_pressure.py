"""Meaning pressure primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .pressure_kinds import MeaningPressureKind
from .shared import now_utc_iso


@dataclass(slots=True)
class MeaningPressure:
    """A current pressure signal derived from meaning."""

    pressure_id: str = field(default_factory=lambda: str(uuid4()))
    kind: MeaningPressureKind = MeaningPressureKind.SALIENCE
    theme: str = ""
    weight: float = 0.0
    meaning_ids: list[str] = field(default_factory=list)
    reason: str | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pressure snapshot."""
        return asdict(self)


def create_meaning_pressure(
    theme: str,
    *,
    kind: MeaningPressureKind = MeaningPressureKind.SALIENCE,
    weight: float = 0.0,
    meaning_ids: list[str] | None = None,
    reason: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> MeaningPressure:
    """Create an inert meaning pressure signal."""
    return MeaningPressure(
        kind=kind,
        theme=theme,
        weight=weight,
        meaning_ids=list(meaning_ids or []),
        reason=reason,
        metadata=dict(metadata or {}),
    )
