"""
Core-to-Behavior bridge for ARCHEngine.

Core proposes. Behavior commits.

This module converts inert Core response seeds into inert Behavior requests.
It does not select behavior, create commitments, execute effects, route models,
deliver expression, mutate workspace, or write archives.
"""

from __future__ import annotations

from .behavior import BehaviorRequest, create_behavior_request
from .core import ResponseSeed


CORE_BEHAVIOR_BRIDGE_VERSION = "0.1.0"


def behavior_request_from_response_seed(
    response_seed: ResponseSeed,
    *,
    subject: str | None = None,
    metadata: dict | None = None,
) -> BehaviorRequest:
    """Create a behavior request from a Core response seed.

    This preserves the architectural boundary between proposal and commitment:
    ResponseSeed is a proposal surface; BehaviorRequest asks whether that proposal
    should become committed action.
    """
    active_metadata = {
        "bridge_version": CORE_BEHAVIOR_BRIDGE_VERSION,
        "response_seed_id": response_seed.seed_id,
        "packet_id": response_seed.packet_id,
        "proposal_purpose": response_seed.purpose,
        **dict(metadata or {}),
    }

    return create_behavior_request(
        subject or response_seed.purpose or "core proposal",
        metadata=active_metadata,
    )
