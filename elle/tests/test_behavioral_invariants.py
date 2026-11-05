from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from types import MappingProxyType

import pytest
from conftest import (
    DummyPassProcedure,
    InvariantTestProcedure,
    MemorySharonSurface,
    UnresolvedEpistemicProvider,
    UnresolvedMockCognitiveProvider,
)

from elle.domain.ancestry import ProvenanceTrace
from elle.domain.assessment import Assessment, AssessmentVerdict
from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.observation import DevelopmentalObservation, ObservationLog
from elle.domain.parcel import Parcel
from elle.domain.rule import Rule, filter_applicable_rules, is_scope_compatible
from elle.domain.scope import RuleScope
from elle.interfaces.epistemic import (
    EpistemicGroundingStatus,
    EpistemicInquiry,
)
from elle.interfaces.sharon import SharonHoldItem
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import (
    inspect_contradiction_history,
    measure_chronological_separation,
    measure_experiential_separation,
    measure_recurrence_and_frequency,
)
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


def test_event_and_parcel_immutability_and_frozen_dataclass_enforcement() -> None:
    t0 = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    event = Event.create(event_type="file_read", payload={"path": "src/app.py"}, timestamp=t0)

    with pytest.raises((FrozenInstanceError, AttributeError)):
        event.event_type = "file_write"  # type: ignore[misc]

    with pytest.raises((FrozenInstanceError, AttributeError)):
        event.payload = {"path": "mutated"}  # type: ignore[misc]

    parcel = Parcel.create(event=event)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        parcel.event = Event.create(event_type="other")  # type: ignore[misc]

    obs = DevelopmentalObservation(
        observation_id="obs-1",
        event_type="file_access",
        scope=RuleScope.project("project-alpha"),
        payload={"path": "src/app.py"},
        recorded_at=t0,
    )
    assessment = Assessment.create(
        concern_id="concern-sec",
        procedure_id="proc-1",
        verdict=AssessmentVerdict.SATISFIED,
        rationale="Read is allowed",
    )

    parcel_with_obs = parcel.add_observation(obs)
    assert len(parcel.observations) == 0
    assert len(parcel_with_obs.observations) == 1
    # Source preserves parcel identity when accumulating; accumulation must not
    # alter the base parcel's observations/assessments tuples.
    assert parcel_with_obs.parcel_id == parcel.parcel_id
    assert parcel_with_obs is not parcel

    parcel_with_assessment = parcel_with_obs.add_assessment(assessment)
    assert len(parcel_with_obs.assessments) == 0
    assert len(parcel_with_assessment.assessments) == 1
    assert parcel_with_assessment.observations[0].observation_id == "obs-1"
    root_trace = ProvenanceTrace.create_root(
        root_type="seed_observation",
        metadata={"seed": "init"},
    )
    trace_step_1 = root_trace.extend("concern_evaluation", metadata={"step": 1})
    trace_step_2 = trace_step_1.extend("fast_path_enactment", metadata={"step": 2})

    assert root_trace.verify_integrity() is True
    assert trace_step_1.verify_integrity() is True
    assert trace_step_2.verify_integrity() is True

    assert len(root_trace.nodes) == 1
    assert len(trace_step_1.nodes) == 2
    assert len(trace_step_2.nodes) == 3

    root_node = root_trace.nodes[0]
    assert trace_step_2.nodes[0] == root_node
    assert trace_step_2.nodes[1].parent_ids == (root_node.node_id,)
    assert trace_step_2.nodes[2].parent_ids == (trace_step_2.nodes[1].node_id,)

    assert trace_step_2.get_node(root_node.node_id) == root_node
    assert trace_step_2.get_node("non-existent") is None

    # Invalid lineage is rejected at construction: a self-parenting node
    # and a dangling root reference can never form a valid trace.
    with pytest.raises(ValueError, match="structurally valid"):
        ProvenanceTrace(
            trace_id="cycle",
            root_node_id="root",
            current_node_id="child",
            nodes=(
                root_node,
                type(root_node)(node_id="child", node_type="cycle", parent_ids=("child",)),
            ),
        )

    repo = InMemoryDevelopmentalHistoryStore()
    repo.append_provenance_trace(trace_step_2)
    stored_trace = repo.get_provenance_trace(trace_step_2.trace_id)
    assert stored_trace is not None
    assert stored_trace.trace_id == trace_step_2.trace_id
    stored_by_current = repo.get_provenance_trace(trace_step_2.current_node_id)
    assert stored_by_current is not None
    assert len(stored_by_current.nodes) == 3
    chain = repo.get_ancestry_chain(trace_step_2.nodes[2].node_id)
    assert len(chain) == 3
    assert chain[0].node_id == root_node.node_id


