"""HIVE engine.

HIVE aggregates conclusions.
It does not merge memories, identities, personalities, transcripts, or consciousness.
"""

from .hive_query import HiveQuery
from .hive_response import HiveResponse


class HiveEngine:
    def answer(self, query: HiveQuery) -> HiveResponse:
        return HiveResponse(
            guidance="No shared conclusion available yet.",
            confidence=query.packet.confidence,
        )
