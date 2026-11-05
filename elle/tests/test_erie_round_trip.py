"""ERIE round-trip acceptance: trigger -> inquiry -> evidence -> judgment.

Pins the working epistemic loop: attention records a node + opaque token
(and builds no inquiry), evidence joins ancestry as a node, and judgment
renders evidence as prompt context while the strategy still owns the
verdict. Evidence never becomes judgment directly.
"""

from __future__ import annotations

import asyncio

import pytest

from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import Gossip
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import CognitiveRequest
from elle.interfaces.epistemic import (
    EpistemicEvidence,
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import DevelopmentalSignalProfile
from conftest import DummyPassProcedure, MockCognitiveProvider


class _Always:
    def should_query_grounding(self, gossip: Gossip, profile: DevelopmentalSignalProfile) -> bool:
        return True


class _VerifyingErie:
    def __init__(self) -> None:
        self.inquiries: list[EpistemicInquiry] = []

    def is_available(self) -> bool:
        return True

    async def query_grounding(self, inquiry: EpistemicInquiry) -> EpistemicEvidence:
        self.inquiries.append(inquiry)
        return EpistemicEvidence(
            evidence_id=f"evd-{inquiry.inquiry_id}",
            inquiry_id=inquiry.inquiry_id,
            status=EpistemicGroundingStatus.VERIFIED,
            confidence=0.9,
            claims=("latency under budget",),
            provenance_markers={"authority": "test-erie"},
        )


def _coordinator() -> SlowPathCoordinator:
    return SlowPathCoordinator(
        concerns=[
            Concern.create(
                name="Con",
                dimension="reliability",
                description="",
                concern_id="concern-erie-rt",
            )
        ],
        procedures=[DummyPassProcedure("concern-erie-rt")],
        cognitive_provider=MockCognitiveProvider(target_verdict="CONCLUDED"),
        epistemic_trigger_policy=_Always(),  # type: ignore[arg-type]
    )


def test_full_round_trip() -> None:
    coordinator = _coordinator()
    erie = _VerifyingErie()
    scope = RuleScope.project("proj-erie-rt")
    thesis = "Latency stays within budget"

    turn1 = coordinator.run_progression_turn(
        event=Event.create("metric_seen", payload={"p99_ms": 120}),
        scope=scope,
        thesis=thesis,
        schedule_epistemic_grounding=True,
    )
    assert turn1.epistemic_inquiry_requested is True
    assert isinstance(turn1.epistemic_inquiry_token, str)

    inquiry = EpistemicInquiry(
        inquiry_id=turn1.epistemic_inquiry_token,
        query=thesis,
        context_markers=["project:proj-erie-rt"],
        metadata={"gossip_id": turn1.gossip.gossip_id},
    )
    assert erie.is_available()
    evidence = asyncio.run(erie.query_grounding(inquiry))
    assert evidence.status == EpistemicGroundingStatus.VERIFIED

    grounded = turn1.provenance_trace.extend(
        "epistemic_evidence_received",
        metadata={"evidence_id": evidence.evidence_id, "status": evidence.status.value},
    )
    chain = [n.node_type for n in grounded.nodes]
    assert "epistemic_inquiry_requested" in chain
    assert "epistemic_evidence_received" in chain

    turn2 = coordinator.run_progression_turn(
        event=Event.create("metric_seen", payload={"p99_ms": 118}),
        scope=scope,
        thesis=thesis,
        existing_gossip=turn1.gossip,
        trigger_cognitive_judgment=True,
        epistemic_evidence=[evidence],
    )
    assert turn2.gossip.state.value == "RESOLVED"
    assert turn2.rule is not None
    # Evidence reached the provider as context, not as verdict.
    seen = coordinator.cognitive_provider.calls[-1]  # type: ignore[union-attr]
    assert isinstance(seen, CognitiveRequest)
    assert "External Grounding Evidence" in seen.messages[1].content
    assert "evd-" in seen.messages[1].content


def test_no_evidence_renders_historical_prompt() -> None:
    coordinator = _coordinator()
    scope = RuleScope.project("proj-erie-rt")
    gossip = Gossip.create(thesis="t", gossip_id="g-evidence-free")
    profile = coordinator.compute_signals(
        parcel=coordinator.process_event_to_parcel(Event.create("e", payload={}))[0]
    )
    provider = coordinator.cognitive_provider
    assert isinstance(provider, MockCognitiveProvider)
    coordinator.perform_cognitive_judgment(
        gossip=gossip,
        signal_profile=profile,
        scope=scope,
        epistemic_evidence=[
            EpistemicEvidence(
                evidence_id="evd-1",
                inquiry_id="inq-1",
                status=EpistemicGroundingStatus.VERIFIED,
            )
        ],
    )
    coordinator.perform_cognitive_judgment(
        gossip=gossip, signal_profile=profile, scope=scope
    )
    with_prompt = provider.calls[-2].messages[1].content
    without_prompt = provider.calls[-1].messages[1].content
    assert "External Grounding Evidence" in with_prompt
    assert "evd-1" in with_prompt
    assert "External Grounding Evidence" not in without_prompt
    # Untouched by the feature: the historical rendering is unchanged.
    assert without_prompt.startswith("Gossip Thesis: t\n")


def test_rejects_non_evidence() -> None:
    coordinator = _coordinator()
    scope = RuleScope.project("proj-erie-rt")
    gossip = Gossip.create(thesis="t", gossip_id="g-bad-evidence")
    profile = coordinator.compute_signals(
        parcel=coordinator.process_event_to_parcel(Event.create("e", payload={}))[0]
    )
    with pytest.raises(TypeError):
        coordinator.perform_cognitive_judgment(
            gossip=gossip,
            signal_profile=profile,
            scope=scope,
            epistemic_evidence=[object()],  # type: ignore[list-item]
        )
