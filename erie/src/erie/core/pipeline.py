"""Pipeline contract.

The pipeline orchestrates the evidence-first flow: retrieval gathers evidence,
reasoning derives claims strictly from that evidence, and generation produces
a grounded artifact. The pipeline composes subsystems; it does not contain
their logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.api.intelligence import InferenceResult
from erie.api.retrieval import RetrievalRequest


class Pipeline(ABC):
    """Contract for the evidence-first pipeline."""

    @abstractmethod
    def run(self, request: RetrievalRequest) -> InferenceResult:
        """Execute the pipeline for a retrieval request."""
