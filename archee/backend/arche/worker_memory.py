"""
Worker memory contracts for cartridge teaching.

Doctrine
--------
ARK owns sessions and relationships.
Models are commodity workers.
Workers may be taught cartridge doctrine once per session and then refreshed only
when needed: model switch, cartridge version change, drift, reset, or confidence
loss.

This file is structural only. It does not call models or enforce behavior yet.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Literal


TeachingStatus = Literal["unknown", "needed", "taught", "refresh_needed"]


@dataclass(slots=True)
class WorkerMemory:
    """Session-local memory of what a model worker has already been taught."""

    worker_id: str
    session_id: str
    taught_cartridge_versions: set[str] = field(default_factory=set)
    taught_topics: set[str] = field(default_factory=set)
    last_seen_ts: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def knows_cartridge(self, cartridge_version: str) -> bool:
        """Return whether this worker has already been taught a cartridge version."""

        return cartridge_version in self.taught_cartridge_versions

    def mark_cartridge_taught(self, cartridge_version: str) -> None:
        """Record that this worker has received a cartridge teaching packet."""

        self.taught_cartridge_versions.add(cartridge_version)
        self.last_seen_ts = datetime.now(timezone.utc).isoformat()

    def teaching_status(self, cartridge_version: str) -> TeachingStatus:
        """Return whether a cartridge teaching packet should be sent."""

        return "taught" if self.knows_cartridge(cartridge_version) else "needed"

    def as_dict(self) -> dict[str, object]:
        """Return a safe serializable worker memory snapshot."""

        data = asdict(self)
        data["taught_cartridge_versions"] = sorted(self.taught_cartridge_versions)
        data["taught_topics"] = sorted(self.taught_topics)
        return data


@dataclass(slots=True)
class WorkerRegistry:
    """Session-local registry of model workers and their teaching state."""

    session_id: str
    workers: dict[str, WorkerMemory] = field(default_factory=dict)

    def get_or_create(self, worker_id: str) -> WorkerMemory:
        """Return existing worker memory or create it for this session."""

        if worker_id not in self.workers:
            self.workers[worker_id] = WorkerMemory(
                worker_id=worker_id,
                session_id=self.session_id,
            )
        return self.workers[worker_id]

    def needs_teaching(self, worker_id: str, cartridge_version: str) -> bool:
        """Return whether this worker still needs this cartridge version."""

        return not self.get_or_create(worker_id).knows_cartridge(cartridge_version)

    def mark_taught(self, worker_id: str, cartridge_version: str) -> WorkerMemory:
        """Mark a worker as taught and return its memory."""

        worker = self.get_or_create(worker_id)
        worker.mark_cartridge_taught(cartridge_version)
        return worker

    def as_dict(self) -> dict[str, object]:
        """Return a safe serializable registry snapshot."""

        return {
            "session_id": self.session_id,
            "workers": {
                worker_id: worker.as_dict()
                for worker_id, worker in self.workers.items()
            },
        }
