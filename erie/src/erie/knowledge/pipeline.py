"""Knowledge pipeline contract and orchestration.

The pipeline coordinates knowledge construction; it owns no extraction logic.
Stages perform work. The pipeline threads one context through the stages and
produces the committed knowledge and its decision ledger.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from erie.api.evidence import EvidenceSet
from erie.knowledge.context import KnowledgeContext
from erie.knowledge.models import CanonicalClaim, Relationship
from erie.knowledge.stages import KnowledgeStage
from erie.knowledge.updates import DecisionEntry


@dataclass(frozen=True)
class KnowledgeResult:
    """The outcome of a knowledge construction pass."""

    claims: tuple[CanonicalClaim, ...] = ()
    relationships: tuple[Relationship, ...] = ()
    decisions: tuple[DecisionEntry, ...] = ()


class KnowledgePipeline(ABC):
    """Coordinates knowledge construction.

    Owns no extraction logic; it composes stages and threads the context.
    """

    @abstractmethod
    def run(self, evidence: EvidenceSet) -> KnowledgeResult:
        """Execute the knowledge pipeline for an evidence set."""


class SequentialKnowledgePipeline(KnowledgePipeline):
    """Executes stages in order, threading one context through all of them.

    Pure orchestration: no extraction logic. Stage order is fixed at
    construction time by the composition root.
    """

    def __init__(self, stages: Sequence[KnowledgeStage]) -> None:
        self._stages = tuple(stages)

    def run(self, evidence: EvidenceSet) -> KnowledgeResult:
        context = KnowledgeContext(evidence=evidence)
        for stage in self._stages:
            context = stage.execute(context)
        resolution = context.resolution
        return KnowledgeResult(
            claims=resolution.canonical if resolution is not None else (),
            relationships=context.relationships,
            decisions=context.decisions,
        )
