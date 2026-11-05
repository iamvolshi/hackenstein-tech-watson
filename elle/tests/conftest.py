"""Shared test doubles for the ELLE suite.

Canonical stubs previously defined (once each) in
``test_learning_pathways_and_maturity.py``, ``test_domain_objects.py`` and
``test_behavioral_invariants.py``. Test files import these from ``conftest``
instead of redefining them; no test logic is duplicated or changed.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Optional, Sequence

from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import GossipState
from elle.domain.parcel import Parcel
from elle.domain.procedure import Procedure
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import (
    CognitiveProvider,
    CognitiveRequest,
    CognitiveResponse,
    CognitiveUsage,
)
from elle.interfaces.epistemic import (
    EpistemicEvidence,
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.interfaces.sharon import SharonHoldItem
from elle.learning.judgment_strategy import (
    JudgmentAction,
    JudgmentStrategy,
)
from elle.learning.slow_path import SlowPathCoordinator
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


class DummyPassProcedure(Procedure):
    def __init__(self, concern_id: str = "concern-safety") -> None:
        super().__init__(
            procedure_id="proc-dummy-pass",
            name="Dummy Pass Procedure",
            concern_id=concern_id,
            description="Always asserts pass for testing.",
        )

    def is_applicable(self, parcel: Parcel) -> bool:
        return True

    def evaluate(self, parcel: Parcel, **context: object) -> Assessment:
        return Assessment.create(
            concern_id=self.concern_id,
            procedure_id=self.procedure_id,
            verdict=AssessmentVerdict.SATISFIED,
            rationale="Condition satisfied in test",
            confidence=0.95,
        )


class ContradictoryProcedure(Procedure):
    def __init__(self, concern_id: str = "concern-safety", fail: bool = False) -> None:
        self._fail = fail
        super().__init__(
            procedure_id=f"proc-contradict-{fail}",
            name="Contradictory Procedure",
            concern_id=concern_id,
            description="Evaluates according to fail flag.",
        )

    def is_applicable(self, parcel: Parcel) -> bool:
        return True

    def evaluate(self, parcel: Parcel, **context: object) -> Assessment:
        verdict = (
            AssessmentVerdict.ATTENTION_REQUIRED if self._fail else AssessmentVerdict.SATISFIED
        )
        return Assessment.create(
            concern_id=self.concern_id,
            procedure_id=self.procedure_id,
            verdict=verdict,
            rationale="Evaluated for contradiction test",
            confidence=0.9,
        )


class SampleProcedure(Procedure):
    """A test procedure that applies only when event payload contains 'target_key'."""

    def is_applicable(self, parcel: Parcel) -> bool:
        payload = parcel.event.payload
        # Source wraps payload in MappingProxyType, so test against the Mapping protocol
        return isinstance(payload, MappingProxyType) and "target_key" in payload

    def evaluate(self, parcel: Parcel, **context: object) -> Assessment:
        if not self.is_applicable(parcel):
            return Assessment.create(
                concern_id=self.concern_id,
                procedure_id=self.procedure_id,
                verdict=AssessmentVerdict.INCONCLUSIVE,
                rationale="Procedure not applicable to parcel payload",
                confidence=0.0,
            )
        return Assessment.create(
            concern_id=self.concern_id,
            procedure_id=self.procedure_id,
            verdict=AssessmentVerdict.SATISFIED,
            rationale="Target key verified in parcel event payload",
            confidence=0.95,
        )


class InvariantTestProcedure(Procedure):
    def __init__(self, concern_id: str, verdict: AssessmentVerdict | str) -> None:
        super().__init__(
            procedure_id=f"proc-{concern_id}",
            name="Invariant Test Procedure",
            concern_id=concern_id,
            description="Procedure for testing invariants",
        )
        self._verdict = verdict

    def is_applicable(self, parcel: Parcel) -> bool:
        return True

    def evaluate(self, parcel: Parcel, **context: object) -> Assessment:
        return Assessment.create(
            concern_id=self.concern_id,
            procedure_id=self.procedure_id,
            verdict=self._verdict,
            rationale=f"Evaluated with verdict {self._verdict}",
            confidence=1.0,
            assessment_id=f"asm-proc-{self.concern_id}",
        )


class MockCognitiveProvider(CognitiveProvider):
    """Mock provider whose raw content drives the coordinator's keyword judgment."""

    def __init__(self, target_verdict: str = "GRAY", rationale: str = "Verified by model") -> None:
        self._target_verdict = target_verdict
        self._rationale = rationale
        self.calls: list[CognitiveRequest] = []

    def provider_id(self) -> str:
        return "mock-cognitive-provider-v1"

    def complete(self, request: CognitiveRequest) -> CognitiveResponse:
        self.calls.append(request)
        content = f"{self._target_verdict}: {self._rationale}"
        return CognitiveResponse(
            content=content,
            finish_reason="stop",
            usage=CognitiveUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        )


