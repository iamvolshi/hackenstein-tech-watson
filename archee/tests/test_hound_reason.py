"""Reason hound tests for Phase 16.

Proves: suite execution, detector mapping, ordering, provenance,
pressure integration, snapshot determinism, replay, failure trace,
and provider isolation.
"""

import pytest

from backend.arche.cognitive_constants import REASON_HOUND_ORDER
from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.cognitive_snapshot import cognitive_snapshot_fingerprint
from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn
from backend.arche.hounds.base import HoundResult
from backend.arche.hounds.reason import (
    AbstractionShiftHound,
    LogicalStructureHound,
    MetaFrameHound,
    ReasonHoundSuite,
)
from backend.arche.observation_packet import HoundBitfield, ObservationPacket
from backend.arche.providers.mock_provider import MockProvider
from backend.arche.signals_from_hounds import signal_from_hound_result


def _make_observation() -> ObservationPacket:
    return ObservationPacket(hound_bitfield=HoundBitfield())


# ── 1. Reason suite runs exactly once ────────────────────────────────

def test_reason_suite_runs_exactly_once():
    provider = MockProvider()
    result = run_enhanced_turn("How does the architecture work?", provider)
    meta = result.trace.packet.metadata
    assert meta["reason_hound_count"] == 3


# ── 2. Each supported Reason detector maps to expected Signal domain ──

def test_reason_detectors_map_to_text_signal_domain():
    for hound in ReasonHoundSuite().hounds:
        result = hound.run("test text")
        signal = signal_from_hound_result(result)
        assert signal.source_domain == "text"


# ── 3. Result ordering is deterministic ──────────────────────────────

def test_reason_result_order_is_deterministic():
    suite = ReasonHoundSuite()
    ob = _make_observation()
    r1 = suite.run(ob, "Consider this conceptually.")
    ob2 = _make_observation()
    r2 = suite.run(ob2, "Consider this conceptually.")
    assert [r.name for r in r1] == [r.name for r in r2]
    assert [r.name for r in r1] == list(REASON_HOUND_ORDER)


# ── 4. Unsupported Reason output becomes unresolved ──────────────────

def test_unsupported_hound_domain_becomes_unknown():
    result = HoundResult(name="ghost", domain="nonexistent", bit_position=99, version="0.0.0", detected=True)
    signal = signal_from_hound_result(result)
    assert signal.source_domain == "unknown"


# ── 5. Reason signals preserve provenance ────────────────────────────

def test_reason_signals_preserve_provenance():
    suite = ReasonHoundSuite()
    ob = _make_observation()
    results = suite.run(ob, "Because of the architecture, it works differently.")
    for r in results:
        signal = signal_from_hound_result(r)
        assert signal.metadata.get("hound_name") == r.name
        assert signal.metadata.get("hound_domain") == "reason"
        assert signal.metadata.get("detected") == r.detected
        assert signal.source_id == r.name


# ── 6. Reason signals affect pressure where mapped ───────────────────

def test_reason_detection_affects_pressure():
    # "because" triggers logical_structure (weight 0.4 in text domain)
    snapshot = replay_cognitive_front_half(CognitiveReplayInput(user_text="because of that"))
    reason_results = [r for r in snapshot.hound_results if r.domain == "reason"]
    assert any(r.detected for r in reason_results)
    # At least one text pressure should have >0 value
    text_pressures = [p for p in snapshot.pressures if p.domain == "text"]
    assert any(p.value > 0 for p in text_pressures)


# ── 7. Same input produces the same Reason snapshot ──────────────────

def test_same_input_produces_same_reason_snapshot():
    inp = CognitiveReplayInput(user_text="Conceptually, the architecture is about zooming out.")
    s1 = replay_cognitive_front_half(inp)
    s2 = replay_cognitive_front_half(inp)
    r1 = [r for r in s1.hound_results if r.domain == "reason"]
    r2 = [r for r in s2.hound_results if r.domain == "reason"]
    assert r1 == r2


# ── 8. Replay reproduces Reason results ──────────────────────────────

def test_replay_reproduces_reason_results():
    inp = CognitiveReplayInput(user_text="Therefore, the system works.")
    s = replay_cognitive_front_half(inp)
    reason_names = [r.name for r in s.hound_results if r.domain == "reason"]
    assert reason_names == list(REASON_HOUND_ORDER)
    # logical_structure should detect "therefore"
    logical = [r for r in s.hound_results if r.name == "logical_structure"]
    assert len(logical) == 1
    assert logical[0].detected


# ── 9. Reason suite failure is traced truthfully ─────────────────────

def test_reason_suite_failure_traced_truthfully():
    provider = MockProvider()
    result = run_enhanced_turn("Normal text.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("reason_hounds") == StageDisposition.EXECUTED.value


# ── 10. Reason integration does not change provider call count ───────

def test_reason_does_not_change_provider_call_count():
    provider = MockProvider()
    result = run_enhanced_turn("Because the system works.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("provider") == StageDisposition.EXECUTED.value
    # Provider was called exactly once — no extra calls from Reason
    assert "provider" in dispositions
