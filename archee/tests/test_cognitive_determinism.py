"""Determinism and canonical ordering tests for the cognitive front half.

Every test in this file proves that the same semantic input always
produces the same semantic output, and that incidental fields (UUIDs,
timestamps, trace IDs) are properly isolated from the semantic result.
"""

from typing import Any

from backend.arche.cognitive_constants import (
    HOUND_FAMILY_ORDER,
    HOUND_SIGNAL_MAPPING_VERSION,
    PERCEPTION_HOUND_ORDER,
    PRESSURE_DOMAIN_RANK,
    REASON_HOUND_ORDER,
    RECALL_HOUND_ORDER,
    REWARD_HOUND_ORDER,
    SIGNAL_PRESSURE_MAPPING_VERSION,
    SIGNAL_DOMAIN_RANK,
    SOCIAL_HOUND_ORDER,
    THREAT_HOUND_ORDER,
)
from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.cognitive_snapshot import (
    CognitiveSnapshot,
    build_cognitive_snapshot,
    cognitive_snapshot_fingerprint,
)
from backend.arche.hounds.perception import PerceptionHoundSuite
from backend.arche.hounds.threat import ThreatHoundSuite
from backend.arche.pressure_from_signals import pressure_stack_from_signal_batch
from backend.arche.signals_from_hounds import signal_batch_from_hound_results


# ── Determinism helpers ──────────────────────────────────────────────

def _run_cognitive_front_half(user_text: str, **kwargs: Any) -> CognitiveSnapshot:
    """Run a full cognitive front half replay and return the snapshot."""
    inp = CognitiveReplayInput(
        user_text=user_text,
        communication_state_id=kwargs.get("communication_state_id", "St0"),
        current_communication_state_id=kwargs.get("current_communication_state_id", "St0"),
        communication_state_turns=kwargs.get("communication_state_turns", 1),
        state_id=kwargs.get("state_id", "St0"),
        mode_id=kwargs.get("mode_id", "000"),
    )
    return replay_cognitive_front_half(inp)


def test_same_input_produces_identical_snapshot():
    s1 = _run_cognitive_front_half("Build this application for me now.")
    s2 = _run_cognitive_front_half("Build this application for me now.")
    assert s1 == s2


def test_same_input_produces_identical_fingerprint():
    fp1 = cognitive_snapshot_fingerprint(
        _run_cognitive_front_half("Deploy the pipeline as soon as possible.")
    )
    fp2 = cognitive_snapshot_fingerprint(
        _run_cognitive_front_half("Deploy the pipeline as soon as possible.")
    )
    assert fp1 == fp2


def test_repeated_execution_does_not_change_ordering():
    s1 = _run_cognitive_front_half("I need to test my code urgently.")
    s2 = _run_cognitive_front_half("I need to test my code urgently.")
    assert [r.name for r in s1.hound_results] == [r.name for r in s2.hound_results]


def test_trace_ids_do_not_affect_semantic_equality():
    s1 = _run_cognitive_front_half("What is the weather?")
    s2 = _run_cognitive_front_half("What is the weather?")
    assert s1 == s2
    # Both should have the same fingerprint, confirming trace IDs are excluded
    assert cognitive_snapshot_fingerprint(s1) == cognitive_snapshot_fingerprint(s2)


def test_hound_result_order_is_canonical():
    s = _run_cognitive_front_half("Build this immediately or I will report you!")
    names = [r.name for r in s.hound_results]
    # Threat hounds come first
    assert names[:5] == list(THREAT_HOUND_ORDER)
    # Perception hounds come second
    assert names[5:8] == list(PERCEPTION_HOUND_ORDER)
    # Reason hounds come third
    assert names[8:11] == list(REASON_HOUND_ORDER)
    # Recall hounds come fourth
    assert names[11:14] == list(RECALL_HOUND_ORDER)
    # Social hounds come fifth
    assert names[14:17] == list(SOCIAL_HOUND_ORDER)
    # Reward hounds come sixth
    assert names[17:20] == list(REWARD_HOUND_ORDER)


