"""In-memory reference implementation of :class:`~erie.api.evidence.EvidenceStore`.

Canonical, first-party reference adapter for the public evidence storage
contract. Deterministic, externally immutable, reference-based: records are
keyed by their :class:`EvidenceReference`; ``put`` overwrites by reference;
``get`` raises ``KeyError`` for unknown references; ``find`` returns matches
in insertion order. No persistence, no threading guarantees, no side effects
beyond repository state.
"""

from __future__ import annotations

from copy import deepcopy

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet, EvidenceStore


class MemoryEvidenceStore(EvidenceStore):
    """In-memory :class:`EvidenceStore` keyed by evidence reference.

    ``put`` overwrites any prior record with the same reference (insert and
    overwrite are the same operation). ``find`` performs a case-insensitive
    substring match over evidence content, returning matches in insertion
    order. An empty query matches every record. Records are copied at the
    storage boundary so mutable metadata cannot mutate the repository.
    """

    def __init__(self) -> None:
        self._records: dict[EvidenceReference, Evidence] = {}

    def put(self, evidence: Evidence) -> None:
        """Persist an evidence record, overwriting by reference."""
        if not isinstance(evidence, Evidence):
            raise TypeError("evidence must be an Evidence instance")
        self._records[evidence.reference] = deepcopy(evidence)

    def get(self, reference: EvidenceReference) -> Evidence:
        """Retrieve an evidence record by its reference.

        Raises ``KeyError`` when no record exists for the reference.
        """
        return deepcopy(self._records[reference])

    def find(self, query: str) -> EvidenceSet:
        """Find evidence whose content contains ``query`` (case-insensitive).

        Matches are returned in deterministic insertion order.
        """
        normalized = str(query).casefold()
        return EvidenceSet(
            items=tuple(
                deepcopy(evidence)
                for evidence in self._records.values()
                if normalized in evidence.content.casefold()
            )
        )


__all__ = ["MemoryEvidenceStore"]
