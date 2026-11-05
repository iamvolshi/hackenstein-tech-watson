"""High ARCHE Event scaffold.

A High ARCHE Event is a major archive-worthy moment: a structural decision,
identity change, safety event, recovery event, breakthrough, or other experience
that should be preserved above ordinary turn logging.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class HighArcheEvent:
    event_type: str
    title: str
    summary: str
    archive_path: str
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_record(self) -> dict[str, Any]:
        return {
            "event_type": self.event_type,
            "title": self.title,
            "summary": self.summary,
            "archive_path": self.archive_path,
            "occurred_at": self.occurred_at.isoformat(),
            "metadata": self.metadata,
        }
