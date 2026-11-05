"""ERIE Docket composition.

``create_docket`` assembles an immutable Docket from a retrieval/evidence
selection. It is pure: it canonicalizes references, derives the deterministic
Docket id, and returns the immutable model. It never retrieves evidence inside
the constructor, never mutates evidence, and never touches ERIE stores —
storage and revision history are later OCMEs.
"""

from __future__ import annotations

from collections.abc import Iterable

from erie.docket.exceptions import DocketCompositionError
from erie.docket.identity import canonical_docket_id
from erie.docket.models import Docket

__all__ = ["create_docket"]


def _canonicalize(ids: Iterable[str], what: str) -> tuple[str, ...]:
    raw = tuple(str(i).strip() for i in ids)
    if any(not i for i in raw):
        raise DocketCompositionError(
            f"{what} must be non-empty reference ids."
        )
    return tuple(sorted(set(raw)))


def create_docket(
    target: str,
    evidence_ids: Iterable[str],
    source_ids: Iterable[str] = (),
    retrieval_context_id: str | None = None,
    parent_docket_id: str | None = None,
    unresolved: Iterable[str] = (),
    derived_output_ids: Iterable[str] = (),
    *,
    allow_empty: bool = False,
) -> Docket:
    """Create an immutable Docket from a retrieval/evidence selection.

    Member, source, unresolved, and derived-output ids are canonicalized
    (trimmed, deduplicated, sorted). The Docket id is derived deterministically
    from the target, the canonical member set, the context, the parent, and
    revision 1. An empty member set is rejected unless ``allow_empty`` is set,
    which permits an explicit no-support Docket.
    """
    normalized_target = str(target).lower().strip()
    if not normalized_target:
        raise DocketCompositionError(
            "A Docket requires a non-empty retrieval target."
        )

    members = _canonicalize(evidence_ids, "Member evidence ids")
    if not members and not allow_empty:
        raise DocketCompositionError(
            "A Docket requires at least one member evidence id; pass "
            "allow_empty=True to compose an explicit no-support Docket."
        )

    sources = _canonicalize(source_ids, "Source ids")
    unresolved_areas = _canonicalize(unresolved, "Unresolved references")
    derived_outputs = _canonicalize(derived_output_ids, "Derived output ids")

    if retrieval_context_id is not None and not str(retrieval_context_id).strip():
        raise DocketCompositionError(
            "retrieval_context_id must be a non-empty id when provided."
        )
    if parent_docket_id is not None and not str(parent_docket_id).strip():
        raise DocketCompositionError(
            "parent_docket_id must be a non-empty id when provided."
        )

    docket_id = canonical_docket_id(
        normalized_target,
        members,
        retrieval_context_id=retrieval_context_id,
        parent_docket_id=parent_docket_id,
        revision=1,
    )

    return Docket(
        docket_id=docket_id,
        target=normalized_target,
        member_evidence_ids=members,
        source_ids=sources,
        retrieval_context_id=retrieval_context_id,
        parent_docket_id=parent_docket_id,
        unresolved=unresolved_areas,
        derived_output_ids=derived_outputs,
        revision=1,
    )