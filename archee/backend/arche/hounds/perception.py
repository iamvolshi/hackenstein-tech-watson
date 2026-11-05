"""Perception hounds for ARCHEngine.

Perception hounds detect clarity, ambiguity, and confusion signals. They do not
interpret meaning beyond their narrow detection job.
"""

from __future__ import annotations

import re

from .base import Hound, HoundResult
from ..observation_packet import ObservationPacket

AMBIGUITY_BIT = 8
CLARITY_BIT = 9
CONFUSION_BIT = 10

PERCEPTION_DOMAIN = "perception"


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    haystack = text.lower()
    return any(marker in haystack for marker in markers)


class AmbiguityHound(Hound):
    """Detects vague or underspecified language."""

    NAME = "ambiguity"
    DOMAIN = PERCEPTION_DOMAIN
    BIT_POSITION = AMBIGUITY_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "maybe",
            "kind of",
            "sort of",
            "somewhat",
            "something like",
            "or whatever",
            "i guess",
            "not sure",
            "i don't know",
            "i dunno",
        )
        return _contains_any(text, markers)


class ClarityHound(Hound):
    """Detects direct, specific, instruction-like input."""

    NAME = "clarity"
    DOMAIN = PERCEPTION_DOMAIN
    BIT_POSITION = CLARITY_BIT

    def detect(self, text: str) -> bool:
        lowered = text.lower().strip()
        direct_markers = (
            "create ",
            "add ",
            "delete ",
            "update ",
            "run ",
            "test ",
            "commit ",
            "build ",
            "fix ",
            "next",
            "go",
        )
        if lowered in {"go", "next", "ok", "do it"}:
            return True
        if lowered.startswith(direct_markers):
            return True
        if re.search(r"\b(i need you to|i want you to|let's|lets)\b", lowered):
            return True
        return False


class ConfusionHound(Hound):
    """Detects explicit confusion or lost-thread markers."""

    NAME = "confusion"
    DOMAIN = PERCEPTION_DOMAIN
    BIT_POSITION = CONFUSION_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "i'm confused",
            "im confused",
            "what is this",
            "what are we doing",
            "where are we",
            "i don't understand",
            "i dont understand",
            "lost me",
            "this makes no sense",
            "what the fuck is this",
        )
        return _contains_any(text, markers)


class PerceptionHoundSuite:
    """Runs perception hounds and flips packet bits for detections."""

    def __init__(self, hounds: list[Hound] | None = None) -> None:
        self.hounds = hounds or [AmbiguityHound(), ClarityHound(), ConfusionHound()]

    def run(self, packet: ObservationPacket, text: str) -> list[HoundResult]:
        results: list[HoundResult] = []
        for hound in self.hounds:
            result = hound.run(text)
            results.append(result)
            if result.detected:
                packet.hound_bitfield.flip(result.bit_position)
        return results


def run_perception_hounds(packet: ObservationPacket, text: str) -> list[HoundResult]:
    """Convenience function for running the default perception hound suite."""
    return PerceptionHoundSuite().run(packet, text)
