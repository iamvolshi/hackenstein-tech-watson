"""Provenance building contracts."""

from __future__ import annotations

from abc import abstractmethod

from erie.knowledge.context import KnowledgeContext
from erie.knowledge.models import ClaimProvenance
from erie.knowledge.stages import KnowledgeStage


class ProvenanceBuilder(KnowledgeStage):
    """Associates provenance with canonical claims.

    Provenance binds sources, confidence, timestamps, acquisition metadata,
    supporting evidence, and conflicting evidence to a claim.
    """

    @abstractmethod
    def build(self, context: KnowledgeContext) -> tuple[ClaimProvenance, ...]:
        """Associate provenance records with canonical claims."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        context.provenance = self.build(context)
        return context
