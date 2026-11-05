"""
Working paper primitives for ARCHEngine.

Working papers are artifact-backed intermediate outputs that can remain separate
instead of being forced into one converged response.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from .artifacts import ArtifactRecord


WORKING_PAPERS_VERSION = "0.1.0"


class PaperLocation(str, Enum):
    """Where a working paper currently lives in the user workflow."""

    STACK = "stack"
    DESKTOP = "desktop"
    ARCHIVE = "archive"
    TRASH = "trash"


@dataclass(slots=True)
class WorkingPaper:
    """Artifact-backed paper that may be browsed, opened, or pinned."""

    artifact: ArtifactRecord
    location: PaperLocation = PaperLocation.STACK
    opened: bool = False
    foreground: bool = False
    pinned: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable working paper snapshot."""
        return asdict(self)

    @property
    def on_stack(self) -> bool:
        """Whether the paper is still in the browseable stack."""
        return self.location == PaperLocation.STACK

    @property
    def on_desktop(self) -> bool:
        """Whether the paper is on the desktop surface."""
        return self.location == PaperLocation.DESKTOP

    def place_on_desktop(self, *, foreground: bool = True) -> None:
        """Move the paper from the stack/archive into desktop view."""
        self.location = PaperLocation.DESKTOP
        self.foreground = foreground

    def return_to_stack(self) -> None:
        """Return the paper to the stack and clear active desktop state."""
        self.location = PaperLocation.STACK
        self.foreground = False
        self.opened = False
        self.pinned = False

    def pin(self) -> None:
        """Make this paper the conversational focus."""
        self.location = PaperLocation.DESKTOP
        self.pinned = True
        self.foreground = True

    def unpin(self) -> None:
        """Remove conversational focus without destroying the paper."""
        self.pinned = False


@dataclass(slots=True)
class DesktopPaper:
    """Desktop presentation wrapper for a working paper."""

    paper: WorkingPaper
    title_visible: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable desktop paper snapshot."""
        return asdict(self)


def create_working_paper(
    artifact: ArtifactRecord,
    *,
    location: PaperLocation = PaperLocation.STACK,
    opened: bool = False,
    foreground: bool = False,
    pinned: bool = False,
    metadata: dict[str, Any] | None = None,
) -> WorkingPaper:
    """Create a working paper from an artifact record."""
    return WorkingPaper(
        artifact=artifact,
        location=location,
        opened=opened,
        foreground=foreground,
        pinned=pinned,
        metadata=dict(metadata or {}),
    )
