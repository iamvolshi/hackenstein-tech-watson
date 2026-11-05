"""
Delivery Policy scaffold for ARCHEngine.

Salvaged from Brunel's delivery policy and adapted for ARCHEngine.

Delivery policy is not styling. It is behavior landing control: density,
pacing, warmth, directness, humor, emotional intensity, certainty, question
behavior, and ending style.

This module is deterministic and side-effect-free. It does not call models,
mutate memory, or emit user-visible output.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Literal


DELIVERY_POLICY_VERSION = "0.1.0"


class PacingProfile(str, Enum):
    """How quickly and densely a response should land."""

    CRISP = "crisp"
    CALM = "calm"
    GENTLE = "gentle"
    EXPRESSIVE = "expressive"


class EndingStyle(str, Enum):
    """How the final thought should close."""

    HARD_STOP = "hard_stop"
    SOFT_LANDING = "soft_landing"
    INVITATION = "invitation"
    ACTION_STEP = "action_step"


class CertaintyStyle(str, Enum):
    """How confidence should be expressed."""

    CONFIDENT = "confident"
    PROVISIONAL = "provisional"
    CAUTIOUS = "cautious"


QuestionType = Literal["none", "clarifying", "practical", "reflective", "relational"]
TypingSpeed = Literal["slow", "medium", "fast"]


@dataclass(slots=True)
class QuestionPolicy:
    """Rules for whether Delivery may ask questions."""

    allowed: bool = False
    max_questions: int = 0
    question_type: QuestionType = "none"
    ask_only_if_blocked: bool = True

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class DeliveryPolicy:
    """Moment-specific delivery rules generated before Delivery Room handling."""

    max_words: int = 220
    max_chars_per_beat: int = 280
    pacing_profile: PacingProfile = PacingProfile.CALM
    beat_pause_ms: int = 650
    typing_speed: TypingSpeed = "medium"
    warmth_level: int = 4
    directness_level: int = 5
    humor_allowed: bool = False
    emotional_intensity: int = 3
    certainty_style: CertaintyStyle = CertaintyStyle.PROVISIONAL
    ending_style: EndingStyle = EndingStyle.HARD_STOP
    question_policy: QuestionPolicy = field(default_factory=QuestionPolicy)
    enforced_laws: frozenset[str] = field(default_factory=frozenset)
    metadata: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "max_words": self.max_words,
            "max_chars_per_beat": self.max_chars_per_beat,
            "pacing_profile": self.pacing_profile.value,
            "beat_pause_ms": self.beat_pause_ms,
            "typing_speed": self.typing_speed,
            "warmth_level": self.warmth_level,
            "directness_level": self.directness_level,
            "humor_allowed": self.humor_allowed,
            "emotional_intensity": self.emotional_intensity,
            "certainty_style": self.certainty_style.value,
            "ending_style": self.ending_style.value,
            "question_policy": self.question_policy.as_dict(),
            "enforced_laws": sorted(self.enforced_laws),
            "metadata": self.metadata,
        }


def clamp_level(value: int, *, minimum: int = 0, maximum: int = 9) -> int:
    """Clamp an integer level into ARCHE's 0-9 behavioral scale."""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = minimum
    return max(minimum, min(maximum, parsed))


