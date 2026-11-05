"""OCME-005: the maturity-pressure scheduling seam, proven end-to-end.

Policies decide *whether* cognition runs this turn from the measured
signal profile; the strategy still owns what the response means, and the
terminal-state / no-provider guards still hold. The constructor default
is manual-only: with no policy wired, scheduling never fires.
"""

from __future__ import annotations

import asyncio

import pytest
from conftest import DummyPassProcedure, MockCognitiveProvider

from elle.domain.concern import Concern
from elle.domain.event import Event
from elle.domain.gossip import GossipState
from elle.domain.scope import RuleScope
from elle.interfaces.cognitive import CognitiveResponse
from elle.learning.slow_path import SlowPathCoordinator
from elle.maturity.signals import DevelopmentalSignalProfile


class AlwaysPolicy:
    """Test policy: every measured profile warrants judgment."""

    def __init__(self) -> None:
        self.profiles: list[DevelopmentalSignalProfile] = []

    def should_schedule_judgment(self, profile: DevelopmentalSignalProfile) -> bool:
        self.profiles.append(profile)
        return True


class NeverPolicy:
    """Test policy: pressure never warrants judgment."""

    def __init__(self) -> None:
        self.calls = 0

    def should_schedule_judgment(self, profile: DevelopmentalSignalProfile) -> bool:
        self.calls += 1
        return False


def _coordinator(policy: object) -> tuple[SlowPathCoordinator, MockCognitiveProvider]:
    provider = MockCognitiveProvider(target_verdict="CONCLUDED", rationale="scheduled")
    concern = Concern.create(name="Sched", dimension="safety", description="", concern_id="c-sched")
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[DummyPassProcedure("c-sched")],
        cognitive_provider=provider,
        maturity_policy=policy,  # type: ignore[arg-type]
    )
    return coordinator, provider


def _turn_kwargs() -> dict:
    return {
        "event": Event.create("sched-event"),
        "scope": RuleScope.project("sched-project"),
        "thesis": "Scheduling thesis",
    }


def test_constructor_default_is_manual_only() -> None:
    """maturity_policy=None + schedule_judgment=True never fires (OCME-005
    acceptance #2: the default reproduces today's behavior byte-for-byte)."""
    coordinator, provider = _coordinator(policy=None)
    result = coordinator.run_progression_turn(schedule_judgment=True, **_turn_kwargs())
    assert provider.calls == []
    assert result.gossip.state is GossipState.GRAY
    assert result.rule is None
    assert result.cognitive_response is None


def test_always_policy_schedules_judgment_end_to_end() -> None:
    """A policy saying 'yes' routes a real turn into judgment, and the
    policy received the turn's actual signal profile (delegation proof)."""
    policy = AlwaysPolicy()
    coordinator, provider = _coordinator(policy)
    result = coordinator.run_progression_turn(schedule_judgment=True, **_turn_kwargs())

    assert len(provider.calls) == 1
    assert result.gossip.state is GossipState.RESOLVED
    assert result.rule is not None
    assert policy.profiles[0] is result.signal_profile


def test_never_policy_does_not_schedule() -> None:
    policy = NeverPolicy()
    coordinator, provider = _coordinator(policy)
    result = coordinator.run_progression_turn(schedule_judgment=True, **_turn_kwargs())

    assert policy.calls == 1
    assert provider.calls == []
    assert result.gossip.state is GossipState.GRAY
    assert result.rule is None


def test_schedule_flag_gates_the_policy() -> None:
    """schedule_judgment=False (the default) leaves even an always-yes
    policy unconsulted: automatic scheduling is strictly opt-in."""
    policy = AlwaysPolicy()
    coordinator, provider = _coordinator(policy)
    result = coordinator.run_progression_turn(**_turn_kwargs())

    assert policy.profiles == []
    assert provider.calls == []
    assert result.gossip.state is GossipState.GRAY


def test_manual_trigger_ignores_policy_absence() -> None:
    """trigger_cognitive_judgment=True keeps working with no policy wired."""
    coordinator, provider = _coordinator(policy=None)
    result = coordinator.run_progression_turn(trigger_cognitive_judgment=True, **_turn_kwargs())
    assert len(provider.calls) == 1
    assert result.gossip.state is GossipState.RESOLVED


def test_scheduled_judgment_rejects_async_provider_on_sync_path() -> None:
    """A policy-scheduled judgment hits the same async-provider guard as a
    manual one."""

    class AsyncProvider:
        def provider_id(self) -> str:
            return "async-sched"

        async def complete(self, request: object) -> CognitiveResponse:
            raise AssertionError("must not be called")

    concern = Concern.create(name="Sched", dimension="safety", description="", concern_id="c-sched")
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[DummyPassProcedure("c-sched")],
        cognitive_provider=AsyncProvider(),  # type: ignore[arg-type]
        maturity_policy=AlwaysPolicy(),
    )
    with pytest.raises(TypeError, match="run_progression_turn_async"):
        coordinator.run_progression_turn(schedule_judgment=True, **_turn_kwargs())


def test_async_turn_honors_scheduled_judgment() -> None:
    """The async entry point routes policy-scheduled judgment identically."""

    class AsyncProvider:
        def __init__(self) -> None:
            self.calls = 0

        def provider_id(self) -> str:
            return "async-sched"

        async def complete(self, request: object) -> CognitiveResponse:
            self.calls += 1
            return CognitiveResponse(content="CONCLUDED", finish_reason="stop")

    provider = AsyncProvider()
    concern = Concern.create(name="Sched", dimension="safety", description="", concern_id="c-sched")
    coordinator = SlowPathCoordinator(
        concerns=[concern],
        procedures=[DummyPassProcedure("c-sched")],
        cognitive_provider=provider,  # type: ignore[arg-type]
        maturity_policy=AlwaysPolicy(),
    )
    result = asyncio.run(
        coordinator.run_progression_turn_async(schedule_judgment=True, **_turn_kwargs())
    )
    assert provider.calls == 1
    assert result.gossip.state is GossipState.RESOLVED
    assert result.rule is not None
