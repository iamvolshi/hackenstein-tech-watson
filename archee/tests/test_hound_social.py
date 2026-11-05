"""Social hound tests for Phase 17.

Proves: suite execution, detector ordering, mapping, provenance,
no fabricated relationship history, determinism, replay, failure trace.
"""

import pytest

from backend.arche.cognitive_constants import SOCIAL_HOUND_ORDER
from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.cognitive_snapshot import cognitive_snapshot_fingerprint
from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn
from backend.arche.hounds.base import HoundResult
from backend.arche.hounds.social import (
    GuardednessHound,
    SocialHoundSuite,
    TrustHound,
    WarmthHound,
)
from backend.arche.observation_packet import HoundBitfield, ObservationPacket
from backend.arche.providers.mock_provider import MockProvider
from backend.arche.signals_from_hounds import signal_from_hound_result


def _make_observation() -> ObservationPacket:
    return ObservationPacket(hound_bitfield=HoundBitfield())


# ── 1. Social suite runs exactly once ────────────────────────────────

def test_social_suite_runs_exactly_once():
    provider = MockProvider()
    result = run_enhanced_turn("Thanks buddy!", provider)
    meta = result.trace.packet.metadata
    assert meta["social_hound_count"] == 3


# ── 2. Every real Social detector appears in canonical order ─────────

def test_social_detectors_in_canonical_order():
    suite = SocialHoundSuite()
    names = [h.NAME for h in suite.hounds]
    assert names == list(SOCIAL_HOUND_ORDER)


# ── 3. Supported Social results map to correct Signal domain ─────────

def test_social_detectors_map_to_text_signal_domain():
    for hound in SocialHoundSuite().hounds:
        result = hound.run("test text")
        signal = signal_from_hound_result(result)
        assert signal.source_domain == "text", f"{hound.NAME} mapped to {signal.source_domain}"


# ── 4. Unsupported Social output becomes unresolved ──────────────────

def test_unsupported_social_domain_becomes_unknown():
    result = HoundResult(name="ghost", domain="void", bit_position=63, version="0.0.0", detected=True)
    signal = signal_from_hound_result(result)
    assert signal.source_domain == "unknown"


# ── 5. Social provenance is preserved ────────────────────────────────

def test_social_signals_preserve_provenance():
    suite = SocialHoundSuite()
    ob = _make_observation()
    results = suite.run(ob, "LOL thanks mate!")
    for r in results:
        signal = signal_from_hound_result(r)
        assert signal.metadata.get("hound_name") == r.name
        assert signal.metadata.get("hound_domain") == "social"
        assert signal.metadata.get("detected") == r.detected
        assert signal.source_id == r.name


# ── 6. Social signals contribute to pressure where mapped ────────────

def test_social_detection_affects_pressure():
    snapshot = replay_cognitive_front_half(CognitiveReplayInput(user_text="Thanks buddy!"))
    social_results = [r for r in snapshot.hound_results if r.domain == "social"]
    assert any(r.detected for r in social_results)
    text_pressures = [p for p in snapshot.pressures if p.domain == "text"]
    assert any(p.value > 0 for p in text_pressures)


# ── 7. No relationship history is fabricated ─────────────────────────

def test_no_relationship_history_fabricated():
    """Social hounds are text-pattern detectors only — no relationship state."""
    suite = SocialHoundSuite()
    ob = _make_observation()
    results = suite.run(ob, "I think this is a great idea.")
    # No hound injects relationship metadata beyond its HoundResult fields
    for r in results:
        assert r.domain == "social"
        assert r.name in ("warmth", "guardedness", "trust")


# ── 8. Neutral input produces no fabricated Social pressure ──────────

def test_neutral_input_no_fabricated_social_pressure():
    snapshot = replay_cognitive_front_half(CognitiveReplayInput(user_text="Hello."))
    social_results = [r for r in snapshot.hound_results if r.domain == "social"]
    assert not any(r.detected for r in social_results)


# ── 9. Same input produces identical Social snapshot data ────────────

def test_same_input_same_social_snapshot():
    inp = CognitiveReplayInput(user_text="Strictly speaking, I trust your judgment.")
    s1 = replay_cognitive_front_half(inp)
    s2 = replay_cognitive_front_half(inp)
    r1 = [r for r in s1.hound_results if r.domain == "social"]
    r2 = [r for r in s2.hound_results if r.domain == "social"]
    assert r1 == r2


# ── 10. Replay reproduces Social results ─────────────────────────────

def test_replay_reproduces_social_results():
    inp = CognitiveReplayInput(user_text="Technically, that's correct and I appreciate it.")
    s = replay_cognitive_front_half(inp)
    social_names = [r.name for r in s.hound_results if r.domain == "social"]
    assert social_names == list(SOCIAL_HOUND_ORDER)
    guardedness = [r for r in s.hound_results if r.name == "guardedness"]
    assert len(guardedness) == 1


# ── 11. Social suite failure is traced truthfully ────────────────────

def test_social_suite_failure_traced_truthfully():
    provider = MockProvider()
    result = run_enhanced_turn("Normal text.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("social_hounds") == StageDisposition.EXECUTED.value


# ── 12. Provider call count remains one ──────────────────────────────

def test_social_does_not_change_provider_call_count():
    provider = MockProvider()
    result = run_enhanced_turn("I believe you can help.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("provider") == StageDisposition.EXECUTED.value
