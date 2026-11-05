"""Myth record primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from uuid import uuid4

from .shared import now_utc_iso


@dataclass(slots=True)
class MythRecord:
    """A narrative assumption.

    Myth is not required to be true. It records explanatory structure that may
    shape later meaning.
    """

    myth_id: str = field(default_factory=lambda: str(uuid4()))
    statement: str = ""
    confidence: float = 0.0
    evidence_ids: list[str] = field(default_factory=list)
    counter_evidence_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable myth snapshot."""
        return asdict(self)


def create_myth_record(
    statement: str,
    *,
    confidence: float = 0.0,
    evidence_ids: list[str] | None = None,
    counter_evidence_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> MythRecord:
    """Create an inert myth record."""
    return MythRecord(
        statement=statement,
        confidence=confidence,
        evidence_ids=list(evidence_ids or []),
        counter_evidence_ids=list(counter_evidence_ids or []),
        metadata=dict(metadata or {}),
    )
