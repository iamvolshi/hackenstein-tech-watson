"""ERIE Docket-to-answer provenance bridge.

Attaches a Docket reference to answer/synthesis output without changing
answer semantics:

    retrieval output
    -> Docket
    -> answer references Docket

The existing answer surface is :class:`~erie.api.intelligence.InferenceResult`
— a frozen public contract exported through ``erie.api`` and the top-level
package. Rather than reshape that public model, this module wraps it in a
small frozen attachment (:class:`DocketedAnswer`) that carries the Docket id
alongside the untouched answer.

A Docket reference is provenance metadata, nothing more. It is not evidence,
not a citation, not a claim, not a confidence score, and not proof. It says
only: this output was produced from / associated with this evidence
compilation record.

The wrapper performs reference validation only. It never loads the Docket
repository, never creates a Docket, never embeds custody chains, and never
copies evidence or output content. The Docket id comes from a Docket object
already in hand or from a validated id string.
"""

from __future__ import annotations

from dataclasses import dataclass

from erie.api.intelligence import InferenceResult
from erie.docket.identity import is_docket_id
from erie.docket.models import Docket

__all__ = [
    "DocketedAnswer",
    "attach_docket_id_to_answer",
    "attach_docket_to_answer",
]


@dataclass(frozen=True)
class DocketedAnswer:
    """An answer with a Docket reference attached.

    ``answer`` is the original :class:`InferenceResult`, untouched: same
    output text, same evidence set, same claims, same ordering. ``docket_id``
    is the validated reference to the Docket that compiled the answer's
    evidence. No custody chain, no evidence content, no output content.
    """

    answer: InferenceResult
    docket_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.answer, InferenceResult):
            raise TypeError("DocketedAnswer requires an InferenceResult answer.")
        if not is_docket_id(self.docket_id):
            raise ValueError(
                f"docket_id must be a valid '{'docket_'}' id: {self.docket_id!r}."
            )


def attach_docket_id_to_answer(
    answer: InferenceResult, docket_id: str
) -> DocketedAnswer:
    """Attach a validated Docket id string to answer output.

    Reference validation only — no repository lookup, no Docket creation, no
    custody traversal. The answer object is never mutated.
    """
    return DocketedAnswer(answer=answer, docket_id=docket_id)


def attach_docket_to_answer(
    answer: InferenceResult, docket: Docket
) -> DocketedAnswer:
    """Attach a Docket object already in hand to answer output.

    The Docket must already exist (created by retrieval composition or
    supplied by the caller); nothing here creates or loads Dockets. Only the
    Docket id is attached — never its links or custody chain.
    """
    if not isinstance(docket, Docket):
        raise TypeError("attach_docket_to_answer requires a Docket.")
    return DocketedAnswer(answer=answer, docket_id=docket.docket_id)