"""Meaning record primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .shared import now_utc_iso
from .sources import MeaningSource


@dataclass(slots=True)
class MeaningRecord:
    """Candidate significance produced after revisitation."""

    meaning_id: str = field(default_factory=lambda: str(uuid4()))
    theme: str = ""
    statement: str = ""
    source: MeaningSource = MeaningSource.REFLECTION
    source_ids: list[str] = field(default_factory=list)
    strength: float = 0.0
    confidence: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable meaning snapshot."""
        return asdict(self)


def create_meaning_record(
    theme: str,
    statement: str = "",
    *,
    source: MeaningSource = MeaningSource.REFLECTION,
    source_ids: list[str] | None = None,
    strength: float = 0.0,
    confidence: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> MeaningRecord:
    """Create an inert meaning record."""
    return MeaningRecord(
        theme=theme,
        statement=statement,
        source=source,
        source_ids=list(source_ids or []),
        strength=strength,
        confidence=confidence,
        metadata=dict(metadata or {}),
    )
