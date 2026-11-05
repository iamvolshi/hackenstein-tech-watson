"""Evidence normalization contracts."""

from __future__ import annotations

from abc import abstractmethod

from erie.api.evidence import EvidenceSet
from erie.retrieval.context import RetrievalContext
from erie.retrieval.stages import RetrievalStage


class EvidenceNormalizer(RetrievalStage):
    """Converts raw provider output into canonical evidence.

    No provider type escapes adapters; a normalizer is the boundary that maps
    raw candidates into ``Evidence`` with provenance.
    """

    @abstractmethod
    def normalize(self, context: RetrievalContext) -> EvidenceSet:
        """Convert the context's raw candidates into canonical evidence."""

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        context.evidence = self.normalize(context)
        return context
