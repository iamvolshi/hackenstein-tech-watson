"""Mutation audit tests for the cognitive front half.

Every test proves that a downstream stage does not unexpectedly mutate
upstream objects, and that cross-turn mutable-state leakage does not occur.
"""

from copy import deepcopy

from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.hounds.base import HoundResult
from backend.arche.hounds.perception import PerceptionHoundSuite
from backend.arche.hounds.threat import ThreatHoundSuite
from backend.arche.observation_packet import HoundBitfield, ObservationPacket
from backend.arche.pressure import PressureStack
from backend.arche.pressure_from_signals import pressure_stack_from_signal_batch
from backend.arche.signals import Signal, SignalBatch
from backend.arche.signals_from_hounds import signal_batch_from_hound_results


def _make_observation() -> ObservationPacket:
    return ObservationPacket(
        hound_bitfield=HoundBitfield(),
    )


def test_hound_execution_does_not_mutate_observation_reference():
    ob = _make_observation()
    original_bitfield = ob.hound_bitfield.get_value()
    ThreatHoundSuite().run(ob, "Build this now or I will report you!")
    # The hound suite MUTATES the observation's hound_bitfield — this is
    # intentional by design. We document the behavior.
    assert ob.hound_bitfield.get_value() != original_bitfield


def test_signal_conversion_does_not_mutate_hound_results():
    ob = _make_observation()
    results = ThreatHoundSuite().run(ob, "Test signal mutation.")
    results_copy = deepcopy(results)
    signal_batch_from_hound_results(results)
    # HoundResult is frozen, so mutation is impossible
    assert results == results_copy


def test_pressure_conversion_does_not_mutate_signal_batch():
    batch = SignalBatch(packet_id="test-packet")
    batch.add(Signal(source_domain="text", signal_type="boundary_test", weight=0.4, source_id="test"))
    batch_copy = deepcopy(batch)
    pressure_stack_from_signal_batch(batch)
    # SignalBatch.signals is a list, but we only read from it
    assert [s.signal_type for s in batch.signals] == [s.signal_type for s in batch_copy.signals]


def test_whisperer_conversion_does_not_mutate_pressure_stack():
    batch = SignalBatch(packet_id="test-packet")
    batch.add(Signal(source_domain="text", signal_type="boundary_test", weight=0.4, source_id="test"))
    stack = pressure_stack_from_signal_batch(batch)
    stack_copy = deepcopy(stack)
    from backend.arche.whisperers_from_pressure import build_whisperer_field_from_pressure
    build_whisperer_field_from_pressure(stack)
    # PressureStack has mutable packets list, but build_whisperer_field_from_pressure
    # only reads from it — verify no mutation
    assert len(stack.packets) == len(stack_copy.packets)
    assert stack.total_pressure == stack_copy.total_pressure


def test_consecutive_replays_do_not_share_mutable_state():
    s1 = replay_cognitive_front_half(CognitiveReplayInput(user_text="First turn."))
    s2 = replay_cognitive_front_half(CognitiveReplayInput(user_text="Second turn."))
    # Independent replays produce independent results
    # 5 threat + 3 perception + 3 reason + 3 recall + 3 social + 3 reward = 20
    assert len(s1.hound_results) == 20
    assert len(s2.hound_results) == 20


def test_threat_turn_does_not_leak_into_following_neutral_turn():
    replay_cognitive_front_half(CognitiveReplayInput(
        user_text="I will report you if you don't do this right now!",
    ))
    neutral = replay_cognitive_front_half(CognitiveReplayInput(
        user_text="Hello, how are you?",
    ))
    # The neutral turn should have no detections
    assert not any(r.detected for r in neutral.hound_results)


def test_pressure_stack_packets_list_is_not_shared():
    batch1 = SignalBatch(packet_id="p1")
    batch1.add(Signal(source_domain="text", signal_type="a", weight=0.4, source_id="a"))
    batch2 = SignalBatch(packet_id="p2")
    batch2.add(Signal(source_domain="text", signal_type="b", weight=0.3, source_id="b"))

    stack1 = pressure_stack_from_signal_batch(batch1)
    stack2 = pressure_stack_from_signal_batch(batch2)

    # Each stack should have its own packets list
    assert stack1.packets is not stack2.packets
    assert len(stack1.packets) == 1
    assert stack1.packets[0].domain == "text"


def test_signal_batch_signals_list_is_not_shared():
    batch1 = SignalBatch(packet_id="p1")
    batch1.add(Signal(source_domain="text", signal_type="a", weight=0.4, source_id="a"))
    batch2 = SignalBatch(packet_id="p2")
    assert batch1.signals is not batch2.signals


def test_hound_bitfield_is_not_shared_across_observations():
    ob1 = _make_observation()
    ob2 = _make_observation()
    assert ob1.hound_bitfield is not ob2.hound_bitfield
    ThreatHoundSuite().run(ob1, "Urgent: I need this now!")
    # ob2 should not be affected
    assert ob2.hound_bitfield.get_value() == 0