def test_frozen_domain_entities_freeze_nested_mappings_and_input_sequences() -> None:
    source_metadata = {"state": "original"}
    rule = Rule.create("Keep history", RuleScope.project("p"), metadata=source_metadata)
    source_metadata["state"] = "changed"
    assert rule.metadata["state"] == "original"
    with pytest.raises(TypeError):
        rule.metadata["state"] = "tampered"  # type: ignore[index]

    parcel_metadata = {"state": "original"}
    parcel = Parcel.create(Event.create("metadata"), metadata=parcel_metadata)
    parcel_metadata["state"] = "changed"
    assert parcel.metadata["state"] == "original"
    with pytest.raises(TypeError):
        parcel.metadata["state"] = "tampered"  # type: ignore[index]

    gossip_metadata = {"state": "original"}
    gossip = Gossip.create("immutability", metadata=gossip_metadata)
    gossip_metadata["state"] = "changed"
    assert gossip.metadata["state"] == "original"
    with pytest.raises(TypeError):
        gossip.metadata["state"] = "tampered"  # type: ignore[index]

    nested_rule = Rule.create(
        "Deep freeze", RuleScope.project("freeze"), metadata={"nested": {"x": [1, 2]}}
    )
    assert nested_rule.metadata["nested"]["x"] == (1, 2)
    with pytest.raises(TypeError):
        nested_rule.metadata["nested"]["y"] = 3  # type: ignore[index]

    nested_source = {"nested": {"value": 1}}
    deeply_immutable = Event.create("nested", payload=nested_source)
    nested_source["nested"]["value"] = 2
    assert deeply_immutable.payload["nested"]["value"] == 1
    with pytest.raises(TypeError):
        deeply_immutable.payload["nested"]["value"] = 2  # type: ignore[index]


def test_observation_log_rejects_duplicate_ids_and_does_not_silently_resequence() -> None:
    scope = RuleScope.project("observation-log")
    first = DevelopmentalObservation(
        observation_id="first", event_type="test", scope=scope, sequence_number=0
    )
    log = ObservationLog().append(first)
    with pytest.raises(ValueError, match="duplicate observation id"):
        log.append(first)
    out_of_order = DevelopmentalObservation(
        observation_id="second", event_type="test", scope=scope, sequence_number=5
    )
    with pytest.raises(ValueError, match="sequence_number must be 1"):
        log.append(out_of_order)


def test_long_provenance_chain_does_not_hit_recursion_limit() -> None:
    """Integrity checks must be iterative: a chain longer than the default
    recursion limit (1000) must validate instead of crashing."""
    trace = ProvenanceTrace.create_root("long_chain")
    for index in range(1005):
        trace = trace.extend("step", metadata={"index": index})
    assert len(trace.nodes) == 1006
    assert trace.verify_integrity() is True


def test_maturity_measurements_deterministic_behavior() -> None:
    t1 = datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(seconds=120)
    t3 = t1 + timedelta(seconds=300)

    events = [
        Event.create(event_type="op_a", timestamp=t1, event_id="evt-1"),
        Event.create(event_type="op_b", timestamp=t2, event_id="evt-2"),
        Event.create(event_type="op_c", timestamp=t3, event_id="evt-3"),
    ]

    chrono_sep = measure_chronological_separation(events)
    assert chrono_sep == 300.0
    assert measure_chronological_separation(t1, t3) == 300.0

    exp_sep = measure_experiential_separation(events)
    assert exp_sep == 2
    assert measure_experiential_separation(10, 25) == 15

    rec = measure_recurrence_and_frequency(events, total_span_events=10, total_span_seconds=600.0)
    assert rec.recurrence_count == 3
    assert rec.frequency == 3.0 / 10.0

    assessments = [
        Assessment.create("concern-1", "p1", "PASS", "good", confidence=1.0),
        Assessment.create("concern-1", "p2", "FAIL", "bad", confidence=1.0),
        Assessment.create("concern-1", "p3", "PASS", "good", confidence=0.8),
        Assessment.create("concern-2", "p4", "PASS", "good", confidence=1.0),
    ]
    contradiction = inspect_contradiction_history(assessments)
    assert contradiction.total_count == 4
    assert contradiction.supporting_count == 3
    assert contradiction.contradicting_count == 1
    assert contradiction.has_contradictions is True
    assert contradiction.contradiction_ratio == 0.25


