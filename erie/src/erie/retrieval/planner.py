"""Retrieval planning contracts."""

from __future__ import annotations

from abc import abstractmethod

from erie.retrieval.context import RetrievalContext, RetrievalPlan
from erie.retrieval.stages import RetrievalStage


class RetrievalPlanner(RetrievalStage):
    """Determines the retrieval strategy.

    The planner selects a strategy; it does not execute retrieval. ``execute``
    records the chosen plan on the context.
    """

    @abstractmethod
    def plan(self, context: RetrievalContext) -> RetrievalPlan:
        """Select a retrieval strategy for the request."""

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        context.plan = self.plan(context)
        return context
