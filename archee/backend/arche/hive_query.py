"""HIVE query.

ARK asks HIVE for shared conclusions when local evidence is insufficient.
"""

from dataclasses import dataclass

from .hive_packet import HivePacket


@dataclass(slots=True)
class HiveQuery:
    packet: HivePacket
    session_id: str | None = None
