"""MCP result projection — the explicit wire contract for ``erie.ask``.

This module owns the mapping from ERIE's application result
(:class:`erie.application.QuestionExecution`) to the structured MCP tool
result. It is a deliberate projection, not ``dataclasses.asdict``: every
field below is an already-established application-facing value, reviewed
as the tool's public output schema.

The projection never fabricates epistemic values and never re-derives
identities: what ERIE concluded, cited, could not support, or could not
retrieve is carried across the wire exactly as the application boundary
produced it.
"""

from __future__ import annotations

from typing import TypedDict

from erie.application import QuestionExecution
from erie.target.retrieval import EvidenceCandidate

__all__ = [
    "CriterionSupportView",
    "EvidenceView",
    "QuestionExecutionView",
    "project_execution",
]


class EvidenceView(TypedDict):
    """One evidence candidate as the MCP tool reports it."""

    candidate_id: str
    content_reference: str
    source_reference: str
    excerpt: str
    provenance: str
    evidence_kind: str


class CriterionSupportView(TypedDict):
    """One criterion's outcome as the MCP tool reports it."""

    criterion_id: str
    description: str
    state: str
    evidence_ids: list[str]
    missing_evidence: list[str]
    unresolved_reason: str


class QuestionExecutionView(TypedDict):
    """The structured result of the ``erie.ask`` tool.

    Field names mirror the application-facing result surface exactly; every
    value is read from the execution, never invented.
    """

    question: str
    state: str
    readiness_state: str
    text: str
    target_id: str
    answer_id: str
    trace_id: str
    docket_id: str
    source_references: list[str]
    evidence_ids: list[str]
    supporting_evidence: list[EvidenceView]
    retrieved_evidence: list[EvidenceView]
    criterion_support: list[CriterionSupportView]
    unresolved_gaps: list[str]
    retrieval_failures: list[str]


def _evidence_view(candidate: EvidenceCandidate) -> EvidenceView:
    """Read one application candidate into the wire view.

    The candidate is ERIE's own object; every field is copied, none derived.
    """
    return EvidenceView(
        candidate_id=candidate.candidate_id,
        content_reference=candidate.content_reference,
        source_reference=candidate.source_reference,
        excerpt=candidate.excerpt,
        provenance=candidate.provenance,
        evidence_kind=candidate.evidence_kind,
    )


def project_execution(execution: QuestionExecution) -> QuestionExecutionView:
    """Project a :class:`QuestionExecution` onto the MCP tool result shape."""
    return QuestionExecutionView(
        question=execution.question,
        state=execution.state.value,
        readiness_state=execution.readiness_state.value,
        text=execution.text,
        target_id=execution.target_id,
        answer_id=execution.answer_id,
        trace_id=execution.trace_id,
        docket_id=execution.docket_id,
        source_references=list(execution.source_references),
        evidence_ids=list(execution.evidence_ids),
        supporting_evidence=[
            _evidence_view(candidate)
            for candidate in execution.supporting_evidence
        ],
        retrieved_evidence=[
            _evidence_view(candidate)
            for candidate in execution.retrieved_evidence
        ],
        criterion_support=[
            CriterionSupportView(
                criterion_id=support.criterion_id,
                description=support.description,
                state=support.state.value,
                evidence_ids=[
                    candidate.content_reference
                    for candidate in support.supporting_evidence
                ],
                missing_evidence=list(support.missing_evidence),
                unresolved_reason=support.unresolved_reason,
            )
            for support in execution.criterion_support
        ],
        unresolved_gaps=list(execution.unresolved_gaps),
        retrieval_failures=list(execution.retrieval_failures),
    )
