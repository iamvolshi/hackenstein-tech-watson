"""End-to-end ERIE round-trip: trigger -> inquiry -> evidence -> judgment.

Run from the repo root:  python examples/erie_round_trip.py

Leg 1 runs a slow-path turn with epistemic scheduling: the wired trigger
policy asks ERIE about the gossip, and the turn records attention
(``epistemic_inquiry_requested`` node + opaque token). ELLE builds no
inquiry — the question-representation GRAY stays host-side.

Leg 2 is the host/ERIE side: build the inquiry from the gossip thesis,
query a grounding provider, and extend the trace with an
``epistemic_evidence_received`` node so evidence joins ancestry.

Leg 3 runs judgment with the evidence in context: the strategy still
owns what the response means; evidence never becomes judgment directly.
Everything persists to a JSONL store and reloads after reopen.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import Gossip
from elle.domain.procedure import Procedure
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import (
    CognitiveRequest,
    CognitiveResponse,
    CognitiveUsage,
)
from elle.interfaces.epistemic import (
    EpistemicEvidence,
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import DevelopmentalSignalProfile
from elle.persistence.jsonl_store import JsonlDevelopmentalHistoryStore


class AlwaysProcedure(Procedure):
    def is_applicable(self, parcel: object) -> bool:
        return True

    def evaluate(self, parcel: object, **context: object) -> Assessment:
        return Assessment.create(
            concern_id="concern-erie",
            procedure_id=self.procedure_id,
            verdict=AssessmentVerdict.SATISFIED,
            rationale="Telemetry nominal",
            confidence=0.9,
        )


class AlwaysTrigger:
    def should_query_grounding(
        self, gossip: Gossip, profile: DevelopmentalSignalProfile
    ) -> bool:
        return True


class ConcludingProvider:
    def provider_id(self) -> str:
        return "demo-concluding-provider"

    def complete(self, request: CognitiveRequest) -> CognitiveResponse:
        evidence_sections = sum(
            "External Grounding Evidence" in msg.content for msg in request.messages
        )
        return CognitiveResponse(
            content=f"CONCLUDED: telemetry supports the thesis ({evidence_sections} evidence sections seen)",
            finish_reason="stop",
            usage=CognitiveUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        )


class VerifyingErieProvider:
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
            confidence=0.92,
            claims=("p99 latency under budget for 30d", "no contradictory deploys found"),
            provenance_markers={"authority": "demo-erie"},
        )


def main() -> None:
    scope = RuleScope.project("demo-erie")
    concern = Concern.create(
        name="latency",
        dimension="reliability",
        description="Keep latency in budget",
        concern_id="concern-erie",
    )
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[AlwaysProcedure(concern_id=concern.concern_id, description="probe")],
        cognitive_provider=ConcludingProvider(),  # type: ignore[arg-type]
        epistemic_trigger_policy=AlwaysTrigger(),  # type: ignore[arg-type]
    )
    erie = VerifyingErieProvider()
    thesis = "Latency stays within budget"

    with tempfile.TemporaryDirectory() as tmp:
        store = JsonlDevelopmentalHistoryStore(Path(tmp) / "history.jsonl")

        # Leg 1: attention. Policy fires; turn records the node + token.
        event1 = Event.create("metric_seen", payload={"p99_ms": 120})
        turn1 = coordinator.run_progression_turn(
            event=event1,
            scope=scope,
            thesis=thesis,
            schedule_epistemic_grounding=True,
        )
        print("leg 1 — attention requested:", turn1.epistemic_inquiry_requested)
        print("leg 1 — token:", turn1.epistemic_inquiry_token)
        assert turn1.epistemic_inquiry_requested and turn1.epistemic_inquiry_token

        # Leg 2: grounding. Host builds the inquiry; ERIE answers; the
        # evidence joins ancestry as a provenance node.
        inquiry = EpistemicInquiry(
            inquiry_id=turn1.epistemic_inquiry_token,
            query=thesis,
            context_markers=[f"{scope.level.value}:{scope.scope_id}"],
            metadata={"gossip_id": turn1.gossip.gossip_id},
        )
        assert erie.is_available()
        evidence = asyncio.run(erie.query_grounding(inquiry))
        grounded_trace = turn1.provenance_trace.extend(
            "epistemic_evidence_received",
            metadata={
                "evidence_id": evidence.evidence_id,
                "inquiry_id": evidence.inquiry_id,
                "status": evidence.status.value,
                "confidence": evidence.confidence,
            },
        )
        print(f"leg 2 — evidence: {evidence.status.value} ({evidence.confidence})")
        for claim in evidence.claims:
            print(f"leg 2 — claim: {claim}")

        # Leg 3: judgment with evidence in context. Strategy still judges;
        # evidence never becomes the verdict directly.
        event2 = Event.create("metric_seen", payload={"p99_ms": 118})
        turn2 = coordinator.run_progression_turn(
            event=event2,
            scope=scope,
            thesis=thesis,
            existing_gossip=turn1.gossip,
            trigger_cognitive_judgment=True,
            epistemic_evidence=[evidence],
        )
        print("leg 3 — gossip state:", turn2.gossip.state.value)
        print("leg 3 — rule formed:", turn2.rule is not None)
        assert turn2.rule is not None

        store.append_event(event1)
        store.append_parcel(turn1.parcel)
        store.record_gossip_transition(turn1.gossip, note="erie attention")
        store.append_provenance_trace(grounded_trace)
        store.append_event(event2)
        store.record_gossip_transition(turn2.gossip, note="erie-grounded judgment")
        store.append_rule(turn2.rule)

        reopened = JsonlDevelopmentalHistoryStore(Path(tmp) / "history.jsonl")
        print("events after reopen:", len(reopened.get_events()))
        print("rules after reopen:", len(reopened.get_rules()))


if __name__ == "__main__":
    main()
