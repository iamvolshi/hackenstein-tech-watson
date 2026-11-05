"""HIVE response.

HIVE returns shared conclusions, not memories.
"""

from dataclasses import dataclass


@dataclass(slots=True)
class HiveResponse:
    guidance: str
    confidence: float
