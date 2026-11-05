"""Floating-point stability, duplicate suppression, and pressure integrity tests."""

import pytest

from backend.arche.hounds.base import HoundResult
from backend.arche.pressure import PressureStack
from backend.arche.pressure_from_signals import (
    _compute_domain_pressure,
    _deduplicate_signals,
    pressure_packet_from_signals,
    pressure_stack_from_signal_batch,
)
from backend.arche.signals import Signal, SignalBatch


def _signal(weight: float, domain: str = "text", name: str = "test_t", source_id: str | None = None) -> Signal:
    return Signal(
        source_domain=domain,
        signal_type=name,
        weight=weight,
        confidence=1.0,
        source_id=source_id or name,
    )


# ── Inverse-product commutativity ────────────────────────────────────

def test_inverse_product_is_commutative():
    signals_a = [_signal(0.4, name="a"), _signal(0.3, name="b"), _signal(0.2, name="c")]
    signals_b = [_signal(0.2, name="c"), _signal(0.3, name="b"), _signal(0.4, name="a")]
    signals_c = [_signal(0.3, name="b"), _signal(0.4, name="a"), _signal(0.2, name="c")]

    pa = _compute_domain_pressure(signals_a)
    pb = _compute_domain_pressure(signals_b)
    pc = _compute_domain_pressure(signals_c)

    assert pa == pytest.approx(pb)
    assert pa == pytest.approx(pc)


def test_inverse_product_identical_for_reversed_signals():
    sigs = [_signal(0.7, name="a"), _signal(0.5, name="b")]
    assert _compute_domain_pressure(sigs) == pytest.approx(_compute_domain_pressure(list(reversed(sigs))))


def test_same_signals_shuffled_produces_same_pressure():
    signals = [_signal(0.4, name="a"), _signal(0.3, name="b"), _signal(0.1, name="c"), _signal(0.6, name="d")]
    reference = _compute_domain_pressure(signals)
    import random
    random.seed(42)
    for _ in range(10):
        shuffled = list(signals)
        random.shuffle(shuffled)
        assert _compute_domain_pressure(shuffled) == pytest.approx(reference)


def test_domain_pressure_from_stack_is_canonical():
    """Canonical ordering in pressure_stack_from_signal_batch means same
    results for reversed signal order."""
    batch_a = SignalBatch()
    for sig in [_signal(0.4, name="a"), _signal(0.3, name="b")]:
        batch_a.add(sig)

    batch_b = SignalBatch()
    for sig in [_signal(0.3, name="b"), _signal(0.4, name="a")]:
        batch_b.add(sig)

    stack_a = pressure_stack_from_signal_batch(batch_a)
    stack_b = pressure_stack_from_signal_batch(batch_b)

    assert len(stack_a.packets) == len(stack_b.packets)
    if stack_a.packets:
        assert stack_a.packets[0].value == pytest.approx(stack_b.packets[0].value)


# ── Duplicate suppression ────────────────────────────────────────────

def test_exact_duplicate_suppressed():
    """Two signals with same source_id, signal_type, and weight: only first counts."""
    signals = [_signal(0.4, name="boundary_test", source_id="boundary_test")] * 2
    deduped = _deduplicate_signals(signals)
    assert len(deduped) == 1
    assert deduped[0].weight == 0.4


def test_different_source_ids_are_independent():
    signals = [
        Signal(source_domain="text", signal_type="threat", weight=0.4, source_id="hound_a"),
        Signal(source_domain="text", signal_type="threat", weight=0.4, source_id="hound_b"),
    ]
    deduped = _deduplicate_signals(signals)
    assert len(deduped) == 2


def test_different_weights_are_not_duplicates():
    signals = [
        _signal(0.4, name="detected", source_id="hound"),
        _signal(0.0, name="detected", source_id="hound"),
    ]
    deduped = _deduplicate_signals(signals)
    assert len(deduped) == 2


def test_duplicate_suppression_counted_in_metadata():
    batch = SignalBatch()
    batch.add(_signal(0.4, name="boundary_test", source_id="boundary_test"))
    batch.add(_signal(0.4, name="boundary_test", source_id="boundary_test"))
    batch.add(_signal(0.3, name="clarity", source_id="clarity"))

    stack = pressure_stack_from_signal_batch(batch)
    assert stack.metadata["suppressed_duplicates"] == 1
    assert stack.metadata["active_signal_count"] == 2


# ── Empty / boundary ─────────────────────────────────────────────────

def test_empty_signals_produce_neutral_pressure():
    batch = SignalBatch()
    stack = pressure_stack_from_signal_batch(batch)
    assert stack.total_pressure == 0.0
    assert stack.admissible_pressure == 0.0
    assert len(stack.packets) == 0


def test_all_zero_weight_signals_produce_no_admissible_pressure():
    batch = SignalBatch()
    batch.add(_signal(0.0, name="a"))
    batch.add(_signal(0.0, name="b"))
    stack = pressure_stack_from_signal_batch(batch)
    assert stack.admissible_pressure == 0.0
    assert stack.total_pressure == 0.0


def test_maximum_input_stays_bounded():
    weights = [0.9, 0.8, 0.7, 0.6, 0.5]
    signals = [_signal(w, name=f"s{i}") for i, w in enumerate(weights)]
    pressure = _compute_domain_pressure(signals)
    assert 0.0 <= pressure <= 1.0
    assert pressure == pytest.approx(0.9982, abs=0.001)


def test_minimum_input_stays_bounded():
    signals = [_signal(0.001, name="faint")]
    pressure = _compute_domain_pressure(signals)
    assert pressure == pytest.approx(0.001, abs=0.0001)


# ── Contradictory evidence ───────────────────────────────────────────

def test_contradictory_signals_retain_provenance():
    """Threat and perception signals of mixed weights remain attributable."""
    batch = SignalBatch()
    batch.add(_signal(0.4, name="boundary_test", source_id="boundary_test"))
    batch.add(_signal(0.0, name="clarity", source_id="clarity"))
    stack = pressure_stack_from_signal_batch(batch)
    assert stack.metadata["total_signal_count"] == 2
    assert stack.metadata["active_signal_count"] == 1


def test_equal_opposing_evidence():
    batch = SignalBatch()
    batch.add(_signal(0.5, name="coercion", source_id="coercion"))
    batch.add(_signal(0.5, name="clarity", source_id="clarity"))
    stack = pressure_stack_from_signal_batch(batch)
    assert len(stack.packets) == 1
    assert 0.0 <= stack.total_pressure <= 1.0


def test_multiple_weak_against_one_strong():
    batch = SignalBatch()
    batch.add(_signal(0.2, name="ambiguity", source_id="ambiguity"))
    batch.add(_signal(0.1, name="confusion", source_id="confusion"))
    batch.add(_signal(0.9, name="pressure", source_id="pressure"))
    stack = pressure_stack_from_signal_batch(batch)
    expected = 1.0 - (1.0 - 0.2) * (1.0 - 0.1) * (1.0 - 0.9)
    assert stack.packets[0].value == pytest.approx(expected)
