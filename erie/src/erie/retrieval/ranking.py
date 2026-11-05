"""Evidence ranking contracts."""

from __future__ import annotations

from abc import abstractmethod

from erie.api.evidence import EvidenceSet
from erie.retrieval.context import RetrievalContext
from erie.retrieval.stages import RetrievalStage


class EvidenceRanker(RetrievalStage):
    """Ranks evidence by relevance score.

    The strategy computes scores and orders the evidence set; scores are
    recorded on the context alongside the ranked evidence.
    """

    @abstractmethod
    def rank(self, context: RetrievalContext) -> EvidenceSet:
        """Return evidence ordered by score, recording scores in the context."""

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        context.evidence = self.rank(context)
        return context