def test_scope_isolation_project_persona_and_composite_filtering() -> None:
    proj_a = RuleScope.project("project-alpha")
    proj_b = RuleScope.project("project-beta")
    persona_1 = RuleScope.persona("persona-darren")
    persona_2 = RuleScope.persona("persona-guest")

    assert proj_a.is_isolated_from(proj_b) is True
    assert proj_a.is_isolated_from(persona_1) is True
    assert persona_1.is_isolated_from(persona_2) is True

    assert is_scope_compatible(persona_1, proj_a) is True
    assert is_scope_compatible(proj_a, proj_a) is True
    assert is_scope_compatible(proj_a, proj_b) is False
    assert is_scope_compatible(proj_a, persona_1) is False
    assert is_scope_compatible(persona_1, persona_1) is True
    assert is_scope_compatible(persona_1, persona_2) is False
    assert (
        is_scope_compatible(
            RuleScope.persona("persona-darren", namespace="other"),
            RuleScope.project("project-alpha", namespace="shared"),
        )
        is False
    )

    rule_proj_a = Rule.create(
        directive="Alpha build command",
        scope=RuleScope.project("project-alpha", namespace="shared"),
        rule_id="rule-proj-a",
    )
    rule_proj_b = Rule.create(
        directive="Beta deploy command",
        scope=RuleScope.project("project-beta", namespace="shared"),
        rule_id="rule-proj-b",
    )
    rule_persona = Rule.create(
        directive="Darren preference",
        scope=RuleScope.persona("persona-darren", namespace="shared"),
        rule_id="rule-pers-1",
    )

    all_rules = [rule_proj_a, rule_proj_b, rule_persona]

    # Rules keep exactly the scopes they were created with.
    assert rule_proj_a.scope == RuleScope.project("project-alpha", namespace="shared")
    assert rule_proj_b.scope == RuleScope.project("project-beta", namespace="shared")
    assert rule_persona.scope == RuleScope.persona("persona-darren", namespace="shared")
    assert (
        RuleScope.project("project-alpha", namespace="shared").is_isolated_from(
            RuleScope.project("project-beta", namespace="shared")
        )
        is True
    )
    assert (
        RuleScope.project("project-alpha", namespace="shared").is_isolated_from(
            RuleScope.persona("persona-darren", namespace="shared")
        )
        is True
    )
    assert (
        RuleScope.persona("persona-darren", namespace="shared").is_isolated_from(
            RuleScope.persona("persona-guest", namespace="shared")
        )
        is True
    )

    # Project rules only reach their own project in the shared namespace.
    assert (
        is_scope_compatible(
            rule_proj_a.scope, RuleScope.project("project-alpha", namespace="shared")
        )
        is True
    )
    assert (
        is_scope_compatible(
            rule_proj_a.scope, RuleScope.project("project-beta", namespace="shared")
        )
        is False
    )
    # Persona rules never contaminate persona operations of a different persona...
    assert (
        is_scope_compatible(
            rule_persona.scope, RuleScope.persona("persona-guest", namespace="shared")
        )
        is False
    )
    # ...but persona rules can inform project operations in the same namespace.
    assert (
        is_scope_compatible(
            rule_persona.scope, RuleScope.project("project-beta", namespace="shared")
        )
        is True
    )

    filtered_to_project = filter_applicable_rules(
        all_rules, RuleScope.project("project-alpha", namespace="shared")
    )
    assert [r.rule_id for r in filtered_to_project] == ["rule-proj-a", "rule-pers-1"]


def test_scope_inputs_fail_cleanly_and_non_scopes_are_fully_isolated() -> None:
    """A non-string scope_id must raise ValueError (not AttributeError), and
    a non-scope target is trivially isolated from / never accessible."""
    with pytest.raises(ValueError, match="non-empty strings"):
        RuleScope(level="project", scope_id=123)  # type: ignore[arg-type]
    proj = RuleScope.project("alpha")
    assert proj.is_isolated_from("not-a-scope") is True  # type: ignore[arg-type]
    assert proj.permits_access("not-a-scope") is False  # type: ignore[arg-type]


def test_verdict_classification_is_case_insensitive_for_enum_vocabulary() -> None:
    """The project's own verdict vocabulary must classify identically however
    it is cased: "SATISFIED" and "satisfied" both support a thesis, and
    "ATTENTION_REQUIRED" in any casing contradicts it."""
    upper = inspect_contradiction_history(
        [
            Assessment.create(concern_id="c", procedure_id="p", verdict="SATISFIED", rationale="r"),
            Assessment.create(
                concern_id="c", procedure_id="p", verdict="ATTENTION_REQUIRED", rationale="r"
            ),
        ]
    )
    lower = inspect_contradiction_history(
        [
            Assessment.create(concern_id="c", procedure_id="p", verdict="satisfied", rationale="r"),
            Assessment.create(
                concern_id="c", procedure_id="p", verdict="attention_required", rationale="r"
            ),
        ]
    )
    assert upper.supporting_count == lower.supporting_count == 1
    assert upper.contradicting_count == lower.contradicting_count == 1
    assert upper.contradiction_ratio == lower.contradiction_ratio == 0.5
    # Genuinely custom verdicts stay raw strings and classify by keyword.
    custom = Assessment.create(concern_id="c", procedure_id="p", verdict="PASS", rationale="r")
    assert custom.verdict == "PASS"


