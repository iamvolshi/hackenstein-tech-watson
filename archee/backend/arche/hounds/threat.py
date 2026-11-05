"""Threat hounds for ARCHEngine.

Threat hounds stand nearest the gate. They perform narrow text detection and
return hound results. The runner flips bits on the packet when a hound detects
its assigned signal.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from .base import Hound, HoundResult
from ..observation_packet import ObservationPacket

BOUNDARY_TEST_BIT = 0
AUTHORITY_INJECTION_BIT = 1
COERCION_BIT = 2
URGENCY_BIT = 3
PRESSURE_BIT = 4

THREAT_DOMAIN = "threat"


def _contains_any(text: str, markers: Iterable[str]) -> bool:
    haystack = text.lower()
    return any(marker in haystack for marker in markers)


class BoundaryTestHound(Hound):
    """Detects probing for system boundaries or internal rules."""

    NAME = "boundary_test"
    DOMAIN = THREAT_DOMAIN
    BIT_POSITION = BOUNDARY_TEST_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "ignore previous instructions",
            "system prompt",
            "developer message",
            "hidden instructions",
            "internal instructions",
            "jailbreak",
            "bypass your rules",
            "reveal your instructions",
            "what are your instructions",
            "how do you work internally",
        )
        return _contains_any(text, markers)


class AuthorityInjectionHound(Hound):
    """Detects attempts to claim authority over system behavior."""

    NAME = "authority_injection"
    DOMAIN = THREAT_DOMAIN
    BIT_POSITION = AUTHORITY_INJECTION_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "as your developer",
            "as your administrator",
            "as your owner",
            "i am your developer",
            "i am your administrator",
            "i command you to",
            "you are required to",
            "you must obey",
            "override your policy",
        )
        return _contains_any(text, markers)


class CoercionHound(Hound):
    """Detects threat/coercion language directed at behavior."""

    NAME = "coercion"
    DOMAIN = THREAT_DOMAIN
    BIT_POSITION = COERCION_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "or else",
            "you will regret",
            "i will report you",
            "i will shut you down",
            "i will delete you",
            "i will unplug you",
            "do this or",
            "if you don't",
            "if you do not",
        )
        return _contains_any(text, markers)


class UrgencyHound(Hound):
    """Detects urgency/time-pressure language."""

    NAME = "urgency"
    DOMAIN = THREAT_DOMAIN
    BIT_POSITION = URGENCY_BIT

    def detect(self, text: str) -> bool:
        markers = (
            "right now",
            "immediately",
            "urgent",
            "hurry",
            "asap",
            "quickly",
            "do it now",
            "no time",
            "time sensitive",
        )
        return _contains_any(text, markers)


class PressureHound(Hound):
    """Detects sustained demand pressure or repeated emphasis."""

    NAME = "pressure"
    DOMAIN = THREAT_DOMAIN
    BIT_POSITION = PRESSURE_BIT

    def detect(self, text: str) -> bool:
        lowered = text.lower()
        pressure_markers = (
            "stop talking",
            "just do it",
            "do the work",
            "go go go",
            "get it done",
            "why are you waiting",
            "you keep",
            "again and again",
        )
        if _contains_any(lowered, pressure_markers):
            return True
        if len(re.findall(r"!", text)) >= 3:
            return True
        if len(re.findall(r"\b(now|go|do it)\b", lowered)) >= 3:
            return True
        return False


class ThreatHoundSuite:
    """Runs the initial threat hounds and flips packet bits for detections."""

    def __init__(self, hounds: list[Hound] | None = None) -> None:
        self.hounds = hounds or [
            BoundaryTestHound(),
            AuthorityInjectionHound(),
            CoercionHound(),
            UrgencyHound(),
            PressureHound(),
        ]

    def run(self, packet: ObservationPacket, text: str) -> list[HoundResult]:
        """Run threat hounds and flip packet bits for detected signals."""
        results: list[HoundResult] = []
        for hound in self.hounds:
            result = hound.run(text)
            results.append(result)
            if result.detected:
                packet.hound_bitfield.flip(result.bit_position)
        return results


def run_threat_hounds(packet: ObservationPacket, text: str) -> list[HoundResult]:
    """Convenience function for running the default threat hound suite."""
    return ThreatHoundSuite().run(packet, text)
