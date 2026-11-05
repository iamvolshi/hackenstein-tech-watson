"""Pluggability of the judgment seam, proven end-to-end.

A custom strategy (``SuspendStrategy`` in conftest) maps responses to
SUSPENDED - a real GossipState the default keyword ladder cannot produce - so
default-vs-custom divergence over identical inputs proves the seam routes
policy, not just types. The two-turn lifecycle test pins store-recorded
append-only gossip history per policy.
"""

from __future__ import annotations

import pytest
from conftest import (
    MockCognitiveProvider,
    SuspendStrategy,
    make_seam_coordinator,
    run_two_turn_lifecycle,
)

from elle.domain.event import Event
from elle.domain.gossip import Gossip, GossipState
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import CognitiveRole
from elle.learning.judgment_strategy import JudgmentStrategy
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import DevelopmentalSignalProfile
from elle.persistence.boundary import InMemoryDevelopmentalHistoryStore


def test_judgment_prompt_bytes_are_pinned() -> None:
    """Pins the exact CognitiveRequest rendered for a known input.

    OCME-004 pre-split step: this snapshot is taken against the current
    inline prompt assembly so the upcoming extraction cannot drift the
    bytes a real provider would see.
    """
    provider = MockCognitiveProvider(target_verdict="GRAY", rationale="pin")
    coordinator = SlowPathCoordinator(cognitive_provider=provider)
    gossip = Gossip.create("Pinned thesis", gossip_id="gsp-pin")
    profile = DevelopmentalSignalProfile.compute()
    scope = RuleScope.project("pin-project")

    coordinator.perform_cognitive_judgment(gossip=gossip, signal_profile=profile, scope=scope)

    assert len(provider.calls) == 1
    request = provider.calls[0]
    assert request.temperature == 0.0
    assert request.max_tokens is None
    assert request.stop_sequences == ()
    assert request.extra_parameters == {
        "gossip_id": "gsp-pin",
        "scope": {"level": "project", "scope_id": "pin-project", "namespace": "default"},
    }
    assert len(request.messages) == 2
    assert request.messages[0].role is CognitiveRole.SYSTEM
    assert request.messages[0].content == (
        "You are the cognitive judgment engine for ELLE slow learning. "
        "Analyze developmental gossip, signal profiles, and observations to reach a judgment: "
        "CONCLUDED (form definitive rule), REJECTED (thesis dismissed), "
        "or GRAY (remain under developmental observation)."
    )
    assert request.messages[1].role is CognitiveRole.USER
    assert request.messages[1].content == (
        "Gossip Thesis: Pinned thesis\n"
        "Current State: GRAY\n"
        "Observation Count: 0\n"
        "Contradiction Ratio: 0.0\n"
        "Stability Ratio: 1.0\n"
        "Scope Level: project (namespace=default, scope_id=pin-project)\n"
        "Directive Goal: Synthesize validated rule if warranted"
    )


def test_custom_strategy_reroutes_state_the_ladder_cannot_reach() -> None:
    """Same surface inputs: default strategy -> GRAY, custom -> SUSPENDED + delegation proof."""
    default_result = make_seam_coordinator(None, "X_SUSPEND").run_progression_turn(
        event=Event.create("e-default"),
        scope=RuleScope.project("project-seam"),
        thesis="Agent runbooks should grow safety thresholds.",
        trigger_cognitive_judgment=True,
    )
    assert default_result.gossip.state is GossipState.GRAY
    assert default_result.rule is None

    custom = SuspendStrategy()
    custom_result = make_seam_coordinator(custom, "X_SUSPEND").run_progression_turn(
        event=Event.create("e-custom"),
        scope=RuleScope.project("project-seam"),
        thesis="Agent runbooks should grow safety thresholds.",
        trigger_cognitive_judgment=True,
    )

    assert custom_result.gossip.state is GossipState.SUSPENDED
    assert default_result.gossip.state is not custom_result.gossip.state
    assert custom_result.rule is None  # SuspendStrategy sets form_rule=False

    # Prove delegation: the coordinator dispatched the provider's actual
    # response through the injected strategy.
    assert custom.dispatched == [custom_result.cognitive_response]

    # The default contract on this same response is untouched.
    assert JudgmentStrategy().judge(custom_result.cognitive_response).form_rule is False


def test_constructor_default_uses_standard_ladder() -> None:
    """strategy=None and strategy=JudgmentStrategy() decide identically."""
    scope = RuleScope.project("project-seam")

    explicit_coord = make_seam_coordinator(JudgmentStrategy(), "CONCLUDED")
    none_coord = make_seam_coordinator(None, "CONCLUDED")

    r_explicit = explicit_coord.run_progression_turn(
        event=Event.create("e-xp"), scope=scope, thesis="t", trigger_cognitive_judgment=True
    )
    r_none = none_coord.run_progression_turn(
        event=Event.create("e-nn"), scope=scope, thesis="t", trigger_cognitive_judgment=True
    )
    assert r_explicit.gossip.state is r_none.gossip.state is GossipState.RESOLVED
    assert r_explicit.rule is not None and r_none.rule is not None
    assert r_explicit.rule.confidence == r_none.rule.confidence


@pytest.mark.parametrize(
    ("strategy", "verdict", "final_state", "second_action", "rule_formed"),
    [
        (lambda: None, "CONCLUDED", GossipState.RESOLVED, "CONCLUDED", True),
        (SuspendStrategy, "X_SUSPEND", GossipState.SUSPENDED, "SUSPENDED", False),
    ],
)
def test_two_turn_history_respects_each_policy(
    strategy, verdict, final_state, second_action, rule_formed
) -> None:
    store = InMemoryDevelopmentalHistoryStore()
    result1, result2 = run_two_turn_lifecycle(strategy(), verdict, store)

    # Turn 1 is policy-independent: gray default without judgment.
    assert result1.gossip.state is GossipState.GRAY
    assert result1.rule is None

    # Turn 2 lands on the strategy-mandated state.
    assert result2.gossip.state is final_state
    assert (result2.rule is not None) is rule_formed

    # Store-recorded append-only history respects the policy end-to-end.
    history = store.get_gossip_history(result1.gossip.gossip_id)
    assert len(history) == 2
    assert history[0].state is GossipState.GRAY
    assert history[1].state is final_state
    assert all(g.id == result1.gossip.gossip_id for g in history)

    latest = store.get_latest_gossip(result1.gossip.gossip_id)
    assert latest is result2.gossip
    assert latest.state is final_state

    # The provenance action label records the policy's own decision.
    resolution_nodes = [
        node for node in result2.provenance_trace.nodes if node.node_type == "cognitive_resolution"
    ]
    assert len(resolution_nodes) == 1
    assert resolution_nodes[0].metadata["action"] == second_action
