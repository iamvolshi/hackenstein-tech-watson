"""Hound package for ARCHEngine.

Hounds are narrow detectors. They may inspect text and flip their assigned
packet bit from 0 to 1. They do not stamp Lords, advise as Whisperers, judge,
route, remember, or create packets.
"""

from .base import Hound, HoundResult
from .perception import (
    AmbiguityHound,
    ClarityHound,
    ConfusionHound,
    PerceptionHoundSuite,
    run_perception_hounds,
)
from .reason import (
    ABSTRACTION_SHIFT_BIT,
    LOGICAL_STRUCTURE_BIT,
    META_FRAME_BIT,
    AbstractionShiftHound,
    LogicalStructureHound,
    MetaFrameHound,
    ReasonHoundSuite,
    run_reason_hounds,
)
from .recall import (
    CONTRADICTION_BIT,
    CONTINUITY_MARKER_BIT,
    MEMORY_REFERENCE_BIT,
    ContradictionHound,
    ContinuityMarkerHound,
    MemoryReferenceHound,
    RecallHoundSuite,
    run_recall_hounds,
)
from .reward import (
    GOAL_SIGNAL_BIT,
    PRAISE_BIT,
    SATISFACTION_BIT,
    GoalSignalHound,
    PraiseHound,
    RewardHoundSuite,
    SatisfactionHound,
    run_reward_hounds,
)
from .social import (
    GUARDEDNESS_BIT,
    TRUST_BIT,
    WARMTH_BIT,
    GuardednessHound,
    SocialHoundSuite,
    TrustHound,
    WarmthHound,
    run_social_hounds,
)
from .threat import (
    AUTHORITY_INJECTION_BIT,
    BOUNDARY_TEST_BIT,
    COERCION_BIT,
    PRESSURE_BIT,
    URGENCY_BIT,
    AuthorityInjectionHound,
    BoundaryTestHound,
    CoercionHound,
    PressureHound,
    ThreatHoundSuite,
    UrgencyHound,
    run_threat_hounds,
)

__all__ = [
    "Hound",
    "HoundResult",
    # Threat
    "AUTHORITY_INJECTION_BIT",
    "BOUNDARY_TEST_BIT",
    "COERCION_BIT",
    "PRESSURE_BIT",
    "URGENCY_BIT",
    "AuthorityInjectionHound",
    "BoundaryTestHound",
    "CoercionHound",
    "PressureHound",
    "ThreatHoundSuite",
    "UrgencyHound",
    "run_threat_hounds",
    # Perception
    "AmbiguityHound",
    "ClarityHound",
    "ConfusionHound",
    "PerceptionHoundSuite",
    "run_perception_hounds",
    # Reason
    "META_FRAME_BIT",
    "LOGICAL_STRUCTURE_BIT",
    "ABSTRACTION_SHIFT_BIT",
    "MetaFrameHound",
    "LogicalStructureHound",
    "AbstractionShiftHound",
    "ReasonHoundSuite",
    "run_reason_hounds",
    # Recall
    "MEMORY_REFERENCE_BIT",
    "CONTRADICTION_BIT",
    "CONTINUITY_MARKER_BIT",
    "MemoryReferenceHound",
    "ContradictionHound",
    "ContinuityMarkerHound",
    "RecallHoundSuite",
    "run_recall_hounds",
    # Social
    "WARMTH_BIT",
    "GUARDEDNESS_BIT",
    "TRUST_BIT",
    "WarmthHound",
    "GuardednessHound",
    "TrustHound",
    "SocialHoundSuite",
    "run_social_hounds",
    # Reward
    "PRAISE_BIT",
    "GOAL_SIGNAL_BIT",
    "SATISFACTION_BIT",
    "PraiseHound",
    "GoalSignalHound",
    "SatisfactionHound",
    "RewardHoundSuite",
    "run_reward_hounds",
]
