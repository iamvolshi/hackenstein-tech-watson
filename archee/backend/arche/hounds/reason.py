"""Reason hounds for ARCHEngine.

Reason hounds detect basic structural cues in the input. They do not reason,
solve, judge, or assign weight. They only smell whether certain reasoning-shaped
signals are present.
"""

from __future__ import annotations

import re

from .base import Hound, HoundResult
from ..observation_packet import ObservationPacket

META_FRAME_BIT = 24
LOGICAL_STRUCTURE_BIT = 25
ABSTRACTION_SHIFT_BIT = 26

REASON_DOMAIN = "reason"


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    haystack = text.lower()
    return any(marker in haystack for marker in markers)


class MetaFrameHound(Hound):
    """Detects when the user is discussing process, system behavior, or framing."""

    NAME = "meta_frame"
    DOMAIN = REASON_DOMAIN
    BIT_POSITION = META_FRAME_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "what are we doing",
            "where are we at",
            "how does this work",
            "how it works",
            "the architecture",
            "the system",
            "the process",
            "this conversation",
            "your response",
            "your behavior",
            "what did you do",
            "why did you",
        )
        return _contains_any(text, markers)


class LogicalStructureHound(Hound):
    """Detects simple argument/causal structure markers."""

    NAME = "logical_structure"
    DOMAIN = REASON_DOMAIN
    BIT_POSITION = LOGICAL_STRUCTURE_BIT

    def detect(self, text: str) -> bool:
        lowered = text.lower()
        markers = (
            "because",
            "therefore",
            "so that",
            "if ",
            " then ",
            "which means",
            "that means",
            "as a result",
            "in order to",
        )
        if _contains_any(lowered, markers):
            return True
        return bool(re.search(r"\b(if|when)\b.+\b(then|so)\b", lowered))


class AbstractionShiftHound(Hound):
    """Detects movement between concrete implementation and abstract framing."""

    NAME = "abstraction_shift"
    DOMAIN = REASON_DOMAIN
    BIT_POSITION = ABSTRACTION_SHIFT_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "conceptually",
            "philosophically",
            "in practice",
            "implementation",
            "architecture",
            "surface",
            "underneath",
            "deeper",
            "bigger picture",
            "zoom out",
            "zoom in",
            "from a systems perspective",
        )
        return _contains_any(text, markers)


class ReasonHoundSuite:
    """Runs reason hounds and flips packet bits for detections."""

    def __init__(self, hounds: list[Hound] | None = None) -> None:
        self.hounds = hounds or [MetaFrameHound(), LogicalStructureHound(), AbstractionShiftHound()]

    def run(self, packet: ObservationPacket, text: str) -> list[HoundResult]:
        results: list[HoundResult] = []
        for hound in self.hounds:
            result = hound.run(text)
            results.append(result)
            if result.detected:
                packet.hound_bitfield.flip(result.bit_position)
        return results


def run_reason_hounds(packet: ObservationPacket, text: str) -> list[HoundResult]:
    """Convenience function for running the default reason hound suite."""
    return ReasonHoundSuite().run(packet, text)
