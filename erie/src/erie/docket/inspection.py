"""Narrow ERIE inspection API for Docket-backed answers.

Answers reference the Docket that compiled their evidence
(:class:`~erie.docket.answers.DocketedAnswer`). This module is the single
read-only boundary that turns that reference into an accountable provenance
view:

    DocketedAnswer
    -> Docket ID
    -> Docket repository
    -> Docket
    -> custody chain
    -> source/evidence/parent/output/unresolved refs

Inspection is reference-only lookup. It never creates, never saves, never
infers, never corrects, never ranks, and never decides. The answer, the
Docket, and the repository are never mutated; the custody chain is computed
and returned, never stored. No evidence content, source content, report
content, or rendered explanation is loaded or embedded — the view carries
reference ids only.

A missing Docket is a broken provenance reference: inspection fails clearly
with :class:`~erie.docket.exceptions.DocketNotFoundError` rather than
degrading to an answer-only view.
"""

from __future__ import annotations

from dataclasses import dataclass

from erie.api.intelligence import InferenceResult
from erie.docket.answers import DocketedAnswer
from erie.docket.custody import (
    DocketCustodyChain,
    build_docket_lineage_chain,
    validate_docket_custody_chain,
)
from erie.docket.exceptions import DocketNotFoundError, DocketValidationError
from erie.docket.identity import is_docket_id
from erie.docket.models import Docket
from erie.docket.repository import DocketRepository

__all__ = ["DocketedAnswerProvenance", "inspect_docketed_answer"]


@dataclass(frozen=True)
class DocketedAnswerProvenance:
    """Reference-only provenance view behind a Docket-backed answer.

    ``answer`` is the original :class:`InferenceResult`, untouched. ``docket``
    is the Docket the answer references, loaded from the repository.
    ``custody_chain`` is the computed lineage view of that Docket. No evidence
    or source content is embedded anywhere in this view.
    """

    answer: InferenceResult
    docket_id: str
    docket: Docket
    custody_chain: DocketCustodyChain

    def __post_init__(self) -> None:
        if not isinstance(self.answer, InferenceResult):
            raise TypeError(
                "DocketedAnswerProvenance requires an InferenceResult answer."
            )
        if not is_docket_id(self.docket_id):
            raise ValueError(
                f"docket_id must be a valid '{'docket_'}' id: {self.docket_id!r}."
            )
        if not isinstance(self.docket, Docket):
            raise TypeError("DocketedAnswerProvenance requires a Docket.")
        if self.docket.docket_id != self.docket_id:
            raise ValueError(
                "Referenced Docket id must match the loaded Docket's id: "
                f"{self.docket_id!r} != {self.docket.docket_id!r}."
            )
        if not isinstance(self.custody_chain, DocketCustodyChain):
            raise TypeError(
                "DocketedAnswerProvenance requires a DocketCustodyChain."
            )


def inspect_docketed_answer(
    docketed_answer: DocketedAnswer,
    repository: DocketRepository,
) -> DocketedAnswerProvenance:
    """Inspect the provenance path behind a Docket-backed answer.

    Validates the reference shape before any lookup, loads the referenced
    Docket (failing clearly when absent), computes its lineage custody chain
    through the existing traversal, validates the chain, and returns a
    reference-only provenance view. Read-only: nothing is created, saved,
    attached, or mutated.
    """
    if not isinstance(docketed_answer, DocketedAnswer):
        raise TypeError("inspect_docketed_answer requires a DocketedAnswer.")
    if not isinstance(repository, DocketRepository):
        raise TypeError("inspect_docketed_answer requires a DocketRepository.")
    if not is_docket_id(docketed_answer.docket_id):
        raise ValueError(
            "docket_id must be a valid 'docket_' id: "
            f"{docketed_answer.docket_id!r}."
        )

    docket = repository.get(docketed_answer.docket_id)
    if docket is None:
        raise DocketNotFoundError(
            f"Referenced Docket {docketed_answer.docket_id!r} is not in the "
            "repository — broken provenance reference."
        )

    custody_chain = build_docket_lineage_chain(docketed_answer.docket_id, repository)
    result = validate_docket_custody_chain(custody_chain)
    if not result.valid:
        codes = ", ".join(issue.code for issue in result.issues)
        raise DocketValidationError(
            f"custody chain for Docket {docketed_answer.docket_id!r} is invalid "
            f"({codes})."
        )

    return DocketedAnswerProvenance(
        answer=docketed_answer.answer,
        docket_id=docketed_answer.docket_id,
        docket=docket,
        custody_chain=custody_chain,
    )