def build_delivery_policy(
    *,
    state: str | None = None,
    zone: str | None = None,
    mode: str | None = None,
    agent_signals: dict[str, float] | None = None,
    enforced_laws: frozenset[str] | None = None,
    metadata: dict | None = None,
) -> DeliveryPolicy:
    """Create a moment-specific delivery policy from seed conditions.

    This is deliberately deterministic. Later versions can accept PRES128,
    STATE128, TRUST128, CONF256, mediator posture, cartridge preferences, and
    user-specific delivery memory.
    """
    signals = agent_signals or {}
    state = state or "Baseline"
    zone = zone or "engaged"
    mode = mode or "NORMAL"

    policy = DeliveryPolicy(
        enforced_laws=enforced_laws or frozenset(),
        metadata=metadata or {},
    )

    threat = float(signals.get("threat", 0.0) or 0.0)
    social = float(signals.get("social", 0.0) or 0.0)
    reason = float(signals.get("reason", 0.0) or 0.0)
    reward = float(signals.get("reward", 0.0) or 0.0)
    memory = float(signals.get("memory", signals.get("recall", 0.0)) or 0.0)

    # Mode-level defaults.
    if mode in {"CLINICAL", "NORMAL", "222", "666"}:
        policy.pacing_profile = PacingProfile.CRISP
        policy.typing_speed = "fast"
        policy.beat_pause_ms = 350
        policy.max_chars_per_beat = 320
        policy.directness_level = 7
        policy.warmth_level = 3
        policy.ending_style = EndingStyle.HARD_STOP
    elif mode in {"RELATIONAL", "111", "555"}:
        policy.pacing_profile = PacingProfile.GENTLE
        policy.typing_speed = "medium"
        policy.beat_pause_ms = 750
        policy.max_chars_per_beat = 220
        policy.warmth_level = 7
        policy.directness_level = 4
        policy.ending_style = EndingStyle.SOFT_LANDING
    elif mode in {"EXPLORATORY", "333", "444", "777"}:
        policy.pacing_profile = PacingProfile.EXPRESSIVE
        policy.typing_speed = "medium"
        policy.beat_pause_ms = 550
        policy.max_chars_per_beat = 360
        policy.question_policy = QuestionPolicy(True, 1, "clarifying", True)
        policy.ending_style = EndingStyle.ACTION_STEP
    elif mode in {"PROTECTIVE", "888", "911"}:
        policy.pacing_profile = PacingProfile.GENTLE
        policy.typing_speed = "slow"
        policy.beat_pause_ms = 900
        policy.max_chars_per_beat = 180
        policy.max_words = 140
        policy.warmth_level = 5
        policy.directness_level = 6
        policy.emotional_intensity = 2
        policy.certainty_style = CertaintyStyle.CAUTIOUS
        policy.ending_style = EndingStyle.SOFT_LANDING

    # State/zone modifiers.
    if zone == "mobilized" or threat > 0.55:
        policy.humor_allowed = False
        policy.max_words = min(policy.max_words, 180)
        policy.question_policy = QuestionPolicy(False, 0, "none", True)
        policy.certainty_style = CertaintyStyle.CAUTIOUS
        policy.directness_level = max(policy.directness_level, 7)
    elif social > 0.55 and reward > 0.45:
        policy.humor_allowed = True
        policy.warmth_level = max(policy.warmth_level, 6)

    if reason > 0.55 and threat < 0.45:
        policy.question_policy = QuestionPolicy(True, 1, "clarifying", True)
        policy.certainty_style = CertaintyStyle.PROVISIONAL

    if memory > 0.55 and threat < 0.5:
        policy.warmth_level = max(policy.warmth_level, 5)
        policy.max_chars_per_beat = min(policy.max_chars_per_beat, 260)

    if state in {"Shutdown", "Retreating", "Tender", "St1"}:
        policy.max_words = min(policy.max_words, 140)
        policy.max_chars_per_beat = min(policy.max_chars_per_beat, 180)
        policy.question_policy = QuestionPolicy(False, 0, "none", True)
        policy.ending_style = EndingStyle.SOFT_LANDING

    if state in {"Focused", "Sharp", "St3", "St9"} and threat < 0.45:
        policy.directness_level = max(policy.directness_level, 7)
        policy.pacing_profile = PacingProfile.CRISP

    policy.warmth_level = clamp_level(policy.warmth_level)
    policy.directness_level = clamp_level(policy.directness_level)
    policy.emotional_intensity = clamp_level(policy.emotional_intensity)
    policy.max_words = max(40, min(800, int(policy.max_words)))
    policy.max_chars_per_beat = max(80, min(600, int(policy.max_chars_per_beat)))
    policy.beat_pause_ms = max(100, min(2000, int(policy.beat_pause_ms)))

    return policy
