"""Worker confidence.

Confidence represents evidence, not certainty.
Confidence should rise through successful participation and fall through drift,
resets, or contradictory outcomes.
"""

from dataclasses import dataclass


@dataclass(slots=True)
class WorkerConfidence:
    worker_id: str
    cartridge_confidence: float = 1.0
    persona_confidence: float = 1.0
    continuity_confidence: float = 1.0

    def overall_confidence(self) -> float:
        return (
            self.cartridge_confidence
            + self.persona_confidence
            + self.continuity_confidence
        ) / 3.0

    def refresh_recommended(
        self,
        threshold: float = 0.80,
    ) -> bool:
        return self.overall_confidence() < threshold
