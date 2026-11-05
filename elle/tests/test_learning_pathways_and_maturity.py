from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest
from conftest import (
    ContradictoryProcedure,
    DummyPassProcedure,
    MockCognitiveProvider,
)

from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.bill import Bill
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import GossipState
from elle.domain.observation import DevelopmentalObservation
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import (
    CognitiveResponse,
)
from elle.learning.fast_path import (
    AuthoritativeInstruction,
    create_authoritative_bill,
    enact_authoritative_bill,
    enact_authoritative_rule,
)
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import (
    DevelopmentalSignalProfile,
    inspect_contradiction_history,
    measure_chronological_separation,
    measure_experiential_separation,
    measure_recurrence_and_frequency,
)
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


def test_fast_learning_path_rule_creation_without_synthetic_events_or_gossip() -> None:
    scope = RuleScope.project("project-phoenix")
    instruction = AuthoritativeInstruction.create(
        directive="Require type annotations on all public functions.",
        scope=scope,
        authority_source="team_lead_guideline",
        rationale="Improves code clarity and maintainability.",
        confidence=1.0,
        tags=["python", "typing"],
        metadata={"strict": True},
    )

    rule, trace = enact_authoritative_rule(instruction)

    assert rule.directive == "Require type annotations on all public functions."
    assert rule.rule_id is not None
    assert rule.scope == scope
    assert rule.confidence == 1.0
    assert "python" in rule.tags
    assert rule.provenance_trace is not None
    assert rule.provenance_trace.verify_integrity() is True

    ancestry_nodes = rule.get_ancestry_nodes()
    assert len(ancestry_nodes) == 1
    root_node = ancestry_nodes[0]
    assert root_node.node_type == "authoritative_instruction"
    assert root_node.metadata.get("authority_source") == "team_lead_guideline"


def test_fast_path_bill_creation_and_enactment() -> None:
    scope = RuleScope.persona("persona-qa-engineer")
    instruction = AuthoritativeInstruction.create(
        directive="All test functions must start with test_ prefix.",
        scope=scope,
        authority_source="qa_lead",
    )

    bill, bill_trace = create_authoritative_bill(instruction, title="Test Naming Standard")
    assert bill.title == "Test Naming Standard"
    assert bill.proposition == "All test functions must start with test_ prefix."
    assert bill.scope == scope
    # Bills are never LAW in ELLE: the legislative boundary always holds.
    assert bill.is_law is False
    assert bill_trace.verify_integrity() is True

    rule, bill_enacted, rule_trace = enact_authoritative_bill(
        instruction, title="Test Naming Standard"
    )
    assert rule.directive == bill_enacted.proposition
    assert rule.scope == bill_enacted.scope
    assert rule.provenance_trace is not None
    assert rule.provenance_trace.verify_integrity() is True
    assert isinstance(bill_enacted, Bill)
    assert isinstance(rule, Rule)
    assert not bill_enacted.is_law


def test_maturity_signals_chronological_vs_experiential_separation() -> None:
    t0 = datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    t1 = datetime(2025, 1, 1, 10, 30, 0, tzinfo=timezone.utc)
    t2 = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    # Chronological separation depends strictly on timestamp span
    chrono_diff_1 = measure_chronological_separation(t0, t1)
    chrono_diff_2 = measure_chronological_separation(t0, t2)
    assert chrono_diff_1 == 1800.0
    assert chrono_diff_2 == 7200.0

    # Experiential separation depends on discrete interactions/turns, regardless of time
    exp_diff_turns = measure_experiential_separation(10, 25)
    assert exp_diff_turns == 15

    # List-based experiential separation
    items = ["event1", "event2", "event3", "event4"]
    exp_diff_seq = measure_experiential_separation(items)
    assert exp_diff_seq == 3

    # Verify independence: same chronological time with differing experiential steps
    events_burst = [
        Event.create("ev1", timestamp=t0),
        Event.create("ev2", timestamp=t0),
        Event.create("ev3", timestamp=t0),
    ]
    burst_chrono = measure_chronological_separation(events_burst)
    burst_experiential = measure_experiential_separation(events_burst)
    assert burst_chrono == 0.0
    assert burst_experiential == 2


