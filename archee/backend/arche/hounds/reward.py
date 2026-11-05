from __future__ import annotations

from .base import Hound, HoundResult
from ..observation_packet import ObservationPacket

PRAISE_BIT = 40
GOAL_SIGNAL_BIT = 41
SATISFACTION_BIT = 42

REWARD_DOMAIN = "reward"


def _contains_any(text: str, markers: tuple[str, ...]) -> bool:
    haystack = text.lower()
    return any(marker in haystack for marker in markers)


class PraiseHound(Hound):
    NAME = "praise"
    DOMAIN = REWARD_DOMAIN
    BIT_POSITION = PRAISE_BIT

    def detect(self, text: str) -> bool:
        markers = ("good job", "well done", "beautiful", "excellent", "proud", "nice work")
        return _contains_any(text, markers)


class GoalSignalHound(Hound):
    NAME = "goal_signal"
    DOMAIN = REWARD_DOMAIN
    BIT_POSITION = GOAL_SIGNAL_BIT

    def detect(self, text: str) -> bool:
        markers = ("i want", "goal", "need to", "trying to", "working on", "next step")
        return _contains_any(text, markers)


class SatisfactionHound(Hound):
    NAME = "satisfaction"
    DOMAIN = REWARD_DOMAIN
    BIT_POSITION = SATISFACTION_BIT

    def detect(self, text: str) -> bool:
        markers = ("perfect", "awesome", "great", "that works", "exactly", "yes", "cool")
        return _contains_any(text, markers)


class RewardHoundSuite:
    def __init__(self, hounds: list[Hound] | None = None) -> None:
        self.hounds = hounds or [PraiseHound(), GoalSignalHound(), SatisfactionHound()]

    def run(self, packet: ObservationPacket, text: str) -> list[HoundResult]:
        results = []
        for hound in self.hounds:
            result = hound.run(text)
            results.append(result)
            if result.detected:
                packet.hound_bitfield.flip(result.bit_position)
        return results


def run_reward_hounds(packet: ObservationPacket, text: str) -> list[HoundResult]:
    return RewardHoundSuite().run(packet, text)