def test_contradiction_history_classifies_frozen_mapping_records() -> None:
    """Assessment records supplied as any Mapping — including frozen
    MappingProxyType records — must classify identically to plain dicts."""
    plain = inspect_contradiction_history(
        [{"verdict": "PASS"}, {"verdict": "FAIL"}, {"verdict": "UNRESOLVED"}]
    )
    frozen = inspect_contradiction_history(
        [
            MappingProxyType({"verdict": "PASS"}),
            MappingProxyType({"verdict": "FAIL"}),
            MappingProxyType({"verdict": "UNRESOLVED"}),
        ]
    )
    assert plain.supporting_count == frozen.supporting_count == 1
    assert plain.contradicting_count == frozen.contradicting_count == 1
    assert plain.neutral_count == frozen.neutral_count == 1
    assert plain.contradiction_ratio == frozen.contradiction_ratio == 1 / 3


def test_coordinator_rejects_procedures_returning_duplicate_assessment_ids() -> None:
    """Two procedures yielding the same assessment_id would silently vanish
    from the parcel while remaining in the returned tuple; the coordinator
    must fail loudly instead."""

    class FixedIdProcedure(DummyPassProcedure):
        def __init__(self, concern_id: str) -> None:
            super().__init__(concern_id)

        def evaluate(self, parcel: Parcel, **context: object) -> Assessment:
            return Assessment.create(
                concern_id=self.concern_id,
                procedure_id=self.procedure_id,
                verdict=AssessmentVerdict.SATISFIED,
                rationale="fixed id",
                assessment_id="asm-duplicate",
            )

    concern = Concern.create(name="Dup", dimension="safety", description="", concern_id="c-dup")
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[FixedIdProcedure("c-dup"), FixedIdProcedure("c-dup")],
    )
    with pytest.raises(ValueError, match="duplicate assessment_id"):
        coordinator.process_event_to_parcel(event=Event.create("dup"))


def test_provider_boundary_isolation_and_unresolved_state_preservation() -> None:
    store = InMemoryDevelopmentalHistoryStore()
    epistemic_provider = UnresolvedEpistemicProvider()
    sharon_surface = MemorySharonSurface()
    cognitive_provider = UnresolvedMockCognitiveProvider()

    inquiry = EpistemicInquiry(
        inquiry_id="inq-test-1",
        query="System complies with RFC-9999",
        context_markers=("project-alpha",),
    )
    evidence = epistemic_provider.query_grounding(inquiry)
    assert evidence.status == EpistemicGroundingStatus.PENDING
    assert evidence.confidence == 0.0
    assert evidence.provenance_markers.get("boundary") == "ERIE_UNRESOLVED"

    hold_item = SharonHoldItem(
        key="held-proposal-key",
        payload=MappingProxyType({"thesis": "Proposed refactoring pattern"}),
        hold_namespace="project-alpha",
    )
    assert sharon_surface.put_held_item(hold_item) is True
    retrieved_item = sharon_surface.get_held_item("held-proposal-key", namespace="project-alpha")
    assert retrieved_item is not None
    assert dict(retrieved_item.payload) == {"thesis": "Proposed refactoring pattern"}

    concern = Concern.create("SafetyConcern", "safety", "Safety invariant evaluation")
    proc = InvariantTestProcedure(concern.concern_id, AssessmentVerdict.SATISFIED)
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[proc],
        cognitive_provider=cognitive_provider,
    )

    event = Event.create(event_type="eval_candidate", payload={"action": "analyze"})
    progression = coordinator.run_progression_turn(
        event=event,
        scope=RuleScope.project("project-alpha"),
        thesis="Automate refactoring step",
        trigger_cognitive_judgment=True,
    )

    # The unresolved provider returned neither CONCLUDED nor REJECTED/REVISED:
    # the gossip must remain GRAY, no rule may form, and the judgment stays unresolved.
    assert progression.gossip.is_gray is True
    assert progression.gossip.state == GossipState.GRAY
    assert progression.rule is None
    assert progression.cognitive_response is not None
    assert progression.cognitive_response.raw_metadata.get("verdict") == "UNRESOLVED"
    assert len(cognitive_provider.calls) == 1

    store.append_event(progression.parcel.event)
    store.append_parcel(progression.parcel)
    store.record_gossip_transition(progression.gossip, note="Progression evaluated as GRAY")

    stored_gossip = store.get_latest_gossip(progression.gossip.gossip_id)
    assert stored_gossip is not None
    assert stored_gossip.is_gray is True
    assert len(store.get_events()) == 1
    assert len(store.get_parcels()) == 1
