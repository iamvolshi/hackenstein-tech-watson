"""Tests for the SignalBatch → PressureStack bridge."""

import pytest

from backend.arche.pressure import PressurePacket, PressureStack
from backend.arche.pressure_from_signals import (
    DOMAIN_PRESSURE_DECAY,
    pressure_packet_from_signals,
    pressure_stack_from_signal_batch,
)
from backend.arche.signals import Signal, SignalBatch


def _signal(weight: float, domain: str = "text", name: str = "test") -> Signal:
    return Signal(
        source_domain=domain,
        signal_type=name,
        weight=weight,
        confidence=1.0,
    )


class TestPressurePacketFromSignals:
    def test_single_active_signal(self):
        signals = [_signal(0.4, name="clarity")]
        packet = pressure_packet_from_signals(signals, "text")

        assert packet.domain == "text"
        assert packet.value == 0.4
        assert packet.confidence == 1.0
        assert packet.source == "hound"
        assert packet.admissible is True
        assert packet.metadata["active_signals"] == 1

    def test_zero_weight_signals_are_inadmissible(self):
        signals = [_signal(0.0, name="ambiguity"), _signal(0.0, name="confusion")]
        packet = pressure_packet_from_signals(signals, "text")

        assert packet.value == 0.0
        assert packet.confidence == 1.0
        assert packet.admissible is False
        assert packet.metadata["active_signals"] == 0

    def test_compound_pressure_inverse_product(self):
        signals = [_signal(0.4, name="a"), _signal(0.3, name="b")]
        packet = pressure_packet_from_signals(signals, "text")

        expected = 1.0 - (1.0 - 0.4) * (1.0 - 0.3)
        assert packet.value == pytest.approx(expected)
        assert packet.admissible is True

    def test_domain_is_preserved(self):
        signals = [_signal(0.5, domain="memory")]
        packet = pressure_packet_from_signals(signals, "memory")
        assert packet.domain == "memory"


class TestPressureStackFromSignalBatch:
    def test_empty_batch_has_zero_pressure(self):
        batch = SignalBatch()
        stack = pressure_stack_from_signal_batch(batch)

        assert len(stack.packets) == 0
        assert stack.total_pressure == 0.0
        assert stack.admissible_pressure == 0.0
        assert stack.metadata["active_signal_count"] == 0

    def test_creates_one_packet_per_domain(self):
        batch = SignalBatch()
        batch.add(_signal(0.4, domain="text", name="clarity"))
        batch.add(_signal(0.3, domain="memory", name="recall"))

        stack = pressure_stack_from_signal_batch(batch)

        assert len(stack.packets) == 2
        domains = {p.domain for p in stack.packets}
        assert domains == {"text", "memory"}

    def test_total_pressure_is_decayed_sum(self):
        batch = SignalBatch()
        batch.add(_signal(0.4, domain="text", name="clarity"))

        stack = pressure_stack_from_signal_batch(batch)

        decay = DOMAIN_PRESSURE_DECAY["text"]
        assert stack.total_pressure == 0.4 * decay
        assert stack.admissible_pressure == 0.4 * decay

    def test_all_zero_weight_signals_are_inadmissible(self):
        batch = SignalBatch()
        batch.add(_signal(0.0, domain="text", name="a"))
        batch.add(_signal(0.0, domain="text", name="b"))

        stack = pressure_stack_from_signal_batch(batch)

        assert stack.admissible_pressure == 0.0

    def test_mixed_signals_grouped_by_domain(self):
        batch = SignalBatch()
        batch.add(_signal(0.5, domain="text", name="threat_a"))
        batch.add(_signal(0.0, domain="text", name="threat_b"))
        batch.add(_signal(0.3, domain="memory", name="recall"))

        stack = pressure_stack_from_signal_batch(batch)

        assert len(stack.packets) == 2
        text_packet = next(p for p in stack.packets if p.domain == "text")
        memory_packet = next(p for p in stack.packets if p.domain == "memory")

        expected_text = 1.0 - (1.0 - 0.5) * (1.0 - 0.0)
        assert text_packet.value == pytest.approx(expected_text)
        assert memory_packet.value == pytest.approx(0.3)

    def test_metadata_includes_counts(self):
        batch = SignalBatch()
        batch.add(_signal(0.4, name="a"))
        batch.add(_signal(0.0, name="b"))

        stack = pressure_stack_from_signal_batch(batch)

        assert stack.metadata["total_signal_count"] == 2
        assert stack.metadata["active_signal_count"] == 1
        assert stack.metadata["domain_count"] == 1
