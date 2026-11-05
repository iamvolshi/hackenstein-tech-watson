"""Retrieval pipeline contract and orchestration.

The pipeline coordinates retrieval execution; it owns no retrieval logic.
Stages perform work. The pipeline threads one context through the stages and
produces the evidence set.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from erie.api.retrieval import RetrievalRequest, RetrievalResult
from erie.retrieval.context import RetrievalContext
from erie.retrieval.stages import RetrievalStage


class RetrievalPipeline(ABC):
    """Coordinates retrieval execution.

    Owns no retrieval logic; it composes stages and threads the context.
    """

    @abstractmethod
    def run(self, request: RetrievalRequest) -> RetrievalResult:
        """Execute the retrieval pipeline for a request."""


class SequentialRetrievalPipeline(RetrievalPipeline):
    """Executes stages in order, threading one context through all of them.

    Pure orchestration: no retrieval logic. Stage order is fixed at
    construction time by the composition root.
    """

    def __init__(self, stages: Sequence[RetrievalStage]) -> None:
        self._stages = tuple(stages)

    def run(self, request: RetrievalRequest) -> RetrievalResult:
        context = RetrievalContext(request=request)
        for stage in self._stages:
            context = stage.execute(context)
        return RetrievalResult(query=request.query, evidence=context.evidence)
