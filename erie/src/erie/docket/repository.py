"""ERIE Docket repository contract.

The durable lookup boundary for immutable Dockets:

    save(docket)               — persist an immutable Docket record
    get(docket_id)             — load a Docket by id, explicit absence
    list()                     — all Dockets in deterministic order
    list_for_target(target)    — Dockets for a normalized target

The repository stores Docket records. It does not store evidence content,
generated answer text, or report bodies. It does not validate truth, decide
conclusions, search, diff, traverse lineage, or mutate Dockets. Dockets are
immutable: saving the same Docket twice is idempotent, and saving different
content under an existing id fails as a conflict.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from erie.docket.models import Docket

__all__ = ["DocketRepository"]


class DocketRepository(ABC):
    """Port for durable Docket records.

    Dockets are immutable and keyed by their deterministic ``docket_id``.
    A save under an existing id must be a no-op for identical content and a
    conflict for different content — a repository never silently overwrites.
    """

    @abstractmethod
    def save(self, docket: Docket) -> None:
        """Persist an immutable Docket record."""

    @abstractmethod
    def get(self, docket_id: str) -> Docket | None:
        """Load a Docket by id, or ``None`` when absent."""

    @abstractmethod
    def list(self) -> tuple[Docket, ...]:
        """All stored Dockets in deterministic (``docket_id`` ascending) order."""

    @abstractmethod
    def list_for_target(self, target: str) -> tuple[Docket, ...]:
        """Dockets for a target, normalized consistently with Docket creation."""