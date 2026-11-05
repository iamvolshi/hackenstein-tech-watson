"""Canonical constants and version markers for the cognitive pipeline.

This module owns:
  - Mapping contract versions
  - Canonical ordering rules
  - Fingerprint algorithm identity
  - Duplicate evidence policy constants

These constants are the architectural truth for determinism guarantees.
Changing any constant constitutes a mapping contract version bump.
"""

from __future__ import annotations

HOUND_SIGNAL_MAPPING_VERSION: int = 1
"""Version of the HoundResult -> Signal conversion semantics.

Increment when:
  - weight assignments change (HOUND_SIGNAL_WEIGHT_TRUE, etc.)
  - domain mapping table changes
  - evidence string format changes
  - metadata shape changes
"""

SIGNAL_PRESSURE_MAPPING_VERSION: int = 1
"""Version of the Signal -> Pressure conversion semantics.

Increment when:
  - inverse-product formula changes
  - domain decay table changes
  - admissible threshold changes
  - temperature estimation changes
"""

FINGERPRINT_VERSION: int = 1
"""Version of the canonical fingerprint algorithm.

Increment when:
  - serialization field order changes
  - float quantization changes
  - collection ordering rule changes
  - set of excluded fields changes
"""

COGNITIVE_SNAPSHOT_VERSION: int = 1
"""Version of the CognitiveSnapshot schema.

Increment when:
  - snapshot fields are added, removed, or reordered
  - snapshot sub-types change
"""

# ── Canonical ordering keys ──────────────────────────────────────────────
# Hound results within a suite follow the suite's detector order.
# Across suites: Threat, then Perception.
THREAT_HOUND_ORDER: tuple[str, ...] = (
    "boundary_test",
    "authority_injection",
    "coercion",
    "urgency",
    "pressure",
)
"""Canonical Threat Hound detector order by name."""

PERCEPTION_HOUND_ORDER: tuple[str, ...] = (
    "ambiguity",
    "clarity",
    "confusion",
)
"""Canonical Perception Hound detector order by name."""

REASON_HOUND_ORDER: tuple[str, ...] = (
    "meta_frame",
    "logical_structure",
    "abstraction_shift",
)
"""Canonical Reason Hound detector order by name."""

RECALL_HOUND_ORDER: tuple[str, ...] = (
    "memory_reference",
    "contradiction",
    "continuity_marker",
)
"""Canonical Recall Hound detector order by name."""

SOCIAL_HOUND_ORDER: tuple[str, ...] = (
    "warmth",
    "guardedness",
    "trust",
)
"""Canonical Social Hound detector order by name."""

REWARD_HOUND_ORDER: tuple[str, ...] = (
    "praise",
    "goal_signal",
    "satisfaction",
)
"""Canonical Reward Hound detector order by name."""

HOUND_FAMILY_ORDER: tuple[str, ...] = (
    "threat",
    "perception",
    "reason",
    "recall",
    "social",
    "reward",
)
"""Canonical Hound family evaluation order."""

SIGNAL_DOMAIN_RANK: dict[str, int] = {
    "text": 0,
    "memory": 1,
    "network": 2,
    "system": 3,
    "packet": 4,
    "unknown": 99,
}
"""Stable rank for signal domain ordering (lower = earlier)."""

PRESSURE_DOMAIN_RANK: dict[str, int] = {
    "text": 0,
    "memory": 1,
    "drift": 2,
    "novelty": 3,
    "ego": 4,
    "unknown": 99,
}
"""Stable rank for pressure domain ordering (lower = earlier)."""

# ── Duplicate evidence policy ───────────────────────────────────────────
DUPLICATE_EVIDENCE_POLICY: str = (
    "suppress_exact_duplicate"
)
"""
How identical signals from the same source are treated.

Values:
  suppress_exact_duplicate
    - Two signals with the same source_id and signal_type and weight
      are collapsed to one within the same domain group.
    - The first instance is retained; the duplicate is skipped.
    - Suppressed duplicates remain auditable via metadata counters.

Design intent:
  - Independent detectors reaching the same semantic conclusion
    may contribute separately if they have different source_id.
  - The same detector running twice on the same input is
    a caller error; suppression prevents double-counting.
"""

# ── Float quantization ──────────────────────────────────────────────────
PRESSURE_QUANTIZE_DECIMALS: int = 6
"""Decimal places for pressure value quantization.

This prevents floating-point noise from making replay comparisons
fail while preserving architectural precision.
6 decimal places is ~1 micro-unit resolution on a [0,1] scale.
"""

FINGERPRINT_FLOAT_DECIMALS: int = 6
"""Decimal places used when serializing floats for fingerprint hashing."""
