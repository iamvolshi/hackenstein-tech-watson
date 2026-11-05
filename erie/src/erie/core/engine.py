"""Engine contract.

The engine is the top-level orchestration boundary applications consume. It
exposes the registry (composition) and the pipeline (execution). Applications
never reach inside the engine; they run requests through this boundary.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.api.intelligence import InferenceResult
from erie.api.retrieval import RetrievalRequest
from erie.core.pipeline import Pipeline
from erie.core.registry import ComponentRegistry


class Engine(ABC):
    """Contract for the composed engine."""

    @abstractmethod
    def registry(self) -> ComponentRegistry:
        """The component registry backing this engine."""

    @abstractmethod
    def pipeline(self) -> Pipeline:
        """The evidence-first pipeline executed by this engine."""

    def run(self, request: RetrievalRequest) -> InferenceResult:
        """Orchestration entry point: delegate to the pipeline."""
        return self.pipeline().run(request)
