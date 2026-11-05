"""Bridge: convert HoundResult objects into canonical Signal/SignalBatch.

Responsibility boundary:
  HoundResult[] → SignalBatch

Mapping contract version: HOUND_SIGNAL_MAPPING_VERSION (cognitive_constants.py)

Canonical ordering:
  Input HoundResult sequence defines Signal order. The caller (enhanced_turn_runner
  or replay_cognitive_front_half) MUST pass results in canonical family order:
    Threat Hounds (boundary_test, authority_injection, coercion, urgency, pressure)
    Perception Hounds (ambiguity, clarity, confusion)
  Within each family, results follow the suite's detector construction order.

This module does not own pressure, state transition, Tribunal logic,
or prompt behavior.
"""

from __future__ import annotations

from .cognitive_constants import HOUND_SIGNAL_MAPPING_VERSION
from .hounds.base import HoundResult
from .signals import Signal, SignalBatch, SignalDomain


HOUND_DOMAIN_TO_SIGNAL_DOMAIN: dict[str, SignalDomain] = {
    "threat": "text",
    "perception": "text",
    "recall": "memory",
    "reason": "text",
    "social": "text",
    "reward": "text",
}

HOUND_SIGNAL_WEIGHT_FALSE: float = 0.0
HOUND_SIGNAL_WEIGHT_TRUE: float = 0.4
HOUND_SIGNAL_CONFIDENCE: float = 1.0


def signal_from_hound_result(result: HoundResult) -> Signal:
    """Convert one HoundResult into a canonical Signal.

    Detected signals receive weight 0.4, undetected receive 0.0.
    Confidence is 1.0 since hounds are deterministic detectors.
    """
    domain = HOUND_DOMAIN_TO_SIGNAL_DOMAIN.get(result.domain, "unknown")
    return Signal(
        source_domain=domain,
        signal_type=result.name,
        weight=HOUND_SIGNAL_WEIGHT_TRUE if result.detected else HOUND_SIGNAL_WEIGHT_FALSE,
        confidence=HOUND_SIGNAL_CONFIDENCE,
        source_id=result.name,
        evidence=f"hound:{result.name}:detected={result.detected}",
        metadata={
            "hound_name": result.name,
            "hound_domain": result.domain,
            "hound_bit_position": result.bit_position,
            "hound_version": result.version,
            "detected": result.detected,
        },
    )


def signal_batch_from_hound_results(
    results: list[HoundResult],
    *,
    packet_id: str | None = None,
) -> SignalBatch:
    """Convert an ordered list of HoundResults into a canonical SignalBatch.

    Results are processed in the order received. Each result maps to exactly
    one Signal. Undetected hounds produce weight=0 signals (present but
    inactive).

    The caller is responsible for passing results in canonical order
    (Threat then Perception, each in suite construction order).
    """
    batch = SignalBatch(packet_id=packet_id)
    for result in results:
        batch.add(signal_from_hound_result(result))
    return batch
