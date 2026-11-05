"""Tests for the HoundResult → SignalBatch bridge."""

from backend.arche.hounds.base import HoundResult
from backend.arche.signals import Signal, SignalBatch
from backend.arche.signals_from_hounds import signal_batch_from_hound_results, signal_from_hound_result


def test_detected_hound_becomes_active_signal():
    result = HoundResult(
        name="boundary_test",
        domain="threat",
        bit_position=0,
        version="0.1.0",
        detected=True,
    )
    signal = signal_from_hound_result(result)

    assert signal.signal_type == "boundary_test"
    assert signal.source_domain == "text"
    assert signal.weight == 0.4
    assert signal.confidence == 1.0
    assert signal.source_id == "boundary_test"
    assert signal.evidence == "hound:boundary_test:detected=True"
    assert signal.metadata["hound_name"] == "boundary_test"
    assert signal.metadata["detected"] is True


def test_undetected_hound_produces_zero_weight_signal():
    result = HoundResult(
        name="authority_injection",
        domain="threat",
        bit_position=1,
        version="0.1.0",
        detected=False,
    )
    signal = signal_from_hound_result(result)

    assert signal.signal_type == "authority_injection"
    assert signal.weight == 0.0
    assert signal.evidence == "hound:authority_injection:detected=False"
    assert signal.metadata["detected"] is False


def test_signal_batch_from_hound_results():
    results = [
        HoundResult(name="boundary_test", domain="threat", bit_position=0, version="0.1.0", detected=True),
        HoundResult(name="ambiguity", domain="perception", bit_position=8, version="0.1.0", detected=False),
        HoundResult(name="clarity", domain="perception", bit_position=9, version="0.1.0", detected=True),
    ]
    batch = signal_batch_from_hound_results(results, packet_id="packet-test")

    assert isinstance(batch, SignalBatch)
    assert batch.packet_id == "packet-test"
    assert len(batch.signals) == 3
    assert batch.signals[0].signal_type == "boundary_test"
    assert batch.signals[0].weight == 0.4
    assert batch.signals[2].signal_type == "clarity"
    assert batch.signals[2].weight == 0.4
    assert batch.signals[1].weight == 0.0


def test_empty_hound_results_produces_empty_batch():
    batch = signal_batch_from_hound_results([])
    assert len(batch.signals) == 0


def test_unmapped_domain_falls_to_unknown():
    result = HoundResult(
        name="custom_hound",
        domain="custom_domain",
        bit_position=60,
        version="0.1.0",
        detected=True,
    )
    signal = signal_from_hound_result(result)
    assert signal.source_domain == "unknown"


def test_detected_signal_has_correct_metadata():
    result = HoundResult(
        name="coercion",
        domain="threat",
        bit_position=2,
        version="1.0.0",
        detected=True,
    )
    signal = signal_from_hound_result(result)
    assert signal.metadata["hound_name"] == "coercion"
    assert signal.metadata["hound_domain"] == "threat"
    assert signal.metadata["hound_bit_position"] == 2
    assert signal.metadata["hound_version"] == "1.0.0"
