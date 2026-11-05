"""Session worker roster.

Relationships belong to ARK.
Workers are participants, not owners.
Multiple workers may cooperate within a single session.
"""

from dataclasses import dataclass, field

from .worker_state import WorkerState


@dataclass(slots=True)
class SessionWorkers:
    session_id: str
    active_worker_id: str | None = None
    workers: dict[str, WorkerState] = field(default_factory=dict)

    def register(self, worker: WorkerState) -> None:
        self.workers[worker.worker_id] = worker

    def activate(self, worker_id: str) -> None:
        self.active_worker_id = worker_id

        if worker_id in self.workers:
            self.workers[worker_id].mark_active()

    def get(self, worker_id: str) -> WorkerState | None:
        return self.workers.get(worker_id)

    @property
    def active_worker(self) -> WorkerState | None:
        if self.active_worker_id is None:
            return None

        return self.workers.get(self.active_worker_id)

    @property
    def roster(self) -> tuple[str, ...]:
        return tuple(sorted(self.workers.keys()))
