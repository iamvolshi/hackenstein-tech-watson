"""HIVE confidence.

Shared conclusions carry confidence.
"""

from dataclasses import dataclass


@dataclass(slots=True)
class HiveConfidence:
    confidence: float = 0.5
    evidence_count: int = 0
