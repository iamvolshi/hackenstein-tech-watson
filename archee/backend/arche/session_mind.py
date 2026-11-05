"""Session mind.

Relationships belong to ARK.
Workers come and go.
The mind persists.
"""

from dataclasses import dataclass, field

from .session_workers import SessionWorkers


@dataclass(slots=True)
class SessionMind:
    session_id: str

    current_state: str = "St0"
    current_mode: str = "011"

    continuity_synopsis: str = ""

    active_threads: list[str] = field(default_factory=list)
    unresolved_questions: list[str] = field(default_factory=list)

    transcript_ids: list[str] = field(default_factory=list)
    artifact_ids: list[str] = field(default_factory=list)

    workers: SessionWorkers | None = None

    metadata: dict[str, str] = field(default_factory=dict)

    def attach_workers(self, workers: SessionWorkers) -> None:
        self.workers = workers

    def add_thread(self, thread: str) -> None:
        if thread not in self.active_threads:
            self.active_threads.append(thread)

    def add_unresolved_question(self, question: str) -> None:
        if question not in self.unresolved_questions:
            self.unresolved_questions.append(question)

    def add_artifact(self, artifact_id: str) -> None:
        self.artifact_ids.append(artifact_id)
