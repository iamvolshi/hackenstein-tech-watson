"""Retrieval stage contracts.

A stage is a single executable step in the retrieval pipeline. Stages read and
write the context; they know nothing about vendors. Strategies implement
stages. The pipeline only ever calls ``execute``.

The interfaces define the execution model: each role stage's ``execute`` wires
the strategy's decision into the context. Strategies implement the decision
methods only.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.api.evidence import EvidenceSet
from erie.retrieval.context import RawCandidate, RetrievalContext


class RetrievalStage(ABC):
    """A single executable retrieval stage.

    ``execute`` transforms the context and returns it.
    """

    @abstractmethod
    def execute(self, context: RetrievalContext) -> RetrievalContext:
        """Run the stage against the context."""


class SourceSelector(RetrievalStage):
    """Determines which sources participate in retrieval."""

    @abstractmethod
    def select(self, context: RetrievalContext) -> tuple[str, ...]:
        """Return the source ids that participate."""

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        context.sources = self.select(context)
        return context


class CandidateRetriever(RetrievalStage):
    """Produces raw candidates from the selected sources."""

    @abstractmethod
    def retrieve(self, context: RetrievalContext) -> list[RawCandidate]:
        """Return raw candidates for the request."""

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        context.candidates = self.retrieve(context)
        return context


class EvidenceFilter(RetrievalStage):
    """Removes weak candidates from the evidence set."""

    @abstractmethod
    def filter(self, context: RetrievalContext) -> EvidenceSet:
        """Return the surviving evidence."""

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        context.evidence = self.filter(context)
        return context
