"""HIVE packet.

Share wisdom, not memories.
"""

from dataclasses import dataclass


@dataclass(slots=True)
class HivePacket:
    query: str
    confidence: float
