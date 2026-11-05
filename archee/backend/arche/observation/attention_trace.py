"""Attention trace primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .sniffer_report import SnifferReport
from .triage_decision import TriageDecision


@dataclass(slots=True)
class AttentionTrace:
    """Operator-visible attention trace."""

    packet_id: str | None = None
    sniffer_report: SnifferReport = field(default_factory=SnifferReport)
    triage_decision: TriageDecision = field(default_factory=TriageDecision)
    notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable attention trace."""
        return asdict(self)
