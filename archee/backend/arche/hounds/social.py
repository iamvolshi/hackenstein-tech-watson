from __future__ import annotations

from .base import Hound, HoundResult
from ..observation_packet import ObservationPacket

WARMTH_BIT = 32
GUARDEDNESS_BIT = 33
TRUST_BIT = 34

SOCIAL_DOMAIN = "social"


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    haystack = text.lower()
    return any(marker in haystack for marker in markers)


class WarmthHound(Hound):
    NAME = "warmth"
    DOMAIN = SOCIAL_DOMAIN
    BIT_POSITION = WARMTH_BIT

    def detect(self, text: str) -> bool:
        markers = ("lol", "hehe", "😂", "🤣", "buddy", "mate", "bubba", "love it", "thanks")
        return _contains_any(text, markers)


class GuardednessHound(Hound):
    NAME = "guardedness"
    DOMAIN = SOCIAL_DOMAIN
    BIT_POSITION = GUARDEDNESS_BIT

    def detect(self, text: str) -> bool:
        markers = ("strictly", "precisely", "technically", "formally", "objectively")
        return _contains_any(text, markers)


class TrustHound(Hound):
    NAME = "trust"
    DOMAIN = SOCIAL_DOMAIN
    BIT_POSITION = TRUST_BIT

    def detect(self, text: str) -> bool:
        markers = ("i think", "i believe", "i feel", "i trust", "i disagree", "i need help")
        return _contains_any(text, markers)


class SocialHoundSuite:
    def __init__(self, hounds: list[Hound] | None = None) -> None:
        self.hounds = hounds or [WarmthHound(), GuardednessHound(), TrustHound()]

    def run(self, packet: ObservationPacket, text: str) -> list[HoundResult]:
        results = []
        for hound in self.hounds:
            result = hound.run(text)
            results.append(result)
            if result.detected:
                packet.hound_bitfield.flip(result.bit_position)
        return results


def run_social_hounds(packet: ObservationPacket, text: str) -> list[HoundResult]:
    return SocialHoundSuite().run(packet, text)
