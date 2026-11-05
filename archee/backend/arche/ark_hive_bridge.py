"""ARK HIVE bridge.

ARK may ask HIVE for shared guidance.
HIVE may answer with conclusions.
The bridge must not transmit private memories.
"""

from .hive_engine import HiveEngine
from .hive_query import HiveQuery
from .hive_response import HiveResponse


class ArkHiveBridge:
    def __init__(self, hive: HiveEngine) -> None:
        self.hive = hive

    def ask(self, query: HiveQuery) -> HiveResponse:
        return self.hive.answer(query)
