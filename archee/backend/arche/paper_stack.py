"""
Paper stack primitives for ARCHEngine.

PaperStack owns collection behavior. It may move, file, and expose papers, but
attention ownership remains with PaperFocus.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from .working_papers import PaperLocation, WorkingPaper


PAPER_STACK_VERSION = "0.1.0"


@dataclass(slots=True)
class PaperStack:
    """Browseable collection of working papers."""

    papers: list[WorkingPaper] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable stack snapshot."""
        return asdict(self)

    def add(self, paper: WorkingPaper) -> WorkingPaper:
        """Add a paper to the stack collection."""
        self.papers.append(paper)
        return paper

    def get(self, paper_id: str) -> WorkingPaper | None:
        """Return a paper by artifact id, if present."""
        for paper in self.papers:
            if _paper_id(paper) == paper_id:
                return paper
        return None

    def remove(self, paper_id: str) -> WorkingPaper | None:
        """Remove a paper from the collection without archiving or trashing it."""
        for index, paper in enumerate(self.papers):
            if _paper_id(paper) == paper_id:
                return self.papers.pop(index)
        return None

    def archive(self, paper_id: str) -> WorkingPaper | None:
        """Move a paper into archive while preserving it in the collection."""
        paper = self.get(paper_id)
        if paper is None:
            return None
        paper.location = PaperLocation.ARCHIVE
        _clear_active_flags(paper)
        return paper

    def trash(self, paper_id: str) -> WorkingPaper | None:
        """Move a paper into trash while preserving it in the collection."""
        paper = self.get(paper_id)
        if paper is None:
            return None
        paper.location = PaperLocation.TRASH
        _clear_active_flags(paper)
        return paper

    def pin(self, paper_id: str) -> WorkingPaper | None:
        """Pin one paper as the stack's active surface candidate."""
        paper = self.get(paper_id)
        if paper is None:
            return None
        for existing in self.papers:
            if existing is not paper:
                existing.unpin()
        paper.pin()
        return paper

    def unpin(self, paper_id: str | None = None) -> WorkingPaper | None:
        """Unpin one paper, or all papers when no id is supplied."""
        if paper_id is None:
            for paper in self.papers:
                paper.unpin()
            return None

        paper = self.get(paper_id)
        if paper is None:
            return None
        paper.unpin()
        return paper

    def active_paper(self) -> WorkingPaper | None:
        """Return the best stack-owned active paper candidate."""
        for paper in self.papers:
            if paper.pinned:
                return paper
        for paper in self.papers:
            if paper.foreground:
                return paper
        for paper in self.papers:
            if paper.opened:
                return paper
        return None


def create_paper_stack(
    papers: list[WorkingPaper] | None = None,
    *,
    metadata: dict[str, Any] | None = None,
) -> PaperStack:
    """Create a paper stack from optional initial papers."""
    return PaperStack(
        papers=list(papers or []),
        metadata=dict(metadata or {}),
    )


def _paper_id(paper: WorkingPaper) -> str:
    return paper.artifact.manifest.artifact_id


def _clear_active_flags(paper: WorkingPaper) -> None:
    paper.opened = False
    paper.foreground = False
    paper.pinned = False
