"""Bridge: convert canonical Signal/SignalBatch into PressureStack.

Responsibility boundary:
  SignalBatch -> PressureStack

Mapping contract version: SIGNAL_PRESSURE_MAPPING_VERSION (cognitive_constants.py)

Canonical ordering:
  1. Signals are grouped by source_domain.
  2. Domains are iterated in PRESSURE_DOMAIN_RANK order.
  3. Within each domain group, signals are sorted by (signal_type, source_id).
  4. Exact duplicate signals (same source_id + signal_type + weight) within a
     domain group are suppressed (first wins). Suppressed duplicates are
     counted in metadata["suppressed_duplicates"].

This module does not own hounds, WhispererField, Tribunal logic,
or prompt behavior.
"""

from __future__ import annotations

import math
from collections import defaultdict

from .cognitive_constants import (
    DUPLICATE_EVIDENCE_POLICY,
    PRESSURE_DOMAIN_RANK,
    SIGNAL_PRESSURE_MAPPING_VERSION,
)
from .pressure import PressurePacket, PressureStack
from .signals import Signal, SignalBatch


PRESSURE_BASE_TEMPERATURE: float = 0.5

PRESSURE_MIN_TEMPERATURE: float = 0.1

PRESSURE_MAX_TEMPERATURE: float = 1.5

DOMAIN_PRESSURE_DECAY: dict[str, float] = {
    "text": 0.85,
    "memory": 0.70,
    "drift": 0.60,
    "novelty": 0.50,
    "ego": 0.40,
    "unknown": 0.80,
}


def _signal_sort_key(signal: Signal) -> tuple:
    """Canonical sort key for signals within a domain group."""
    return (signal.signal_type, signal.source_id)


def _deduplicate_signals(signals: list[Signal]) -> list[Signal]:
    """Suppress exact duplicate signals within a domain group.

    Two signals are considered duplicates when they share:
      - source_id
      - signal_type
      - weight (quantized to 6 decimal places)

    The first instance is retained. Suppressed count is stored in metadata.
    """
    seen: set[tuple[str, str, float]] = set()
    deduped: list[Signal] = []
    suppressed = 0
    for sig in signals:
        key = (sig.source_id, sig.signal_type, round(sig.weight, 6))
        if key in seen:
            suppressed += 1
            continue
        seen.add(key)
        deduped.append(sig)
    return deduped


def _compute_domain_pressure(signals: list[Signal]) -> float:
    """Aggregate weighted signals in a domain into a single pressure value.

    Formula: 1 - prod(1 - w_i)  (inverse-product accumulation)

    This accumulation is order-independent (the product is commutative).
    Only signals with weight > 0 contribute.
    """
    cumulative = 0.0
    for sig in signals:
        if sig.weight <= 0.0:
            continue
        cumulative = 1.0 - (1.0 - cumulative) * (1.0 - sig.weight)
    return cumulative


def _estimate_effective_temperature(signals: list[Signal], ambient: float = PRESSURE_BASE_TEMPERATURE) -> float:
    """Estimate effective temperature from the strongest signal weight."""
    max_weight = max((s.weight for s in signals), default=0.0)
    if max_weight <= 0.0:
        return ambient
    ratio = min(1.0, max_weight + 0.2)
    return max(PRESSURE_MIN_TEMPERATURE, min(PRESSURE_MAX_TEMPERATURE, ambient + (ratio - 0.5) * 1.0))


def _compute_confidence(signals: list[Signal]) -> float:
    """Aggregate signal confidence as RMS of individual confidences."""
    if not signals:
        return 1.0
    raw = math.sqrt(sum(s.confidence**2 for s in signals) / len(signals))
    return max(0.0, min(1.0, raw))


def pressure_packet_from_signals(
    signals: list[Signal],
    domain: str,
    *,
    ambient_temperature: float = PRESSURE_BASE_TEMPERATURE,
) -> PressurePacket:
    """Convert a list of same-domain Signals into one PressurePacket.

    The packet carries:
      - value: inverse-product accumulation of signal weights
      - confidence: RMS of signal confidences
      - source: "hound"
      - admissible: True if any signal has weight > 0
    """
    domain_pressure = _compute_domain_pressure(signals)
    weighted_signals = [s for s in signals if s.weight > 0.0]
    effective_temp = _estimate_effective_temperature(weighted_signals, ambient=ambient_temperature)
    return PressurePacket(
        domain=domain,
        value=domain_pressure,
        confidence=_compute_confidence(signals),
        source="hound",
        admissible=len(weighted_signals) > 0,
        metadata={
            "signal_count": len(signals),
            "active_signals": len(weighted_signals),
            "signal_types": [s.signal_type for s in weighted_signals],
            "effective_temperature": effective_temp,
        },
    )


def pressure_stack_from_signal_batch(
    batch: SignalBatch,
    *,
    ambient_temperature: float = PRESSURE_BASE_TEMPERATURE,
    admissible_threshold: float = 0.1,
) -> PressureStack:
    """Convert a SignalBatch into a PressureStack with domain-grouped packets.

    Signals are grouped by ``source_domain``. Each domain with at least one
    above-threshold signal produces a PressurePacket. The stack tracks total
    pressure (decayed) and admissible pressure (from admissible packets).

    An empty or zero-weight SignalBatch produces a PressureStack with no
    packets, total_pressure=0.0, admissible=False.
    """
    grouped: dict[str, list[Signal]] = defaultdict(list)
    for signal in batch.signals:
        grouped[signal.source_domain].append(signal)

    total_suppressed = 0
    packets: list[PressurePacket] = []
    total_admissible = 0
    for domain in sorted(grouped.keys(), key=lambda d: PRESSURE_DOMAIN_RANK.get(d, 99)):
        domain_signals = grouped[domain]
        domain_signals.sort(key=_signal_sort_key)
        deduped = _deduplicate_signals(domain_signals)
        suppressed_count = len(domain_signals) - len(deduped)
        total_suppressed += suppressed_count
        packet = pressure_packet_from_signals(
            deduped,
            domain,
            ambient_temperature=ambient_temperature,
        )
        packets.append(packet)
        if packet.admissible:
            total_admissible += packet.metadata.get("active_signals", 0)

    total_pressure = max(0.0, min(1.0, sum(p.value * DOMAIN_PRESSURE_DECAY.get(p.domain, 0.80) for p in packets)))
    admissible_pressure = max(0.0, min(1.0, sum(
        p.value * DOMAIN_PRESSURE_DECAY.get(p.domain, 0.80)
        for p in packets if p.admissible
    )))

    total_confidence = _compute_confidence([p for p in packets]) if packets else 1.0

    return PressureStack(
        packet_id=batch.packet_id,
        packets=packets,
        total_pressure=total_pressure,
        admissible_pressure=admissible_pressure,
        metadata={
            "active_signal_count": total_admissible,
            "total_signal_count": len(batch.signals),
            "domain_count": len(packets),
            "suppressed_duplicates": total_suppressed,
            "total_confidence": total_confidence,
            "ambient_temperature": ambient_temperature,
            "source": "hound",
        },
    )
