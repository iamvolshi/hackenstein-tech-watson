"""ERIE Docket model.

An ERIE Docket is the first-class immutable provenance record of a specific
evidence/retrieval compilation assembled during an investigation:

    Source -> Evidence -> Docket -> Output

It closes the provenance gap between "ERIE found evidence" and "an answer or
report used that evidence." A Docket does not own or copy evidence: it records
the assembled relationship between a retrieval target, its member evidence
ids, source references, retrieval context, known unresolved areas, derived
output references, parent/child Docket relationships, and a revision identity.

The Docket is the thing ERIE can later point to and say: this is what I
assembled, this is what it came from, this is what was missing, this is what
later changed, and this is what downstream output relied on.

Member roles (primary/supporting/contradicting/context/excluded) are deferred
to a later OCME: this slice carries simple member evidence ids only.

This object is not a court docket, a legal filing, or legal advice. It is a
retrieval compilation object owned by ERIE.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Docket"]

_DOCKET_ID_PREFIX = "docket_"


def _check_refs(name: str, values: tuple[str, ...]) -> None:
    """Enforce tuple-of-string reference invariants: non-empty, no duplicates."""
    if not isinstance(values, tuple):
        raise ValueError(f"Docket.{name} must be a tuple of references.")
    if any(not isinstance(value, str) for value in values):
        raise ValueError(f"Docket.{name} must contain only string references.")
    refs = tuple(value.strip() for value in values)
    if any(not ref for ref in refs):
        raise ValueError(f"Docket.{name} must contain non-empty references.")
    if len(refs) != len(set(refs)):
        raise ValueError(f"Docket.{name} must not contain duplicate references.")


@dataclass(frozen=True)
class Docket:
    """An immutable, provenance-bearing retrieval compilation record.

    ``docket_id`` is deterministic from the structural compilation inputs.
    ``member_evidence_ids`` are canonical references to existing ERIE evidence
    — never evidence content. ``derived_output_ids`` reference downstream
    outputs (answers, reports) that relied on this compilation — never the
    outputs themselves. No confidence, no generated text, no legal conclusions.
    """

    docket_id: str
    target: str
    member_evidence_ids: tuple[str, ...]
    source_ids: tuple[str, ...] = ()
    retrieval_context_id: str | None = None
    parent_docket_id: str | None = None
    unresolved: tuple[str, ...] = ()
    derived_output_ids: tuple[str, ...] = ()
    revision: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.docket_id, str) or not self.docket_id.strip():
            raise ValueError("Docket.docket_id is required.")
        if not self.docket_id.startswith(_DOCKET_ID_PREFIX):
            raise ValueError(
                f"Docket.docket_id must use the '{_DOCKET_ID_PREFIX}' prefix."
            )
        if not isinstance(self.target, str) or not self.target.strip():
            raise ValueError("Docket.target is required.")
        _check_refs("member_evidence_ids", self.member_evidence_ids)
        _check_refs("source_ids", self.source_ids)
        _check_refs("unresolved", self.unresolved)
        _check_refs("derived_output_ids", self.derived_output_ids)
        if type(self.revision) is not int or self.revision < 1:
            raise ValueError("Docket.revision must be an integer >= 1.")
        if self.retrieval_context_id is not None and (
            not isinstance(self.retrieval_context_id, str)
            or not self.retrieval_context_id.strip()
        ):
            raise ValueError(
                "Docket.retrieval_context_id must be a non-empty id when provided."
            )
        if self.parent_docket_id is not None:
            if not isinstance(self.parent_docket_id, str) or not self.parent_docket_id.strip():
                raise ValueError(
                    "Docket.parent_docket_id must be a non-empty id when provided."
                )
            if self.parent_docket_id == self.docket_id:
                raise ValueError(
                    "Docket.parent_docket_id must not reference the Docket itself."
                )