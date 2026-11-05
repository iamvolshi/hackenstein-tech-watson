"""Core architectural boundary protocols for ELLE."""

from elle.interfaces.cognitive import (
    CognitiveMessage,
    CognitiveProvider,
    CognitiveRequest,
    CognitiveResponse,
    CognitiveRole,
    CognitiveUsage,
)
from elle.interfaces.epistemic import (
    EpistemicEvidence,
    EpistemicGroundingProvider,
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.interfaces.sharon import (
    SharonHoldItem,
    SharonHoldSurface,
)

__all__ = [
    "CognitiveMessage",
    "CognitiveProvider",
    "CognitiveRequest",
    "CognitiveResponse",
    "CognitiveRole",
    "CognitiveUsage",
    "EpistemicEvidence",
    "EpistemicGroundingProvider",
    "EpistemicGroundingStatus",
    "EpistemicInquiry",
    "SharonHoldItem",
    "SharonHoldSurface",
]
