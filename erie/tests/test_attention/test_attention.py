"""Tests for the ERIE Attention Engine — context, selection, budget, co-evolution."""

from __future__ import annotations

import pytest

from erie.attention import (
    GAIN_WEIGHTS,
    AttentionTargetKind,
    InteractionState,
    allocate_budget,
    attention_targets,
    build_attention_context,
    canonical_attention_context_id,
    canonical_attention_target_id,
    run_attention_cycle,
)
from erie.attention.exceptions import AttentionCompositionError
from erie.chronos import (
    PLACEHOLDER,
    activate_world,
    create_world,
    discover_nouns,
    expand,
    materialize,
    sync_nouns,
)
from erie.chronos.materialization import MaterializationReason
from erie.chronos.relationships import (
    RelationshipType,
    discover_relationship,
)


def _world(content: str = "Then Alice manages the bakery. Acme Corporation runs the Enterprise Portal."):
    world = activate_world(create_world("acme"))
    return sync_nouns(world, discover_nouns(content))


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


def _frontier_world():
    """Alice works_for ________ (unresolved) + a pending expansion."""
    world = _world()
    alice_id = _object_id(world, "alice")
    world = discover_relationship(
        world,
        alice_id,
        PLACEHOLDER,
        RelationshipType.WORKS_FOR,
        ("personnel file: alice works for an employer",),
    )
    return world


