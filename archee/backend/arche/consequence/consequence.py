from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


_VALID_REMEDIATION_PRIORITIES = {"low", "medium", "high", "urgent"}


@dataclass(frozen=True, slots=True)
class ConsequenceRecord:
    """Inert record of what changed because something happened."""

    consequence_id: str
    event_id: str
    outcome: str
    behavior_change: str
    source: str
    outcome_score: int = 0
    remediation_required: bool = False
    remediation_priority: str | None = None
    reinforces_behavior: bool = False
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.consequence_id:
            raise ValueError("consequence_id is required")
        if not self.event_id:
            raise ValueError("event_id is required")
        if not self.outcome:
            raise ValueError("outcome is required")
        if not self.behavior_change:
            raise ValueError("behavior_change is required")
        if not self.source:
            raise ValueError("source is required")
        if self.outcome_score < 0 or self.outcome_score > 9:
            raise ValueError("outcome_score must be 0-9")
        if self.remediation_priority is not None and self.remediation_priority not in _VALID_REMEDIATION_PRIORITIES:
            raise ValueError("remediation_priority must be low, medium, high, urgent, or None")

    def as_prompt_line(self) -> str:
        """Return compact read-only consequence line."""
        return (
            f"consequence:{self.consequence_id}|event:{self.event_id}|"
            f"outcome:{self.outcome}|behavior_change:{self.behavior_change}|"
            f"outcome_score:{self.outcome_score}|"
            f"remediation_required:{str(self.remediation_required).lower()}|"
            f"remediation_priority:{self.remediation_priority or 'none'}|"
            f"reinforces_behavior:{str(self.reinforces_behavior).lower()}"
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary representation."""
        return {
            "consequence_id": self.consequence_id,
            "event_id": self.event_id,
            "outcome": self.outcome,
            "behavior_change": self.behavior_change,
            "source": self.source,
            "outcome_score": self.outcome_score,
            "remediation_required": self.remediation_required,
            "remediation_priority": self.remediation_priority,
            "reinforces_behavior": self.reinforces_behavior,
            "confidence": self.confidence,
            "metadata": dict(self.metadata),
        }