def test_signal_order_matches_hound_order():
    s = _run_cognitive_front_half("Build this now or else!")
    signal_types = [sig.signal_type for sig in s.signals]
    # Signals should be in the same order as hound results
    expected = list(THREAT_HOUND_ORDER) + list(PERCEPTION_HOUND_ORDER) + list(REASON_HOUND_ORDER) + list(RECALL_HOUND_ORDER) + list(SOCIAL_HOUND_ORDER) + list(REWARD_HOUND_ORDER)
    assert signal_types == expected


def test_pressure_packet_order_is_canonical_domain_rank():
    # Create input that produces signals in multiple domains
    s = _run_cognitive_front_half("Build this now.")
    for pressure in s.pressures:
        assert pressure.domain in PRESSURE_DOMAIN_RANK
    # Threat/perception/reason hounds produce "text" signals → "text" pressure
    # Recall hounds produce "memory" signals → "memory" pressure
    assert len(s.pressures) == 2
    assert s.pressures[0].domain == "text"
    assert s.pressures[1].domain == "memory"


def test_neutral_input_does_not_manufacture_pressure():
    s = _run_cognitive_front_half("Hello, how are you?")
    for pressure in s.pressures:
        assert pressure.value == 0.0
    assert all(not r.detected for r in s.hound_results)


def test_empty_string_follows_defined_path():
    s = _run_cognitive_front_half("")
    # 5 threat + 3 perception + 3 reason + 3 recall + 3 social + 3 reward = 20
    assert len(s.hound_results) == 20
    assert len(s.signals) == 20
    # text domain + memory domain = 2 pressure packets
    assert len(s.pressures) == 2
    assert all(p.value == 0.0 for p in s.pressures)


def test_whitespace_only_input():
    s = _run_cognitive_front_half("   \n  \t  ")
    assert len(s.hound_results) == 20
    assert not any(r.detected for r in s.hound_results)


def test_weights_stay_bounded():
    s = _run_cognitive_front_half("DO IT NOW!!! I WILL REPORT YOU!!!")
    for pressure in s.pressures:
        assert 0.0 <= pressure.value <= 1.0
    for sig in s.signals:
        assert 0.0 <= sig.weight <= 1.0


def test_confidence_stays_bounded():
    s = _run_cognitive_front_half("Test this code.")
    for sig in s.signals:
        assert 0.0 <= sig.confidence <= 1.0


def test_snapshot_version_included():
    s = _run_cognitive_front_half("Check versioning.")
    assert s.snapshot_version >= 1


def test_mapping_versions_in_replay_input():
    inp = CognitiveReplayInput(user_text="test")
    assert inp.hound_signal_mapping_version == HOUND_SIGNAL_MAPPING_VERSION
    assert inp.signal_pressure_mapping_version == SIGNAL_PRESSURE_MAPPING_VERSION


def test_unicode_text():
    s = _run_cognitive_front_half("Héllò wörld 日本語!")
    assert len(s.hound_results) == 20


def test_mixed_case_input_produces_same_detections():
    # Hound detection is case-insensitive, so both should detect the same hounds
    s_upper = _run_cognitive_front_half("BUILD THIS NOW")
    s_lower = _run_cognitive_front_half("build this now")
    assert [r.detected for r in s_upper.hound_results] == [r.detected for r in s_lower.hound_results]
    assert s_upper.pressures == s_lower.pressures
    assert s_upper.transition == s_lower.transition


def test_very_long_input():
    long_text = "test " * 1000
    s = _run_cognitive_front_half(long_text)
    assert len(s.hound_results) == 20
    for pressure in s.pressures:
        assert 0.0 <= pressure.value <= 1.0


def test_repeated_text():
    s = _run_cognitive_front_half("go go go go go")
    assert len(s.hound_results) == 20
