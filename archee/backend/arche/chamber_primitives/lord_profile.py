"""Lord profile primitives."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class LordProfile:
    """Descriptor for one Chamber Lord."""

    lord: str
    domain: str
    question: str
    active: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Lord profile."""
        return asdict(self)


def default_lords() -> list[LordProfile]:
    """Create initial Chamber Lord domain profiles."""
    return [
        LordProfile("Lord Perception", "perception", "What changed?"),
        LordProfile("Lord Recall", "recall", "Have I seen this before?"),
        LordProfile("Lord Social", "social", "What is the likely social meaning?"),
        LordProfile("Lord Threat", "threat", "Is this dangerous?"),
        LordProfile("Lord Reward", "reward", "What outcome is beneficial?"),
        LordProfile("Lord Reason", "reason", "Does this make sense?"),
    ]