def test_recurrence_and_contradiction_signal_computation() -> None:
    obs1 = DevelopmentalObservation(
        observation_id="obs-tool-a",
        event_type="tool_invocation",
        scope=RuleScope.project("project-claims"),
        payload={"name": "tool_a", "status": "executed"},
        sequence_number=0,
        recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    obs2 = DevelopmentalObservation(
        observation_id="obs-tool-a-2",
        event_type="tool_invocation",
        scope=RuleScope.project("project-claims"),
        payload={"name": "tool_a", "status": "executed"},
        sequence_number=1,
        recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    obs3 = DevelopmentalObservation(
        observation_id="obs-tool-a-3",
        event_type="tool_invocation",
        scope=RuleScope.project("project-claims"),
        payload={"name": "tool_a", "status": "executed"},
        sequence_number=2,
        recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )

    recurrence = measure_recurrence_and_frequency(
        [obs1, obs2, obs3], total_span_events=10, total_span_seconds=60.0
    )
    assert recurrence.recurrence_count == 3
    assert recurrence.frequency == 0.3

    # The classifier understands the project's own enum verdicts by meaning:
    # SATISFIED supports, ATTENTION_REQUIRED contradicts.
    pass_assessment = Assessment.create(
        concern_id="concern-audit",
        procedure_id="proc-1",
        verdict=AssessmentVerdict.SATISFIED,
        rationale="Valid execution",
        assessment_id="ass-pass",
    )
    fail_assessment = Assessment.create(
        concern_id="concern-audit",
        procedure_id="proc-2",
        verdict=AssessmentVerdict.ATTENTION_REQUIRED,
        rationale="Invalid parameters",
        assessment_id="ass-fail",
    )

    contradiction_hist = inspect_contradiction_history([pass_assessment, fail_assessment])
    assert contradiction_hist.has_contradictions is True
    assert contradiction_hist.contradicting_count == 1
    assert contradiction_hist.supporting_count == 1
    assert contradiction_hist.total_count == 2
    assert contradiction_hist.contradiction_ratio == 0.5

    # Raw string verdicts remain classified by the keyword sets.
    keyword_hist = inspect_contradiction_history(
        [
            Assessment.create(concern_id="c", procedure_id="p", verdict="PASS", rationale="r"),
            Assessment.create(concern_id="c", procedure_id="p", verdict="FAIL", rationale="r"),
            Assessment.create(
                concern_id="c", procedure_id="p", verdict="UNRESOLVED", rationale="r"
            ),
        ]
    )
    assert keyword_hist.supporting_count == 1
    assert keyword_hist.contradicting_count == 1
    assert keyword_hist.neutral_count == 1

    profile = DevelopmentalSignalProfile.compute(
        observations=[obs1, obs2, obs3],
        assessments=[pass_assessment, fail_assessment],
        turn_span=5,
    )
    assert profile.experiential_separation_turns == 5
    assert profile.contradicting_assessments == 1


def test_slow_learning_path_gray_default_and_lifecycle_progression() -> None:
    concern = Concern.create(
        name="Operational Safety",
        dimension="safety",
        description="Ensure bounded execution safe practices.",
        concern_id="concern-safety",
    )
    procedure = DummyPassProcedure(concern_id="concern-safety")
    coordinator = SlowPathCoordinator(concerns=[concern], procedures=[procedure])

    scope = RuleScope.project("project-matrix")
    event = Event.create("agent_action", payload={"action": "read_file", "target": "config.json"})
    obs = DevelopmentalObservation(
        observation_id="obs-file-access",
        event_type="file_access",
        scope=scope,
        payload={"text": "Read config"},
    )

    # Step 1: Progression turn without cognitive invocation defaults Gossip to GRAY
    result1 = coordinator.run_progression_turn(
        event=event,
        scope=scope,
        thesis="Agents should cache configuration files after first read.",
        observations=[obs],
        trigger_cognitive_judgment=False,
    )

    assert result1.gossip.is_gray is True
    assert result1.gossip.state == GossipState.GRAY
    assert len(result1.assessments) == 1
    assert result1.assessments[0].verdict == AssessmentVerdict.SATISFIED
    assert result1.parcel.event.event_type == "agent_action"
    assert result1.provenance_trace.verify_integrity() is True

    # Step 2: Next turn with a CONCLUDED cognitive verdict forms a Rule
    mock_cognitive = MockCognitiveProvider(
        target_verdict="CONCLUDED", rationale="High frequency observed and verified"
    )
    coordinator_with_cog = SlowPathCoordinator(
        concerns=[concern],
        procedures=[procedure],
        cognitive_provider=mock_cognitive,
    )

    event2 = Event.create(
        "agent_action", payload={"action": "read_file_cached", "target": "config.json"}
    )
    result2 = coordinator_with_cog.run_progression_turn(
        event=event2,
        scope=scope,
        thesis="Agents should cache configuration files after first read.",
        observations=[obs],
        existing_gossip=result1.gossip,
        trigger_cognitive_judgment=True,
    )

    assert len(mock_cognitive.calls) == 1
    # The provider said CONCLUDED, so gossip leaves GRAY and a rule is formed.
    assert result2.gossip.state == GossipState.RESOLVED
    assert result2.gossip.is_gray is False
    assert result2.rule is not None
    assert result2.rule.directive == "Agents should cache configuration files after first read."
    assert result2.cognitive_response is not None
    assert "CONCLUDED" in result2.cognitive_response.content

    # Step 3: A later turn must not demote the resolved gossip — the lifecycle
    # progresses forward; observations accumulate while state is preserved.
    result3 = coordinator_with_cog.run_progression_turn(
        event=Event.create(
            "agent_action", payload={"action": "read_file_cached", "target": "config.json"}
        ),
        scope=scope,
        thesis="Agents should cache configuration files after first read.",
        observations=[obs],
        existing_gossip=result2.gossip,
    )
    assert result3.gossip.gossip_id == result2.gossip.gossip_id
    assert result3.gossip.state == GossipState.RESOLVED
    assert result3.gossip.is_gray is False
    assert any(o.observation_id == obs.observation_id for o in result3.gossip.observations)
    # Without a store, repeat-turn provenance stays intact
    assert result3.provenance_trace.verify_integrity() is True


def test_async_provider_is_awaited_and_synchronous_entry_point_rejects_it() -> None:
    class AsyncProvider:
        def __init__(self) -> None:
            self.calls = 0

        def provider_id(self) -> str:
            return "async-test-provider"

        async def complete(self, request: object) -> CognitiveResponse:
            self.calls += 1
            return CognitiveResponse(content="CONCLUDED", finish_reason="stop")

    provider = AsyncProvider()
    coordinator = SlowPathCoordinator(cognitive_provider=provider)  # type: ignore[arg-type]
    event = Event.create("async-test")
    scope = RuleScope.project("async-project")

    async_result = asyncio.run(
        coordinator.run_progression_turn_async(
            event=event,
            scope=scope,
            thesis="Async provider contract works",
            trigger_cognitive_judgment=True,
        )
    )
    assert provider.calls == 1
    assert async_result.gossip.state is GossipState.RESOLVED
    assert async_result.rule is not None

    with pytest.raises(TypeError, match="run_progression_turn_async"):
        coordinator.run_progression_turn(
            event=event,
            scope=scope,
            thesis="Sync path must reject async provider",
            trigger_cognitive_judgment=True,
        )


def test_terminal_gossip_cannot_be_judged_or_state_demoted() -> None:
    """RESOLVED/DISCARDED are final: a second judgment (whose ambiguous
    response maps to GRAY) or an explicit conflicting state must never
    silently demote a terminal gossip — mirroring the store's guard."""
    concern = Concern.create(
        name="Terminal Safety", dimension="safety", description="", concern_id="c-term"
    )
    coordinator_with_concluded = SlowPathCoordinator(
        concerns=[concern],
        procedures=[DummyPassProcedure("c-term")],
        cognitive_provider=MockCognitiveProvider(target_verdict="CONCLUDED"),
    )
    scope = RuleScope.project("terminal")
    thesis = "Terminal thesis"

    result = coordinator_with_concluded.run_progression_turn(
        event=Event.create("e1"), scope=scope, thesis=thesis, trigger_cognitive_judgment=True
    )
    assert result.gossip.state is GossipState.RESOLVED

    # A second judgment on the resolved gossip must fail loudly...
    with pytest.raises(ValueError, match="terminal"):
        coordinator_with_concluded.run_progression_turn(
            event=Event.create("e2"),
            scope=scope,
            thesis=thesis,
            existing_gossip=result.gossip,
            trigger_cognitive_judgment=True,
        )
    # ...and so must an explicit conflicting state via the maintenance path.
    with pytest.raises(ValueError, match="terminal"):
        coordinator_with_concluded.update_or_create_gossip(
            thesis=thesis,
            parcel=result.parcel,
            existing_gossip=result.gossip,
            state=GossipState.GRAY,
        )
    # Re-affirming the same terminal state stays legal.
    _, parcel, _ = coordinator_with_concluded.update_or_create_gossip(
        thesis=thesis,
        parcel=result.parcel,
        existing_gossip=result.gossip,
        state=GossipState.RESOLVED,
    )
    assert parcel is not None

    discarded = result.gossip.with_state(GossipState.DISCARDED)
    with pytest.raises(ValueError, match="terminal"):
        coordinator_with_concluded.update_or_create_gossip(
            thesis=thesis,
            parcel=result.parcel,
            existing_gossip=discarded,
            state=GossipState.ACTIVE,
        )


def test_store_records_true_gossip_lifecycle_across_turns() -> None:
    """The append-only store must show the real lifecycle: GRAY turn 1, RESOLVED turn 2."""
    concern = Concern.create(
        name="Lifecycle Safety",
        dimension="safety",
        description="Guards lifecycle progression.",
        concern_id="concern-lifecycle",
    )
    procedure = DummyPassProcedure(concern_id="concern-lifecycle")
    mock_cognitive = MockCognitiveProvider(target_verdict="CONCLUDED", rationale="verified")
    coordinator = SlowPathCoordinator(
        concerns=[concern], procedures=[procedure], cognitive_provider=mock_cognitive
    )
    store = InMemoryDevelopmentalHistoryStore()
    scope = RuleScope.project("project-lifecycle")
    thesis = "Lifecycle thesis"

    result1 = coordinator.run_progression_turn(event=Event.create("e1"), scope=scope, thesis=thesis)
    store.record_gossip_transition(result1.gossip, note="turn 1: gray default")

    result2 = coordinator.run_progression_turn(
        event=Event.create("e2"),
        scope=scope,
        thesis=thesis,
        existing_gossip=result1.gossip,
        trigger_cognitive_judgment=True,
    )
    store.record_gossip_transition(result2.gossip, note="turn 2: concluded")

    history = store.get_gossip_history(result1.gossip.gossip_id)
    assert len(history) == 2
    # Append-only lifecycle: the store proves state moved GRAY -> RESOLVED.
    assert history[0].state == GossipState.GRAY
    assert history[1].state == GossipState.RESOLVED
    assert store.get_latest_gossip(result1.gossip.gossip_id) is result2.gossip


def test_recurrence_via_contradictory_procedure_flow() -> None:
    """Sanity check that contradictory verdicts still produce attributable assessments."""
    concern = Concern.create(
        name="Contradiction Safety",
        dimension="safety",
        description="Guards contradiction handling.",
        concern_id="concern-contradiction",
    )
    proc = ContradictoryProcedure(concern_id="concern-contradiction", fail=True)
    coordinator = SlowPathCoordinator(concerns=[concern], procedures=[proc])

    scope = RuleScope.project("project-contradiction")
    event = Event.create("agent_action", payload={"action": "deploy"})
    result = coordinator.run_progression_turn(
        event=event,
        scope=scope,
        thesis="Deploys should ship with rollback scripts.",
        trigger_cognitive_judgment=False,
    )

    assert len(result.assessments) == 1
    assert result.assessments[0].verdict == AssessmentVerdict.ATTENTION_REQUIRED
    assert result.gossip.state == GossipState.GRAY
