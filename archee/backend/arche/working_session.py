from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .paper_focus import PaperFocus, create_paper_focus
from .paper_stack import PaperStack, create_paper_stack
from .working_papers import WorkingPaper


WORKING_SESSION_VERSION = "0.1.0"


@dataclass(slots=True)
class WorkingSession:
    """Session-level coordinator for stack and focus surfaces.

    The session owns the workspace boundary. It does not own paper content,
    stack collection rules, or attention authority.
    """

    stack: PaperStack = field(default_factory=create_paper_stack)
    focus: PaperFocus = field(default_factory=create_paper_focus)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def add_paper(self, paper: WorkingPaper) -> WorkingPaper:
        """Add a paper through the session workspace."""
        return self.stack.add(paper)

    def focus_paper(self, paper_id: str) -> WorkingPaper | None:
        """Focus an existing paper without moving attention into the stack."""
        paper = self.stack.get(paper_id)
        if paper is None:
            return None
        self.focus.focus(paper_id)
        return paper

    def clear_focus(self) -> None:
        """Clear session focus while preserving the paper collection."""
        self.focus.clear()

    def active_paper(self) -> WorkingPaper | None:
        """Return the focused paper, falling back to the stack active candidate."""
        if self.focus.focused_paper_id is not None:
            focused = self.stack.get(self.focus.focused_paper_id)
            if focused is not None:
                return focused
        return self.stack.active_paper()


def create_working_session(
    *,
    stack: PaperStack | None = None,
    focus: PaperFocus | None = None,
    metadata: dict[str, Any] | None = None,
) -> WorkingSession:
    return WorkingSession(
        stack=stack or create_paper_stack(),
        focus=focus or create_paper_focus(),
        metadata=dict(metadata or {}),
    )
