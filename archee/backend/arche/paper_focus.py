from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


PAPER_FOCUS_VERSION = "0.1.0"


@dataclass(slots=True)
class PaperFocus:
    """Tracks which paper currently has attention."""

    focused_paper_id: str | None = None
    previous_paper_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def focus(self, paper_id: str) -> None:
        if self.focused_paper_id != paper_id:
            self.previous_paper_id = self.focused_paper_id
        self.focused_paper_id = paper_id

    def clear(self) -> None:
        self.previous_paper_id = self.focused_paper_id
        self.focused_paper_id = None

    def has_focus(self) -> bool:
        return self.focused_paper_id is not None

    def is_focused(self, paper_id: str) -> bool:
        return self.focused_paper_id == paper_id


def create_paper_focus(
    focused_paper_id: str | None = None,
    *,
    metadata: dict[str, Any] | None = None,
) -> PaperFocus:
    return PaperFocus(
        focused_paper_id=focused_paper_id,
        metadata=dict(metadata or {}),
    )
