"""Preservation metrics.

Measure preservation, not token count.
"""

from dataclasses import dataclass


@dataclass(slots=True)
class PreservationMetrics:
    experiences: int = 0
    lessons: int = 0
    wisdom_patterns: int = 0
    cultural_patterns: int = 0
    heritage_artifacts: int = 0
