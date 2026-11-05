"""Decision recording contracts."""

from __future__ import annotations

from abc import abstractmethod

from erie.knowledge.context import KnowledgeContext
from erie.knowledge.stages import KnowledgeStage
from erie.knowledge.updates import DecisionEntry, KnowledgeUpdate


class DecisionRecorder(KnowledgeStage):
    """Records knowledge updates as decision ledger entries.

    Pure engine event recording, not UI. Consumes ``KnowledgeUpdate`` records
    and produces ``DecisionEntry`` records.
    """

    @abstractmethod
    def record(self, update: KnowledgeUpdate) -> DecisionEntry:
        """Record a decision ledger entry for a knowledge update."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        context.decisions = tuple(self.record(update) for update in context.updates)
        return context
