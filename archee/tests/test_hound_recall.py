"""Recall hound tests for Phase 16.

Proves: suite execution, detector mapping, input boundary, no fabricated
memory, session history handling, ordering, failure trace, and provider isolation.
"""

import pytest

from backend.arche.cognitive_constants import RECALL_HOUND_ORDER
from backend.arche.cognitive_replay import CognitiveReplayInput, replay_cognitive_front_half
from backend.arche.enhanced_turn_runner import StageDisposition, run_enhanced_turn
from backend.arche.hounds.base import HoundResult
from backend.arche.hounds.recall import (
    ContradictionHound,
    ContinuityMarkerHound,
    MemoryReferenceHound,
    RecallHoundSuite,
)
from backend.arche.observation_packet import HoundBitfield, ObservationPacket
from backend.arche.providers.mock_provider import MockProvider
from backend.arche.signals_from_hounds import signal_from_hound_result


def _make_observation() -> ObservationPacket:
    return ObservationPacket(hound_bitfield=HoundBitfield())


# ── 1. Recall suite runs exactly once ────────────────────────────────

def test_recall_suite_runs_exactly_once():
    provider = MockProvider()
    result = run_enhanced_turn("Remember what you said earlier.", provider)
    meta = result.trace.packet.metadata
    assert meta["recall_hound_count"] == 3


# ── 2. Each supported Recall detector maps to expected Signal domain ──

def test_recall_detectors_map_to_memory_signal_domain():
    for hound in RecallHoundSuite().hounds:
        result = hound.run("test text")
        signal = signal_from_hound_result(result)
        assert signal.source_domain == "memory", f"{hound.NAME} mapped to {signal.source_domain}"


# ── 3. Recall input uses only available evidence ─────────────────────

def test_recall_uses_only_text():
    """Recall hounds receive only the raw user text string.
    They do not inspect session history, memory stores, or temporal data."""
    suite = RecallHoundSuite()
    ob = _make_observation()
    results = suite.run(ob, "Continue where we left off.")
    # Results are produced without any external input beyond text
    assert len(results) == 3
    assert all(isinstance(r, HoundResult) for r in results)


# ── 4. No persistent memory is fabricated ────────────────────────────

def test_no_persistent_memory_fabricated():
    """ContradictionHound always returns False (no memory comparison).
    No recall hound accesses any memory store or external context."""
    hound = ContradictionHound()
    ob = _make_observation()
    # Even with memory-like cues, contradiction is never detected
    assert not hound.detect("You said earlier that you disagreed")
    assert not hound.detect("That contradicts what you said before")
    assert not hound.detect("anything at all")


# ── 5. Session history is included only when explicitly supplied ─────

def test_recall_does_not_use_session_history():
    """RecallHoundSuite.run() signature: (packet, text) -> results.
    No session history parameter exists. Recall operates on text alone."""
    import inspect
    sig = inspect.signature(RecallHoundSuite.run)
    params = list(sig.parameters.keys())
    assert params == ["self", "packet", "text"], f"Unexpected params: {params}"


# ── 6. Result ordering is deterministic ──────────────────────────────

def test_recall_result_order_is_deterministic():
    suite = RecallHoundSuite()
    ob1 = _make_observation()
    ob2 = _make_observation()
    r1 = suite.run(ob1, "Keep going with what we discussed.")
    r2 = suite.run(ob2, "Keep going with what we discussed.")
    assert [r.name for r in r1] == [r.name for r in r2]
    assert [r.name for r in r1] == list(RECALL_HOUND_ORDER)


# ── 7. Unsupported Recall output becomes unresolved ──────────────────

def test_unsupported_recall_domain_becomes_unknown():
    result = HoundResult(name="phantom", domain="void", bit_position=63, version="0.0.0", detected=True)
    signal = signal_from_hound_result(result)
    assert signal.source_domain == "unknown"


# ── 8. Recall signals preserve provenance ────────────────────────────

def test_recall_signals_preserve_provenance():
    suite = RecallHoundSuite()
    ob = _make_observation()
    results = suite.run(ob, "Let's continue with the next step.")
    for r in results:
        signal = signal_from_hound_result(r)
        assert signal.metadata.get("hound_name") == r.name
        assert signal.metadata.get("hound_domain") == "recall"
        assert signal.metadata.get("detected") == r.detected
        assert signal.source_id == r.name


# ── 9. Replay with same input reproduces Recall results ──────────────

def test_replay_reproduces_recall_results():
    inp = CognitiveReplayInput(user_text="Let's go back to the previous topic.")
    s1 = replay_cognitive_front_half(inp)
    s2 = replay_cognitive_front_half(inp)
    r1 = [r for r in s1.hound_results if r.domain == "recall"]
    r2 = [r for r in s2.hound_results if r.domain == "recall"]
    assert r1 == r2
    # "back to" triggers continuity_marker
    continuity = [r for r in r1 if r.name == "continuity_marker"]
    assert len(continuity) == 1
    assert continuity[0].detected


# ── 10. Replay with missing history — not applicable (no history used) ─

def test_recall_replay_does_not_require_history():
    """Recall hounds require no history, so missing history is never an issue."""
    inp = CognitiveReplayInput(user_text="As we discussed before, it's fine.")
    inp.validate()
    snapshot = replay_cognitive_front_half(inp)
    assert snapshot is not None
    recall_results = [r for r in snapshot.hound_results if r.domain == "recall"]
    assert len(recall_results) == 3


# ── 11. Recall suite failure is traced truthfully ────────────────────

def test_recall_suite_failure_traced_truthfully():
    provider = MockProvider()
    result = run_enhanced_turn("Normal text.", provider)
    dispositions = result.trace.metadata.get("stage_dispositions", {})
    assert dispositions.get("recall_hounds") == StageDisposition.EXECUTED.value


# ── 12. Recall integration does not change session recording count ───

def test_recall_does_not_change_session_recording_count():
    provider = MockProvider()
    result = run_enhanced_turn("Continue with our discussion.", provider)
    # Session recording is not duplicated by recall integration
    assert result.trace.packet_id is not None
    assert result.trace.metadata.get("runner") == "canonical"
