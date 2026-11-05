"""Session confidence.

Session confidence belongs above worker confidence.
A worker can be weak while the session remains strong.
A session can become weak even if one worker appears confident.
"""

from dataclasses import dataclass

from .worker_confidence import WorkerConfidence


@dataclass(slots=True)
class SessionConfidence:
    session_id: str
    continuity_confidence: float = 1.0
    transcript_confidence: float = 1.0
    artifact_confidence: float = 1.0
    worker_alignment_confidence: float = 1.0

    def overall_confidence(self) -> float:
        return (
            self.continuity_confidence
            + self.transcript_confidence
            + self.artifact_confidence
            + self.worker_alignment_confidence
        ) / 4.0

    def apply_worker_confidence(self, worker_confidence: WorkerConfidence) -> None:
        self.worker_alignment_confidence = worker_confidence.overall_confidence()

    def needs_attention(
        self,
        threshold: float = 0.80,
    ) -> bool:
        return self.overall_confidence() < threshold
