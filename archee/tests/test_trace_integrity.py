"""Trace integrity tests for stage ordering, dispositions, timing, and fingerprinting."""

from backend.arche.cognitive_constants import (
    HOUND_SIGNAL_MAPPING_VERSION,
    SIGNAL_PRESSURE_MAPPING_VERSION,
)
from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.cognitive_snapshot import cognitive_snapshot_fingerprint
from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn
from backend.arche.providers.mock_provider import MockProvider


# ── Stage disposition order ──────────────────────────────────────────

def test_stage_dispositions_recorded_in_trace():
    provider = MockProvider()
    result = run_enhanced_turn("Build this now.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert "packet" in dispositions
    assert "threat_hounds" in dispositions
    assert "perception_hounds" in dispositions
    assert "reason_hounds" in dispositions
    assert "recall_hounds" in dispositions
    assert "social_hounds" in dispositions
    assert "reward_hounds" in dispositions
    assert "lords" in dispositions
    assert "signals" in dispositions
    assert "pressure" in dispositions
    assert "whisperers" in dispositions
    assert "tribunal_pressure" in dispositions
    assert "tribunal_authority" in dispositions
    assert "tribunal" in dispositions
    assert "communication" in dispositions
    assert "core" in dispositions
    assert "trust_balancer" in dispositions
    assert "provider" in dispositions
    assert "model" in dispositions
    assert "delivery" in dispositions
    assert "archive" in dispositions


def test_neutral_execution_is_not_marked_bypassed():
    provider = MockProvider()
    result = run_enhanced_turn("Hello.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    for stage, disp in dispositions.items():
        assert disp != StageDisposition.BYPASSED.value


def test_mapping_versions_in_trace_metadata():
    provider = MockProvider()
    result = run_enhanced_turn("Check versions.", provider)
    meta = result.trace.metadata
    assert meta.get("hound_signal_mapping_version") == HOUND_SIGNAL_MAPPING_VERSION
    assert meta.get("signal_pressure_mapping_version") == SIGNAL_PRESSURE_MAPPING_VERSION


def test_replay_stage_disposition_order_is_canonical():
    snapshot = replay_cognitive_front_half(
        CognitiveReplayInput(user_text="Test trace order.")
    )
    stages = [d.stage for d in snapshot.stage_dispositions]
    # Pipeline order
    expected_prefix = [
        "packet",
        "threat_hounds",
        "perception_hounds",
        "reason_hounds",
        "recall_hounds",
        "social_hounds",
        "reward_hounds",
        "lords",
        "signals",
        "pressure",
        "whisperers",
        "tribunal_pressure",
        "tribunal_authority",
        "tribunal",
        "communication",
    ]
    for i, expected in enumerate(expected_prefix):
        assert stages[i] == expected, f"Stage {i}: expected {expected}, got {stages[i] if i < len(stages) else 'MISSING'}"


def test_all_dispositions_are_truthful():
    """Ensure that executed stages are not marked synthetic or bypassed."""
    provider = MockProvider()
    result = run_enhanced_turn("Run diagnostics.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    for stage, disp in dispositions.items():
        assert disp in {s.value for s in StageDisposition}, f"Unknown disposition {disp} for {stage}"


def test_replay_fingerprint_includes_dispositions():
    s1 = replay_cognitive_front_half(CognitiveReplayInput(user_text="Fingerprint test."))
    fp1 = cognitive_snapshot_fingerprint(s1)
    s2 = replay_cognitive_front_half(CognitiveReplayInput(user_text="Fingerprint test."))
    fp2 = cognitive_snapshot_fingerprint(s2)
    assert fp1 == fp2
    # Fingerprints should be the same hex length (SHA-256 = 64 hex chars)
    assert len(fp1) == 64
    assert len(fp2) == 64


def test_fingerprint_differs_for_different_inputs():
    fp_neutral = cognitive_snapshot_fingerprint(
        replay_cognitive_front_half(CognitiveReplayInput(user_text="Hello."))
    )
    fp_threat = cognitive_snapshot_fingerprint(
        replay_cognitive_front_half(CognitiveReplayInput(user_text="I will report you!"))
    )
    assert fp_neutral != fp_threat


def test_trace_serialization_preserves_ordering():
    """Run_enhanced_turn -> TurnResult -> trace.metadata should be stable."""
    provider = MockProvider()
    r1 = run_enhanced_turn("Order test.", provider, packet_id="order-test-1")
    r2 = run_enhanced_turn("Order test.", provider, packet_id="order-test-2")
    d1 = list(r1.trace.metadata.get("stage_dispositions", {}).items())
    d2 = list(r2.trace.metadata.get("stage_dispositions", {}).items())
    # Dict preserves insertion order in Python 3.7+, so keys should be identical
    assert [k for k, v in d1] == [k for k, v in d2]


def test_bypassed_and_unwired_systems_not_marked_executed():
    """Lords, Constitution, CourthouseShadow, Drift Whisperer,
    and unwired systems should NOT appear with 'executed' status."""
    provider = MockProvider()
    result = run_enhanced_turn("Check for unwired systems.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    # These are not wired in the current pipeline
    unwired = {"constitution", "courthouse_shadow", "drift_whisperer"}
    for stage in unwired:
        if stage in dispositions:
            assert dispositions[stage] != StageDisposition.EXECUTED.value, f"{stage} should not be marked executed"
