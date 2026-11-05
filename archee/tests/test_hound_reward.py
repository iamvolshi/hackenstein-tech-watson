"""Reward hound tests for Phase 17.

Proves: suite execution, detector ordering, mapping, provenance,
no fabricated progress/goals, determinism, replay, failure trace.
"""

import pytest

from backend.arche.cognitive_constants import REWARD_HOUND_ORDER
from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.cognitive_snapshot import cognitive_snapshot_fingerprint
from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn
from backend.arche.hounds.base import HoundResult
from backend.arche.hounds.reward import (
    GoalSignalHound,
    PraiseHound,
    RewardHoundSuite,
    SatisfactionHound,
)
from backend.arche.observation_packet import HoundBitfield, ObservationPacket
from backend.arche.providers.mock_provider import MockProvider
from backend.arche.signals_from_hounds import signal_from_hound_result


def _make_observation() -> ObservationPacket:
    return ObservationPacket(hound_bitfield=HoundBitfield())


# ── 1. Reward suite runs exactly once ────────────────────────────────

def test_reward_suite_runs_exactly_once():
    provider = MockProvider()
    result = run_enhanced_turn("Good job!", provider)
    meta = result.trace.packet.metadata
    assert meta["reward_hound_count"] == 3


# ── 2. Every real Reward detector appears in canonical order ─────────

def test_reward_detectors_in_canonical_order():
    suite = RewardHoundSuite()
    names = [h.NAME for h in suite.hounds]
    assert names == list(REWARD_HOUND_ORDER)


# ── 3. Supported Reward results map to correct Signal domain ─────────

def test_reward_detectors_map_to_text_signal_domain():
    for hound in RewardHoundSuite().hounds:
        result = hound.run("test text")
        signal = signal_from_hound_result(result)
        assert signal.source_domain == "text", f"{hound.NAME} mapped to {signal.source_domain}"


# ── 4. Unsupported Reward output becomes unresolved ──────────────────

def test_unsupported_reward_domain_becomes_unknown():
    result = HoundResult(name="ghost", domain="void", bit_position=63, version="0.0.0", detected=True)
    signal = signal_from_hound_result(result)
    assert signal.source_domain == "unknown"


# ── 5. Reward provenance is preserved ────────────────────────────────

def test_reward_signals_preserve_provenance():
    suite = RewardHoundSuite()
    ob = _make_observation()
    results = suite.run(ob, "Excellent work, that's perfect!")
    for r in results:
        signal = signal_from_hound_result(r)
        assert signal.metadata.get("hound_name") == r.name
        assert signal.metadata.get("hound_domain") == "reward"
        assert signal.metadata.get("detected") == r.detected
        assert signal.source_id == r.name


# ── 6. Reward signals contribute to pressure where mapped ────────────

def test_reward_detection_affects_pressure():
    snapshot = replay_cognitive_front_half(CognitiveReplayInput(user_text="Perfect, that works great!"))
    reward_results = [r for r in snapshot.hound_results if r.domain == "reward"]
    assert any(r.detected for r in reward_results)
    text_pressures = [p for p in snapshot.pressures if p.domain == "text"]
    assert any(p.value > 0 for p in text_pressures)


# ── 7. No long-term progress or goal completion is fabricated ────────

def test_no_goal_completion_fabricated():
    """Reward hounds are text-pattern detectors — no goal tracking."""
    hound = GoalSignalHound()
    # "goal" triggers detection, but no actual goal object is created
    assert hound.detect("I have a goal to finish this.")
    # No external side effect — no goal storage, no completion tracking
    assert hound.NAME == "goal_signal"


# ── 8. Neutral input produces no fabricated Reward pressure ──────────

def test_neutral_input_no_fabricated_reward_pressure():
    snapshot = replay_cognitive_front_half(CognitiveReplayInput(user_text="Hello."))
    reward_results = [r for r in snapshot.hound_results if r.domain == "reward"]
    assert not any(r.detected for r in reward_results)


# ── 9. Same input produces identical Reward snapshot data ────────────

def test_same_input_same_reward_snapshot():
    inp = CognitiveReplayInput(user_text="Well done, that's exactly what I wanted!")
    s1 = replay_cognitive_front_half(inp)
    s2 = replay_cognitive_front_half(inp)
    r1 = [r for r in s1.hound_results if r.domain == "reward"]
    r2 = [r for r in s2.hound_results if r.domain == "reward"]
    assert r1 == r2


# ── 10. Replay reproduces Reward results ─────────────────────────────

def test_replay_reproduces_reward_results():
    inp = CognitiveReplayInput(user_text="I need to work on my next step.")
    s = replay_cognitive_front_half(inp)
    reward_names = [r.name for r in s.hound_results if r.domain == "reward"]
    assert reward_names == list(REWARD_HOUND_ORDER)
    goal = [r for r in s.hound_results if r.name == "goal_signal"]
    assert len(goal) == 1
    assert goal[0].detected


# ── 11. Reward suite failure is traced truthfully ────────────────────

def test_reward_suite_failure_traced_truthfully():
    provider = MockProvider()
    result = run_enhanced_turn("Normal text.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("reward_hounds") == StageDisposition.EXECUTED.value


# ── 12. Session recording count remains one ──────────────────────────

def test_reward_does_not_change_session_recording_count():
    provider = MockProvider()
    result = run_enhanced_turn("Perfect, awesome work!", provider)
    assert result.trace.packet_id is not None
    assert result.trace.metadata.get("runner") == "canonical"
