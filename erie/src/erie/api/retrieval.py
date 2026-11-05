"""Retrieval contracts.

Retrieval gathers candidate evidence from configured sources. Retrieval knows
sources only through the Source/Storage contracts and returns evidence with
provenance. Retrieval never reasons and never generates.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from erie.api.evidence import EvidenceSet


@dataclass(frozen=True)
class RetrievalRequest:
    """A request to retrieve candidate evidence."""

    query: str
    limit: int = 10
    filters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RetrievalResult:
    """The outcome of a retrieval pass.

    ``evidence`` carries provenance from the sources that produced it.
    """

    query: str
    evidence: EvidenceSet


class Retriever(ABC):
    """Contract for retrieval strategies.

    Implementations gather and rank candidate evidence. The engine depends
    only on this contract; sources and ranking are replaceable.
    """

    @abstractmethod
    def retrieve(self, request: RetrievalRequest) -> RetrievalResult:
        """Retrieve candidate evidence for a request."""
