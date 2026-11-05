"""File-backed storage adapters.

A first-party durable implementation of the public storage contracts
(:class:`~erie.api.evidence.EvidenceStore`), obtained through the Platform
surface via :func:`register_file_storage`. Consumers never instantiate these
classes directly.
"""

from __future__ import annotations

from erie.adapters.file.evidence_store import EvidenceStoreError, FileEvidenceStore
from erie.api.evidence import EvidenceStore
from erie.core.registry import ComponentRegistry

__all__ = [
    "EvidenceStoreError",
    "FileEvidenceStore",
    "register_file_storage",
]


def register_file_storage(
    container: ComponentRegistry, path: str
) -> None:
    """Bind a durable file-backed :class:`EvidenceStore` to its contract.

    Resolve :class:`EvidenceStore` from ``container`` after registration to
    obtain a durable implementation that preserves evidence across process
    restart. The two storage configurations (``register_memory_storage`` and
    ``register_file_storage``) are independent and explicit.
    """
    container.register(EvidenceStore, FileEvidenceStore(path))
