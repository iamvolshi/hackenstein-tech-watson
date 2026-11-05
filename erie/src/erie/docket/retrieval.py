"""ERIE Docket retrieval bridge.

Connects ERIE retrieval output to ERIE Dockets:

    retrieval result
    -> Docket
    -> stored provenance node (optional)
    -> custody chain

The bridge adapts the existing retrieval surface; it does not change
retrieval behavior, ranking, matching, or scoring, and it never calls
retrieval itself. A retrieval-created Docket is a provenance compilation of
references — the evidence/source references already present in retrieval
output become Docket members and source references. Nothing is loaded from
the evidence store, no evidence content is stored, and nothing not present
in the retrieval output is synthesized.

Boundary functions:

  - :func:`create_docket_from_retrieved_refs` — explicit-references boundary
  - :func:`docket_from_retrieval_result` — adapts a real ``RetrievalResult``
  - :func:`save_docket_from_retrieval` — refs boundary plus repository save
  - :func:`evidence_id_from_reference` — deterministic, content-free id
"""

from __future__ import annotations

from collections.abc import Iterable

from erie.api.evidence import EvidenceReference
from erie.api.retrieval import RetrievalResult
from erie.docket.dockets import create_docket
from erie.docket.models import Docket
from erie.docket.repository import DocketRepository

__all__ = [
    "create_docket_from_retrieved_refs",
    "docket_from_retrieval_result",
    "evidence_id_from_reference",
    "save_docket_from_retrieval",
]


def create_docket_from_retrieved_refs(
    *,
    target: str,
    evidence_ids: Iterable[str],
    source_ids: Iterable[str] = (),
    retrieval_context_id: str | None = None,
    parent_docket_id: str | None = None,
    unresolved: Iterable[str] = (),
    derived_output_ids: Iterable[str] = (),
    allow_empty: bool = False,
) -> Docket:
    """Create a Docket from explicit retrieval references (the refs boundary).

    Delegates to :func:`erie.docket.dockets.create_docket` with identical
    canonicalization and identity rules. Retrieval behavior is untouched:
    this function receives references, it does not retrieve.
    """
    return create_docket(
        target,
        evidence_ids,
        source_ids=source_ids,
        retrieval_context_id=retrieval_context_id,
        parent_docket_id=parent_docket_id,
        unresolved=unresolved,
        derived_output_ids=derived_output_ids,
        allow_empty=allow_empty,
    )


def evidence_id_from_reference(reference: EvidenceReference) -> str:
    """Deterministic, content-free evidence id from an evidence reference.

    The retrieval surface identifies evidence records by
    :class:`~erie.api.evidence.EvidenceReference` (source id, location,
    acquired at). This maps that stable anchor to the string id a Docket
    member reference needs. The id is derived from the reference only —
    never from evidence content — so it costs no store access and carries no
    content.

    A source id or location containing the ``|`` field separator is
    rejected: the id concatenates those free-text fields with it, so a
    separator inside a field would make two different references produce
    one id. The error is raised eagerly here, where the components are
    known, rather than silently mis-deriving the id that docket identity
    and custody chains are built from.
    """
    if not isinstance(reference, EvidenceReference):
        raise TypeError(
            "evidence_id_from_reference requires an EvidenceReference."
        )
    if "|" in reference.source_id or "|" in reference.location:
        raise ValueError(
            "EvidenceReference source_id and location must not contain "
            f"'|': {reference.source_id!r}, {reference.location!r}."
        )
    return (
        f"{reference.source_id}|{reference.location}|"
        f"{reference.acquired_at.isoformat()}"
    )


def docket_from_retrieval_result(
    result: RetrievalResult,
    *,
    parent_docket_id: str | None = None,
    derived_output_ids: Iterable[str] = (),
    unresolved: Iterable[str] = (),
    allow_empty: bool = False,
) -> Docket:
    """Adapt a real :class:`~erie.api.retrieval.RetrievalResult` into a Docket.

    Mapping (nothing not present in the result is synthesized):

    - ``result.query`` -> Docket target (normalized as Docket creation does)
    - each evidence reference -> member evidence id
      (:func:`evidence_id_from_reference`)
    - each evidence reference's ``source_id`` -> source reference
    - ``parent_docket_id`` / ``derived_output_ids`` / ``unresolved`` only
      when the caller supplies them
    - ``retrieval_context_id`` stays unset — the current retrieval surface
      does not carry a stable context id

    Evidence and source ids come from references already in hand; the adapter
    never loads the evidence store and never stores evidence content.
    """
    if not isinstance(result, RetrievalResult):
        raise TypeError("docket_from_retrieval_result requires a RetrievalResult.")

    evidence_ids = [
        evidence_id_from_reference(evidence.reference) for evidence in result.evidence
    ]
    source_ids = [evidence.reference.source_id for evidence in result.evidence]

    return create_docket(
        result.query,
        evidence_ids,
        source_ids=source_ids,
        parent_docket_id=parent_docket_id,
        unresolved=unresolved,
        derived_output_ids=derived_output_ids,
        allow_empty=allow_empty,
    )


def save_docket_from_retrieval(
    repository: DocketRepository,
    *,
    target: str,
    evidence_ids: Iterable[str],
    source_ids: Iterable[str] = (),
    retrieval_context_id: str | None = None,
    parent_docket_id: str | None = None,
    unresolved: Iterable[str] = (),
    derived_output_ids: Iterable[str] = (),
    allow_empty: bool = False,
) -> Docket:
    """Create a Docket from retrieval refs and save it through a repository.

    The repository boundary is the validation authority: ``save`` re-validates
    Docket model validity, identity consistency, and link validity, and
    rejects conflicts (``docket_conflict``) without overwriting. The created
    Docket is returned so callers never need to re-fetch it. Retrieval output
    is never mutated, and no retrieval dependency on file storage is created.
    """
    docket = create_docket_from_retrieved_refs(
        target=target,
        evidence_ids=evidence_ids,
        source_ids=source_ids,
        retrieval_context_id=retrieval_context_id,
        parent_docket_id=parent_docket_id,
        unresolved=unresolved,
        derived_output_ids=derived_output_ids,
        allow_empty=allow_empty,
    )
    repository.save(docket)
    return docket