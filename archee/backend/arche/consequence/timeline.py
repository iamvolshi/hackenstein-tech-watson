from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .consequence import ConsequenceRecord
from .consequence_chain import ConsequenceChain


@dataclass(frozen=True, slots=True)
class ConsequenceTimelineEntry:
    """Read-only timeline entry built from a consequence record."""

    index: int
    consequence_id: str
    event_id: str
    outcome: str
    behavior_change: str
    outcome_score: int
    remediation_required: bool
    remediation_priority: str | None
    reinforces_behavior: bool
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "consequence_id": self.consequence_id,
            "event_id": self.event_id,
            "outcome": self.outcome,
            "behavior_change": self.behavior_change,
            "outcome_score": self.outcome_score,
            "remediation_required": self.remediation_required,
            "remediation_priority": self.remediation_priority,
            "reinforces_behavior": self.reinforces_behavior,
            "source": self.source,
            "metadata": dict(self.metadata),
        }

    def as_prompt_line(self) -> str:
        return (
            f"consequence_timeline:{self.index}|consequence:{self.consequence_id}|"
            f"event:{self.event_id}|outcome_score:{self.outcome_score}|"
            f"remediation_required:{str(self.remediation_required).lower()}|"
            f"reinforces_behavior:{str(self.reinforces_behavior).lower()}|"
            f"outcome:{self.outcome}|behavior_change:{self.behavior_change}"
        )


def consequence_timeline_entry_from_record(record: ConsequenceRecord, index: int) -> ConsequenceTimelineEntry:
    return ConsequenceTimelineEntry(
        index=index,
        consequence_id=record.consequence_id,
        event_id=record.event_id,
        outcome=record.outcome,
        behavior_change=record.behavior_change,
        outcome_score=record.outcome_score,
        remediation_required=record.remediation_required,
        remediation_priority=record.remediation_priority,
        reinforces_behavior=record.reinforces_behavior,
        source=record.source,
        metadata=dict(record.metadata),
    )


def build_consequence_timeline(chain: ConsequenceChain) -> tuple[ConsequenceTimelineEntry, ...]:
    return tuple(
        consequence_timeline_entry_from_record(record, index=index)
        for index, record in enumerate(chain.records, start=1)
    )


def consequence_timeline_as_prompt_lines(entries: tuple[ConsequenceTimelineEntry, ...] | list[ConsequenceTimelineEntry]) -> list[str]:
    return [entry.as_prompt_line() for entry in entries]
