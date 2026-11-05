"""Worker state contract.

Workers participate in ARK-owned sessions, but they do not own sessions.
This module tracks whether a commodity model worker is ready, stale, or retired.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal


WorkerLifecycle = Literal[
    "new",
    "initialized",
    "active",
    "stale",
    "refresh_needed",
    "retired",
]


@dataclass(slots=True)
class WorkerState:
    worker_id: str
    session_id: str
    lifecycle: WorkerLifecycle = "new"
    current_cartridge_versions: tuple[str, ...] = ()
    last_active_ts: str | None = None
    stale_reason: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def mark_initialized(self, cartridge_versions: tuple[str, ...]) -> None:
        self.lifecycle = "initialized"
        self.current_cartridge_versions = cartridge_versions
        self.last_active_ts = datetime.now(timezone.utc).isoformat()
        self.stale_reason = None

    def mark_active(self) -> None:
        self.lifecycle = "active"
        self.last_active_ts = datetime.now(timezone.utc).isoformat()
        self.stale_reason = None

    def mark_refresh_needed(self, reason: str) -> None:
        self.lifecycle = "refresh_needed"
        self.stale_reason = reason

    def mark_stale(self, reason: str) -> None:
        self.lifecycle = "stale"
        self.stale_reason = reason

    def retire(self, reason: str | None = None) -> None:
        self.lifecycle = "retired"
        self.stale_reason = reason
        self.last_active_ts = datetime.now(timezone.utc).isoformat()

    @property
    def ready(self) -> bool:
        return self.lifecycle in {"initialized", "active"}
