"""Relationship health.

The relationship is not the model.
The relationship is the accumulated pattern of continuity, trust, coherence,
and repair across time.
"""

from dataclasses import dataclass

from .session_confidence import SessionConfidence


@dataclass(slots=True)
class RelationshipHealth:
    session_id: str
    trust: float = 1.0
    coherence: float = 1.0
    continuity: float = 1.0
    repair_capacity: float = 1.0

    def overall_health(self) -> float:
        return (
            self.trust
            + self.coherence
            + self.continuity
            + self.repair_capacity
        ) / 4.0

    def apply_session_confidence(self, confidence: SessionConfidence) -> None:
        self.continuity = confidence.continuity_confidence
        self.coherence = confidence.overall_confidence()

    def needs_repair(self, threshold: float = 0.75) -> bool:
        return self.overall_health() < threshold
