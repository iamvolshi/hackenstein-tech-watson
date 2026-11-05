"""Evidence contracts.

Evidence is the fundamental unit ERIE reasons over. Evidence precedes
reasoning; nothing unproven reaches reasoning. Every piece of evidence carries
provenance — where it came from and when it was acquired — so every conclusion
remains explainable and traceable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterator


@dataclass(frozen=True)
class EvidenceReference:
    """Points at the location of an evidence record within a source.

    A reference is stable: it identifies where the evidence came from, not the
    evidence content itself. It is the anchor for provenance.
    """

    source_id: str
    location: str
    acquired_at: datetime


@dataclass(frozen=True)
class Evidence:
    """A single piece of evidence with provenance.

    ``content`` is the raw material retrieved from a source. ``reference``
    records provenance. ``metadata`` carries acquisition details and is never
    treated as evidence itself.
    """

    content: str
    reference: EvidenceReference
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EvidenceSet:
    """An ordered collection of evidence supporting a reasoning pass.

    Reasoning and generation operate only on evidence sets. No claim is
    produced outside the bounds of the evidence set it cites.
    """

    items: tuple[Evidence, ...] = ()

    def __iter__(self) -> Iterator[Evidence]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


class EvidenceStore(ABC):
    """Contract for persisting and retrieving evidence records.

    Implementations are storage backends behind the Storage adapter boundary.
    The engine depends only on this contract.
    """

    @abstractmethod
    def put(self, evidence: Evidence) -> None:
        """Persist an evidence record."""

    @abstractmethod
    def get(self, reference: EvidenceReference) -> Evidence:
        """Retrieve an evidence record by its reference."""

    @abstractmethod
    def find(self, query: str) -> EvidenceSet:
        """Find evidence matching a query."""
