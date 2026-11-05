"""Pluggable ERIE trigger policy for the slow path (OCME-008, Shape A).

Owns "when gossip should ask": the policy mapping a gossip item and its
deterministic signal profile to a yes/no attention decision. This seam is
the *decision* boundary only — the exchange itself (epistemic-question
representation, request/response formats, retry behavior, evidence
authority) stays behind its GRAYs.

When the policy fires, the turn records an ``epistemic_inquiry_requested``
provenance node and emits an opaque inquiry token on the turn result for
the host/ERIE side to fulfill. No ``EpistemicInquiry`` is constructed:
the question-representation GRAY is not resolved here.

Laws preserved: ELLE gives ERIE attention; ERIE gives ELLE knowledge.
Evidence joins ancestry — it never becomes learning judgment directly.
ERIE UNKNOWN (or absent) never means FALSE. Triggering is deterministic:
no CognitiveProvider involvement.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from elle.domain.gossip import Gossip
from elle.maturity.signals import DevelopmentalSignalProfile


@runtime_checkable
class EpistemicTriggerPolicy(Protocol):
    """Decides whether a gossip item should request ERIE grounding."""

    def should_query_grounding(
        self, gossip: Gossip, profile: DevelopmentalSignalProfile
    ) -> bool:
        """Return True when this turn should ask ERIE about the gossip."""
        ...