class UnresolvedMockCognitiveProvider:
    """Mock cognitive boundary that resolves every judgment to GRAY (unresolved)."""

    def __init__(self, provider_name: str = "mock-unresolved-cognitive") -> None:
        self._provider_name = provider_name
        self.calls: list[CognitiveRequest] = []

    def provider_id(self) -> str:
        return self._provider_name

    def complete(self, request: CognitiveRequest) -> CognitiveResponse:
        self.calls.append(request)
        return CognitiveResponse(
            content="UNCERTAIN: Insufficient evidence to transition.",
            finish_reason="stop",
            usage=CognitiveUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
            raw_metadata={"provider": self._provider_name, "verdict": "UNRESOLVED"},
        )


class UnresolvedEpistemicProvider:
    """Epistemic boundary stub returning PENDING (unresolved) grounding."""

    def __init__(self) -> None:
        self.inquiries: list[EpistemicInquiry] = []

    def is_available(self) -> bool:
        return True

    def query_grounding(self, inquiry: EpistemicInquiry) -> EpistemicEvidence:
        self.inquiries.append(inquiry)
        return EpistemicEvidence(
            evidence_id=f"evd-{inquiry.inquiry_id}",
            inquiry_id=inquiry.inquiry_id,
            status=EpistemicGroundingStatus.PENDING,
            confidence=0.0,
            claims=(),
            provenance_markers={"boundary": "ERIE_UNRESOLVED"},
        )


class MemorySharonSurface:
    """Synthetic SHARON hold surface keyed by (namespace, key)."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], SharonHoldItem] = {}

    def put_held_item(self, item: SharonHoldItem) -> bool:
        self._items[(item.hold_namespace, item.key)] = item
        return True

    def get_held_item(self, key: str, namespace: str = "default") -> Optional[SharonHoldItem]:
        return self._items.get((namespace, key))

    def release_held_item(self, key: str, namespace: str = "default") -> bool:
        lookup = (namespace, key)
        if lookup in self._items:
            del self._items[lookup]
            return True
        return False

    def list_held_items(self, namespace: str = "default") -> Sequence[SharonHoldItem]:
        return tuple(item for (ns, _), item in self._items.items() if ns == namespace)


__all__ = [
    "ContradictoryProcedure",
    "DummyPassProcedure",
    "InvariantTestProcedure",
    "MemorySharonSurface",
    "MockCognitiveProvider",
    "SampleProcedure",
    "SuspendStrategy",
    "UnresolvedEpistemicProvider",
    "UnresolvedMockCognitiveProvider",
    "make_seam_coordinator",
    "run_two_turn_lifecycle",
]


class SuspendStrategy(JudgmentStrategy):
    """Custom policy mapping SUSPEND responses to SUSPENDED (a state the default
    keyword ladder cannot reach). Records dispatched responses so tests can prove
    the coordinator delegated judgment through the seam."""

    def __init__(self) -> None:
        self.dispatched: list[CognitiveResponse] = []

    def judge(self, response: CognitiveResponse) -> JudgmentAction:
        self.dispatched.append(response)
        if "SUSPEND" in response.content.upper():
            return JudgmentAction(
                state=GossipState.SUSPENDED,
                action="SUSPENDED",
                form_rule=False,
            )
        return super().judge(response)


def make_seam_coordinator(
    strategy: JudgmentStrategy | None,
    verdict: str,
) -> SlowPathCoordinator:
    """Coordinator over one concern/one procedure with a canned provider verdict."""
    return SlowPathCoordinator(
        concerns=[
            Concern.create(
                name="ConS",
                dimension="safety",
                description="",
                concern_id="concern-seam",
            )
        ],
        procedures=[DummyPassProcedure("concern-seam")],
        cognitive_provider=MockCognitiveProvider(target_verdict=verdict, rationale="seam probe"),
        strategy=strategy,
    )


def run_two_turn_lifecycle(
    strategy: JudgmentStrategy | None,
    verdict: str,
    store: InMemoryDevelopmentalHistoryStore,
) -> tuple[object, object]:
    """Two real slow-path turns: gray default, then provider judgment via strategy."""
    coordinator = make_seam_coordinator(strategy, verdict)
    scope = RuleScope.project("project-seam")
    thesis = "Agent runbooks should grow safety thresholds."

    result1 = coordinator.run_progression_turn(
        event=Event.create("turn1", payload={"action": "analyze"}),
        scope=scope,
        thesis=thesis,
        trigger_cognitive_judgment=False,
    )
    store.record_gossip_transition(result1.gossip, note="turn1 gray default")

    result2 = coordinator.run_progression_turn(
        event=Event.create("turn2", payload={"action": "judge"}),
        scope=scope,
        thesis=thesis,
        existing_gossip=result1.gossip,
        trigger_cognitive_judgment=True,
    )
    store.record_gossip_transition(result2.gossip, note="turn2 strategy judgment")
    return result1, result2
