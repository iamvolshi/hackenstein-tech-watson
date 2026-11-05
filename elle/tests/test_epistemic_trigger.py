"""OCME-008 acceptance: trigger seam decides attention, builds no inquiry."""

from __future__ import annotations

import asyncio

from elle.domain.event import Event
from elle.domain.gossip import Gossip
from elle.domain.scope import RuleScope
from elle.interfaces.epistemic import EpistemicInquiry
from elle.learning.epistemic_trigger import EpistemicTriggerPolicy
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import DevelopmentalSignalProfile


class _Always:
    def should_query_grounding(self, gossip: Gossip, profile: DevelopmentalSignalProfile) -> bool:
        return True


class _Never:
    def should_query_grounding(self, gossip: Gossip, profile: DevelopmentalSignalProfile) -> bool:
        return False


def _turn(coordinator: SlowPathCoordinator, **kwargs) -> object:
    scope = RuleScope.project("proj-trigger")
    event = Event.create("metric_seen", payload={"v": 1})
    return coordinator.run_progression_turn(
        event=event, scope=scope, thesis="metrics should stabilize", **kwargs
    )


def test_default_never_asks() -> None:
    result = _turn(SlowPathCoordinator(), schedule_epistemic_grounding=True)  # type: ignore[arg-type]
    assert result.epistemic_inquiry_requested is False  # type: ignore[attr-defined]
    assert result.epistemic_inquiry_token is None  # type: ignore[attr-defined]
    node_types = [n.node_type for n in result.provenance_trace.nodes]  # type: ignore[attr-defined]
    assert "epistemic_inquiry_requested" not in node_types


def test_yes_policy_records_node_and_opaque_token() -> None:
    coordinator = SlowPathCoordinator(epistemic_trigger_policy=_Always())  # type: ignore[arg-type]
    result = _turn(coordinator, schedule_epistemic_grounding=True)  # type: ignore[arg-type]
    assert result.epistemic_inquiry_requested is True  # type: ignore[attr-defined]
    assert isinstance(result.epistemic_inquiry_token, str)  # type: ignore[attr-defined]
    node_types = [n.node_type for n in result.provenance_trace.nodes]  # type: ignore[attr-defined]
    assert "epistemic_inquiry_requested" in node_types


def test_no_policy_records_neither() -> None:
    coordinator = SlowPathCoordinator(epistemic_trigger_policy=_Never())  # type: ignore[arg-type]
    result = _turn(coordinator, schedule_epistemic_grounding=True)  # type: ignore[arg-type]
    assert result.epistemic_inquiry_requested is False  # type: ignore[attr-defined]
    assert result.epistemic_inquiry_token is None  # type: ignore[attr-defined]


def test_manual_request_needs_no_policy_or_provider() -> None:
    result = _turn(SlowPathCoordinator(), request_epistemic_grounding=True)  # type: ignore[arg-type]
    assert result.epistemic_inquiry_requested is True  # type: ignore[attr-defined]
    assert result.cognitive_response is None  # type: ignore[attr-defined]
    assert result.rule is None  # type: ignore[attr-defined]


def test_trigger_builds_no_inquiry_and_protocol_is_structural() -> None:
    assert isinstance(_Always(), EpistemicTriggerPolicy)
    # The seam must not resolve the question-representation GRAY: no turn
    # result may carry a constructed inquiry.
    coordinator = SlowPathCoordinator(epistemic_trigger_policy=_Always())  # type: ignore[arg-type]
    result = _turn(coordinator, schedule_epistemic_grounding=True)  # type: ignore[arg-type]
    assert not any(
        isinstance(v, EpistemicInquiry)
        for v in vars(result).values()  # type: ignore[arg-type]
    )


def test_async_turn_honors_trigger() -> None:
    coordinator = SlowPathCoordinator(epistemic_trigger_policy=_Always())  # type: ignore[arg-type]
    scope = RuleScope.project("proj-trigger")
    event = Event.create("metric_seen", payload={"v": 1})
    result = asyncio.run(
        coordinator.run_progression_turn_async(
            event=event,
            scope=scope,
            thesis="metrics should stabilize",
            schedule_epistemic_grounding=True,
        )
    )
    assert result.epistemic_inquiry_requested is True
    assert isinstance(result.epistemic_inquiry_token, str)
