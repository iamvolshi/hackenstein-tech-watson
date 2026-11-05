"""Base hound contract for ARCHEngine.

A hound is a narrow detector. It may inspect text and report whether its
assigned condition was detected. It does not mutate packets directly here;
the runner flips the assigned bit when detection is true.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HoundResult:
    """Result returned by a hound run."""

    name: str
    domain: str
    bit_position: int
    version: str
    detected: bool


class Hound(ABC):
    """Narrow detector interface.

    Responsibilities:
    - inspect text
    - return a detection result

    Forbidden:
    - create packets
    - stamp Lords
    - assign weight
    - apply Whisperer recommendations
    - judge
    - remember history
    - route to models
    """

    NAME: str
    DOMAIN: str
    BIT_POSITION: int
    VERSION: str = "0.1.0"

    @abstractmethod
    def detect(self, text: str) -> bool:
        """Return True when this hound detects its assigned signal."""
        raise NotImplementedError

    def run(self, text: str) -> HoundResult:
        """Run detection and return a normalized hound result."""
        return HoundResult(
            name=self.NAME,
            domain=self.DOMAIN,
            bit_position=self.BIT_POSITION,
            version=self.VERSION,
            detected=self.detect(text),
        )
