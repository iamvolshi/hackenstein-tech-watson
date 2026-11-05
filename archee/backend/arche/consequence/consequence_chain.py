from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .consequence import ConsequenceRecord


@dataclass(frozen=True, slots=True)
class ConsequenceChain:
    chain_id: str
    records: tuple[ConsequenceRecord, ...]
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.chain_id:
            raise ValueError("chain_id is required")
        if not self.records:
            raise ValueError("records are required")
        if not self.source:
            raise ValueError("source is required")

    def record_ids(self) -> list[str]:
        return [record.consequence_id for record in self.records]

    def event_ids(self) -> list[str]:
        return [record.event_id for record in self.records]

    def as_prompt_lines(self) -> list[str]:
        return [record.as_prompt_line() for record in self.records]

    def to_dict(self) -> dict[str, Any]:
        return {
            "chain_id": self.chain_id,
            "record_ids": self.record_ids(),
            "event_ids": self.event_ids(),
            "records": [record.to_dict() for record in self.records],
            "source": self.source,
            "metadata": dict(self.metadata),
        }
