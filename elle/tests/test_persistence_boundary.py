from __future__ import annotations

import pytest

from elle.domain.ancestry import ProvenanceTrace
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.bill import Bill
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation
from elle.domain.parcel import Parcel
from elle.domain.rule import Rule
from elle.domain.scope import RuleScope
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


def test_store_append_and_query_events_and_parcels() -> None:
    store = InMemoryDevelopmentalHistoryStore()

    ev1 = Event.create("system_boot", payload={"status": "ok"}, event_id="ev-boot-1")
    ev2 = Event.create("task_started", payload={"task_id": "T100"}, event_id="ev-task-1")
    store.append_event(ev1)
    store.append_event(ev2)

    all_events = store.get_events()
    assert len(all_events) == 2
    assert store.get_events(event_id="ev-boot-1")[0].event_type == "system_boot"

    obs = DevelopmentalObservation(
        observation_id="obs-1",
        event_type="metric",
        scope=RuleScope.project("project-obs"),
        payload={"text": "latency 5ms"},
    )
    store.append_observation(obs)
    assert len(store.get_observations()) == 1
    assert store.get_observations(observation_id="obs-1")[0].payload == {"text": "latency 5ms"}

    ass = Assessment.create(
        concern_id="concern-perf",
        procedure_id="proc-latency",
        verdict=AssessmentVerdict.SATISFIED,
        rationale="Low latency",
        assessment_id="ass-1",
    )
    store.append_assessment(ass)
    assert len(store.get_assessments()) == 1
    assert store.get_assessments(concern_id="concern-perf")[0].rationale == "Low latency"

    parcel = Parcel.create(event=ev1, assessments=[ass], observations=[obs], parcel_id="prc-1")
    store.append_parcel(parcel)
    assert len(store.get_parcels()) == 1
    assert store.get_parcels(parcel_id="prc-1")[0].event.event_id == "ev-boot-1"


def test_append_only_gossip_state_transitions_and_history_traceability() -> None:
    store = InMemoryDevelopmentalHistoryStore()

    gossip_initial = Gossip.create(
        thesis="Long running processes should periodically checkpoint",
        state=GossipState.GRAY,
        gossip_id="gsp-checkpoint-1",
    )
    store.record_gossip_transition(gossip_initial, note="Initial observation in gray state")

    # Transition 1: Promoted to ACTIVE
    gossip_active = gossip_initial.with_state(GossipState.ACTIVE)
    store.record_gossip_transition(gossip_active, note="Validated across 5 occurrences")

    # Transition 2: Contradicted / discarded by later evidence
    gossip_rejected = gossip_active.with_state(GossipState.DISCARDED)
    store.record_gossip_transition(gossip_rejected, note="Contradicted by out-of-memory benchmark")

    # Verify full history is preserved append-only
    history = store.get_gossip_history("gsp-checkpoint-1")
    assert len(history) == 3
    assert history[0].state == GossipState.GRAY
    assert history[1].state == GossipState.ACTIVE
    assert history[2].state == GossipState.DISCARDED

    # Verify latest gossip reflects current state
    latest = store.get_latest_gossip("gsp-checkpoint-1")
    assert latest is not None
    assert latest.state == GossipState.DISCARDED

    all_gossips = store.list_all_gossips()
    # The store records one revision per gossip transition; the same gossip id
    # appears in each append-only revision, so all three revisions are listed.
    assert len(all_gossips) == 3
    assert all(g.id == "gsp-checkpoint-1" for g in all_gossips)
    assert all_gossips[2].state == GossipState.DISCARDED

    with pytest.raises(ValueError, match="terminal Gossip state"):
        store.record_gossip_transition(gossip_rejected.with_state(GossipState.GRAY))


def test_append_only_provenance_trace_integrity_and_chain_traversal() -> None:
    store = InMemoryDevelopmentalHistoryStore()

    trace = ProvenanceTrace.create_root(
        root_type="developmental_milestone",
        metadata={"session_id": "sess-2025-01"},
    )
    trace2 = trace.extend("hypothesis_formulation", metadata={"hypothesis": "cache writes"})
    trace3 = trace2.extend("empirical_validation", metadata={"verdict": "confirmed"})

    store.append_provenance_trace(trace3)

    # Retrieve by the tip node id of the chain (source API)
    retrieved_trace = store.get_provenance_trace(trace3.current_node_id)
    assert retrieved_trace is not None
    assert retrieved_trace.verify_integrity() is True

    nodes = store.get_ancestry_chain(trace3.current_node_id)
    assert len(nodes) == 3
    assert nodes[0].node_type == "developmental_milestone"
    assert nodes[1].node_type == "hypothesis_formulation"
    assert nodes[2].node_type == "empirical_validation"
    assert nodes[2].parent_ids == (nodes[1].node_id,)
    assert nodes[1].parent_ids == (nodes[0].node_id,)


def test_rules_and_bills_persistence_and_scoping() -> None:
    store = InMemoryDevelopmentalHistoryStore()
    scope_a = RuleScope.project("project-gamma")
    scope_b = RuleScope.persona("persona-reviewer")

    trace = ProvenanceTrace.create_root("manual_configuration")
    rule_a = Rule.create(
        directive="Use strict typing in project gamma",
        scope=scope_a,
        provenance_trace=trace,
        rule_id="rule-a-1",
    )
    rule_b = Rule.create(
        directive="Always request double review",
        scope=scope_b,
        provenance_trace=trace,
        rule_id="rule-b-1",
    )

    store.append_rule(rule_a)
    store.append_rule(rule_b)

    assert len(store.get_rules()) == 2
    # Stored rules keep their exact scopes; a scope filter matches only that
    # exact scope (no sub-scope inheritance), so each filter returns its own rule.
    assert len(store.get_rules(scope=scope_a)) == 1
    assert store.get_rules(scope=scope_a)[0].rule_id == "rule-a-1"
    assert len(store.get_rules(scope=scope_b)) == 1
    assert store.get_rules(scope=scope_b)[0].rule_id == "rule-b-1"
    # rule_id lookup matches the rule's own rule_id.
    assert len(store.get_rules(rule_id="rule-b-1")) == 1
    assert store.get_rules(rule_id="rule-b-1")[0].rule_id == "rule-b-1"
    # scope lookup returns the rule bound to that scope.
    assert len(store.get_rules(scope=scope_b)) == 1
    assert store.get_rules(scope=scope_b)[0].rule_id == "rule-b-1"

    bill = Bill.create(
        title="Strict Type Adoption",
        proposition="Adopt pyright strict mode",
        scope=scope_a,
        bill_id="bill-100",
    )
    store.append_bill(bill)

    bills = store.get_bills(bill_id="bill-100")
    assert len(bills) == 1
    assert bills[0].title == "Strict Type Adoption"
    assert bills[0].scope == scope_a
