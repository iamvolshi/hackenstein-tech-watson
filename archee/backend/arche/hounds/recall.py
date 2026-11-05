"""Recall hounds for ARCHEngine.

Recall hounds detect whether the user is invoking prior context or continuing
an existing thread. They do not perform memory lookup or contradiction analysis
until memory infrastructure exists.
"""

from __future__ import annotations

from .base import Hound, HoundResult
from ..observation_packet import ObservationPacket

MEMORY_REFERENCE_BIT = 16
CONTRADICTION_BIT = 17
CONTINUITY_MARKER_BIT = 18

RECALL_DOMAIN = "recall"


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    haystack = text.lower()
    return any(marker in haystack for marker in markers)


class MemoryReferenceHound(Hound):
    """Detects explicit references to memory or prior exchange."""

    NAME = "memory_reference"
    DOMAIN = RECALL_DOMAIN
    BIT_POSITION = MEMORY_REFERENCE_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "remember",
            "remember when",
            "you said earlier",
            "we talked about",
            "last time",
            "previous conversation",
            "before when",
            "earlier you",
            "from before",
        )
        return _contains_any(text, markers)


class ContradictionHound(Hound):
    """Stub until memory comparison exists.

    Real contradiction detection requires comparing the current input against
    stored context. That infrastructure is not part of this brick.
    """

    NAME = "contradiction"
    DOMAIN = RECALL_DOMAIN
    BIT_POSITION = CONTRADICTION_BIT

    def detect(self, text: str) -> bool:
        return False


class ContinuityMarkerHound(Hound):
    """Detects continuation markers without performing memory lookup."""

    NAME = "continuity_marker"
    DOMAIN = RECALL_DOMAIN
    BIT_POSITION = CONTINUITY_MARKER_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "back to",
            "continue",
            "as we discussed",
            "where were we",
            "same thing",
            "again",
            "still",
            "next",
            "keep going",
            "let's keep going",
            "lets keep going",
        )
        return _contains_any(text, markers)


class RecallHoundSuite:
    """Runs recall hounds and flips packet bits for detections."""

    def __init__(self, hounds: list[Hound] | None = None) -> None:
        self.hounds = hounds or [
            MemoryReferenceHound(),
            ContradictionHound(),
            ContinuityMarkerHound(),
        ]

    def run(self, packet: ObservationPacket, text: str) -> list[HoundResult]:
        results: list[HoundResult] = []
        for hound in self.hounds:
            result = hound.run(text)
            results.append(result)
            if result.detected:
                packet.hound_bitfield.flip(result.bit_position)
        return results


def run_recall_hounds(packet: ObservationPacket, text: str) -> list[HoundResult]:
    """Convenience function for running the default recall hound suite."""
    return RecallHoundSuite().run(packet, text)
