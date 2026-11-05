"""Claim resolution contracts."""

from __future__ import annotations

from abc import abstractmethod

from erie.knowledge.context import KnowledgeContext
from erie.knowledge.models import ClaimResolution
from erie.knowledge.stages import KnowledgeStage


class ClaimResolver(KnowledgeStage):
    """Determines how candidate claims relate to existing knowledge.

    Classifications include duplicate, refined, superseded, contradictory, and
    independent. The resolver produces canonical claims.
    """

    @abstractmethod
    def resolve(self, context: KnowledgeContext) -> ClaimResolution:
        """Classify candidate claims and produce canonical claims."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        context.resolution = self.resolve(context)
        return context
