"""Impression record primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .shared import now_utc_iso


@dataclass(slots=True)
class ImpressionRecord:
    """A weak lingering association.

    Impression is not fact, belief, memory, or lesson. It only preserves how
    something seems to feel or recur.
    """

    impression_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    valence: float = 0.0
    strength: float = 0.0
    confidence: float = 0.0
    source_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable impression snapshot."""
        return asdict(self)


def create_impression_record(
    subject: str,
    *,
    valence: float = 0.0,
    strength: float = 0.0,
    confidence: float = 0.0,
    source_ids: list[str] | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ImpressionRecord:
    """Create an inert impression record."""
    return ImpressionRecord(
        subject=subject,
        valence=valence,
        strength=strength,
        confidence=confidence,
        source_ids=list(source_ids or []),
        tags=list(tags or []),
        metadata=dict(metadata or {}),
    )
