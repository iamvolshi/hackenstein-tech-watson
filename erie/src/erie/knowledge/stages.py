"""Knowledge stage contracts.

A stage is a single executable step in the knowledge pipeline. Stages read and
write the context; they know nothing about vendors, models, or persistence.
Strategies implement stages. The pipeline only ever calls ``execute``.

The interfaces define the execution model: each role stage's ``execute`` wires
the strategy's decision into the context. Strategies implement the decision
methods only.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.knowledge.context import KnowledgeContext
from erie.knowledge.models import AnalyzedArtifact, Claim, Relationship


class KnowledgeStage(ABC):
    """A single executable knowledge stage.

    ``execute`` transforms the context and returns it.
    """

    @abstractmethod
    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        """Run the stage against the context."""


class ArtifactAnalyzer(KnowledgeStage):
    """Consumes evidence and produces analyzed artifacts."""

    @abstractmethod
    def analyze(self, context: KnowledgeContext) -> tuple[AnalyzedArtifact, ...]:
        """Consume the evidence set and produce analyzed artifacts."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        context.artifacts = self.analyze(context)
        return context


class ClaimExtractor(KnowledgeStage):
    """Produces claims from analyzed artifacts.

    Extraction is not necessarily AI; a strategy may be rule-based.
    """

    @abstractmethod
    def extract(self, context: KnowledgeContext) -> tuple[Claim, ...]:
        """Produce claims from the analyzed artifacts."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        context.claims = self.extract(context)
        return context


class RelationshipDiscoverer(KnowledgeStage):
    """Creates relationships between claims."""

    @abstractmethod
    def discover(self, context: KnowledgeContext) -> tuple[Relationship, ...]:
        """Create relationships between claims."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        context.relationships = self.discover(context)
        return context