class TestAttentionContext:
    def test_derived_from_world(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        assert context.world_id == world.world_id
        assert context.frontier_count == 1
        assert context.unresolved_relationships == 1
        assert context.unresolved_events == 0
        assert context.total_objects == world.summary.total_objects
        assert context.total_relationships == world.summary.total_relationships
        assert context.pending_expansions == 0

    def test_summary_first(self) -> None:
        from erie.chronos import derive_noun_registry

        world = _frontier_world()
        context = build_attention_context(world)
        assert context.summary is not None
        assert context.summary == derive_noun_registry(world).summary

    def test_requested_nouns_normalized(self) -> None:
        world = _frontier_world()
        context = build_attention_context(
            world, requested_nouns=("  Alice ", "BAKERY")
        )
        assert context.requested_nouns == ("alice", "bakery")

    def test_evolving_and_pending_counts(self) -> None:
        from erie.chronos import begin_evolution
        from erie.chronos.evolution import EvolutionReason

        world = _frontier_world()
        alice_id = _object_id(world, "alice")
        world = begin_evolution(world, alice_id, EvolutionReason.INVESTIGATION)
        context = build_attention_context(world)
        assert context.evolving_objects == 1

    def test_deterministic(self) -> None:
        world = _frontier_world()
        assert build_attention_context(world) == build_attention_context(world)

    def test_interaction_changes_identity(self) -> None:
        world = _frontier_world()
        neutral = build_attention_context(world)
        with_evidence = build_attention_context(
            world, interaction=InteractionState(evidence_arrival=True)
        )
        assert neutral.context_id != with_evidence.context_id

    def test_context_id_canonical(self) -> None:
        from erie.attention.attention import world_state_fingerprint

        world = _frontier_world()
        context = build_attention_context(world, objective="investigate hiring")
        assert context.context_id == canonical_attention_context_id(
            world_state_fingerprint(world),
            InteractionState().fingerprint(),
            "investigate hiring",
        )

    def test_rejects_none_world(self) -> None:
        with pytest.raises(AttentionCompositionError, match="None"):
            build_attention_context(None)  # type: ignore[arg-type]


class TestTargetSelection:
    def test_frontier_ranked_highest(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        targets = attention_targets(world, context)
        assert targets
        assert targets[0].kind == AttentionTargetKind.UNRESOLVED_RELATIONSHIP
        assert targets[0].priority == GAIN_WEIGHTS[
            AttentionTargetKind.UNRESOLVED_RELATIONSHIP
        ]

    def test_deterministic_order_and_ids(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        first = attention_targets(world, context)
        second = attention_targets(world, context)
        assert first == second
        for target in first:
            assert target.target_id == canonical_attention_target_id(
                context.context_id, target.kind, target.reference
            )

    def test_requested_noun_target(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world, requested_nouns=("acme corporation",))
        targets = attention_targets(world, context)
        kinds = {t.kind for t in targets}
        assert AttentionTargetKind.REQUESTED_NOUN in kinds
        requested = [t for t in targets if t.kind == AttentionTargetKind.REQUESTED_NOUN]
        assert requested[0].reference == _object_id(world, "acme corporation")

    def test_requested_noun_boosted_by_investigation_depth(self) -> None:
        world = _frontier_world()
        context = build_attention_context(
            world,
            requested_nouns=("acme corporation",),
            interaction=InteractionState(investigation_depth=2),
        )
        targets = attention_targets(world, context)
        requested = [t for t in targets if t.kind == AttentionTargetKind.REQUESTED_NOUN]
        assert requested[0].priority == (
            GAIN_WEIGHTS[AttentionTargetKind.REQUESTED_NOUN] + 1
        )

    def test_evidence_arrival_boosts_frontier(self) -> None:
        world = _frontier_world()
        context = build_attention_context(
            world, interaction=InteractionState(evidence_arrival=True)
        )
        targets = attention_targets(world, context)
        frontier = [
            t
            for t in targets
            if t.kind == AttentionTargetKind.UNRESOLVED_RELATIONSHIP
        ]
        assert frontier[0].priority == (
            GAIN_WEIGHTS[AttentionTargetKind.UNRESOLVED_RELATIONSHIP] + 2
        )

    def test_pending_expansion_target(self) -> None:
        from erie.chronos import process_expansion_queue

        world = _frontier_world()
        alice_id = _object_id(world, "alice")
        world = materialize(world, alice_id, MaterializationReason.DEMAND)
        world = expand(world, alice_id)
        context = build_attention_context(world)
        assert context.pending_expansions == 1
        targets = attention_targets(world, context)
        kinds = {t.kind for t in targets}
        assert AttentionTargetKind.PENDING_EXPANSION in kinds
        assert process_expansion_queue(world).expansion_requests == ()

    def test_no_targets_no_invention(self) -> None:
        world = _world()
        context = build_attention_context(world)
        assert attention_targets(world, context) == ()

    def test_every_target_references_real_knowledge(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world, requested_nouns=("acme corporation",))
        targets = attention_targets(world, context)
        relationship_ids = {r.relationship_id for r in world.relationships}
        object_ids = {o.object_id for o in world.objects}
        for target in targets:
            if target.kind in (
                AttentionTargetKind.UNRESOLVED_RELATIONSHIP,
                AttentionTargetKind.EVOLVING_RELATIONSHIP,
            ):
                assert target.reference in relationship_ids
            elif target.kind == AttentionTargetKind.PENDING_EXPANSION:
                assert any(
                    request.request_id == target.reference
                    for request in world.expansion_requests
                )
            else:
                assert target.reference in object_ids


class TestBudgetAllocation:
    def test_allocation_sums_to_budget(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        targets = attention_targets(world, context)
        decision = allocate_budget(context, targets, total=100)
        assert decision.budget.spent == 100
        assert decision.budget.remaining == 0

    def test_proportional_by_priority(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        targets = attention_targets(world, context)
        decision = allocate_budget(context, targets, total=100)
        shares = dict(decision.budget.allocation)
        # Highest priority target receives at least as much as any other.
        top = targets[0].target_id
        assert shares[top] >= max(share for target_id, share in decision.budget.allocation)

    def test_no_targets_no_spend(self) -> None:
        world = _world()
        context = build_attention_context(world)
        decision = allocate_budget(context, (), total=100)
        assert decision.budget.spent == 0
        assert decision.targets == ()
        assert decision.budget.remaining == 100

    def test_zero_budget(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        decision = allocate_budget(context, attention_targets(world, context), total=0)
        assert decision.budget.spent == 0

    def test_zero_priority_all_targets_no_crash(self) -> None:
        # An allocation input where every target has priority 0 must not crash;
        # no spend happens (mirrors the no-targets and zero-budget cases).
        from erie.attention.models import AttentionTarget, AttentionTargetKind

        world = _frontier_world()
        context = build_attention_context(world)
        targets = (
            AttentionTarget(
                target_id="t_zero",
                kind=AttentionTargetKind.EVOLVING_OBJECT,
                reference="x",
                priority=0,
            ),
        )
        decision = allocate_budget(context, targets, total=100)
        assert decision.budget.spent == 0
        assert decision.budget.remaining == 100

    def test_negative_budget_rejected(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        with pytest.raises(AttentionCompositionError, match=">= 0"):
            allocate_budget(context, attention_targets(world, context), total=-1)

    def test_deterministic(self) -> None:
        world = _frontier_world()
        context = build_attention_context(world)
        targets = attention_targets(world, context)
        assert allocate_budget(context, targets, total=100) == allocate_budget(
            context, targets, total=100
        )


class TestAttentionCycle:
    def test_deterministic_cycle(self) -> None:
        world = _frontier_world()
        assert run_attention_cycle(world) == run_attention_cycle(world)

    def test_cycle_order(self) -> None:
        world = _frontier_world()
        decision = run_attention_cycle(world, budget=100)
        assert decision.context_id.startswith("attention_")
        assert decision.world_id == world.world_id
        assert decision.targets
        assert decision.total_priority > 0
        # Reasoning order: frontier first.
        assert decision.targets[0].kind == AttentionTargetKind.UNRESOLVED_RELATIONSHIP

    def test_coevolution(self) -> None:
        from erie.chronos import (
            canonical_proposal_id,
            frontier_processor,
            run_processor,
        )
        from erie.chronos.models import FrontierProposal

        world = _frontier_world()
        acme_id = _object_id(world, "acme corporation")
        relationship_id = world.relationships[0].relationship_id

        # Cycle 1: attention lands on the unresolved relationship.
        first = run_attention_cycle(world)
        assert first.targets[0].kind == AttentionTargetKind.UNRESOLVED_RELATIONSHIP

        # The reasoning cycle resolves it through Chronos (frontier processor).
        proposal = FrontierProposal(
            proposal_id=canonical_proposal_id(
                relationship_id, acme_id, "employment records v4"
            ),
            relationship_id=relationship_id,
            resolved_object_id=acme_id,
            evidence_reference="employment records v4",
        )
        world = run_processor(world, frontier_processor([proposal]))

        # Cycle 2: the frontier shrank — attention follows Chronos.
        second = run_attention_cycle(world)
        assert second.context_id != first.context_id
        frontier_targets = [
            t
            for t in second.targets
            if t.kind in (
                AttentionTargetKind.UNRESOLVED_RELATIONSHIP,
                AttentionTargetKind.UNRESOLVED_EVENT,
            )
        ]
        assert frontier_targets == []

    def test_budget_follows_selection(self) -> None:
        world = _frontier_world()
        decision = run_attention_cycle(world, budget=50)
        assert decision.budget.spent == 50
        assert len(decision.budget.allocation) == len(decision.targets)

    def test_summary_never_ignored(self) -> None:
        world = _frontier_world()
        run_attention_cycle(world)
        # The decision is grounded in the ledger summary via the context.
        context = build_attention_context(world)
        assert context.summary is not None
        assert context.summary.total_nouns == world.summary.total_objects


class TestInteractionState:
    def test_defaults_neutral(self) -> None:
        state = InteractionState()
        assert state.response_latency_ms == 0
        assert not state.evidence_arrival
        assert state.fingerprint()

    def test_negative_fields_rejected(self) -> None:
        with pytest.raises(ValueError, match=">= 0"):
            InteractionState(response_latency_ms=-1)

    def test_fingerprint_deterministic(self) -> None:
        assert InteractionState(evidence_arrival=True).fingerprint() == (
            InteractionState(evidence_arrival=True).fingerprint()
        )
        assert InteractionState().fingerprint() != InteractionState(
            evidence_arrival=True
        ).fingerprint()


class TestExports:
    def test_package_exports(self) -> None:
        import erie.attention as attention_pkg

        for name in (
            "AttentionContext",
            "AttentionDecision",
            "AttentionTarget",
            "AttentionTargetKind",
            "CognitiveBudget",
            "InteractionState",
            "GAIN_WEIGHTS",
            "build_attention_context",
            "attention_targets",
            "allocate_budget",
            "run_attention_cycle",
            "canonical_attention_context_id",
            "canonical_attention_target_id",
            "is_attention_context_id",
            "is_attention_target_id",
            "AttentionError",
            "AttentionIdentityError",
            "AttentionCompositionError",
        ):
            assert hasattr(attention_pkg, name), name
