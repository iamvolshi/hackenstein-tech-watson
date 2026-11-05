"""Answer trace export boundary — provenance paths for rendered answers.

ERIE-013 exports the provenance path of a :class:`RenderedAnswer` for
downstream applications that need to inspect why an answer was allowed,
what supported it, and which trace/source references are attached.

The export reads **only** the rendered answer.  It adds no claims, no
support, and no application-specific logic.  All IDs are deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from erie.target.retrieval.identity import (
    ATEXP_PREFIX,
    canonical_answer_trace_export_id,
)
from erie.target.retrieval.rendering import (
    RenderedAnswer,
    RenderedAnswerState,
)

__all__ = [
    "ATEXP_PREFIX",
    "AnswerTraceExport",
    "AnswerTraceExportState",
    "answer_trace_export_from_record",
    "answer_trace_export_to_record",
    "canonical_answer_trace_export_id",
    "export_answer_trace",
]


class AnswerTraceExportState(StrEnum):
    """Export state — same meaning as ``RenderedAnswerState``."""

    ANSWERED = "answered"
    CANNOT_ANSWER = "cannot_answer"
    NO_ACTION = "no_action"


_STATE_MAP: dict[RenderedAnswerState, AnswerTraceExportState] = {
    RenderedAnswerState.ANSWERED: AnswerTraceExportState.ANSWERED,
    RenderedAnswerState.CANNOT_ANSWER: AnswerTraceExportState.CANNOT_ANSWER,
    RenderedAnswerState.NO_ACTION: AnswerTraceExportState.NO_ACTION,
}


@dataclass(frozen=True)
class AnswerTraceExport:
    """Deterministic provenance export for one rendered answer."""

    export_id: str
    answer_id: str
    draft_id: str
    packet_id: str
    retrieval_seed_id: str
    target_id: str
    understanding_report_id: str
    state: AnswerTraceExportState
    text: str
    source_refs: tuple[str, ...]
    trace_refs: tuple[str, ...]
    fragment_ids: tuple[str, ...]
    cannot_answer_reason_ids: tuple[str, ...]
    reason: str


# ─── public entry point ─────────────────────────────────────────────────


def export_answer_trace(answer: RenderedAnswer) -> AnswerTraceExport:
    """Export the provenance path of a rendered answer.

    The export preserves the answer's identity chain, references, and text
    exactly as rendered.  It does not add, remove, or transform anything.
    """
    if answer is None:
        raise ValueError("Cannot export answer trace from None.")

    export_state = _STATE_MAP[answer.state]
    export_id = canonical_answer_trace_export_id(
        answer.answer_id, export_state.value
    )

    return AnswerTraceExport(
        export_id=export_id,
        answer_id=answer.answer_id,
        draft_id=answer.draft_id,
        packet_id=answer.packet_id,
        retrieval_seed_id=answer.retrieval_seed_id,
        target_id=answer.target_id,
        understanding_report_id=answer.understanding_report_id,
        state=export_state,
        text=answer.text,
        source_refs=answer.source_refs,
        trace_refs=answer.trace_refs,
        fragment_ids=answer.fragment_ids,
        cannot_answer_reason_ids=answer.cannot_answer_reason_ids,
        reason=answer.reason,
    )


# ─── serialization ──────────────────────────────────────────────────────


def _string_list(
    record: Mapping[str, object], name: str
) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list):
        raise ValueError(f"export record {name} must be a list of strings.")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"export record {name} must contain only strings.")
    return tuple(value)


def answer_trace_export_to_record(export: AnswerTraceExport) -> dict[str, Any]:
    """Serialize an AnswerTraceExport into a deterministic record."""
    if not isinstance(export, AnswerTraceExport):
        raise ValueError(
            "answer_trace_export_to_record requires an AnswerTraceExport."
        )
    return {
        "export_id": export.export_id,
        "answer_id": export.answer_id,
        "draft_id": export.draft_id,
        "packet_id": export.packet_id,
        "retrieval_seed_id": export.retrieval_seed_id,
        "target_id": export.target_id,
        "understanding_report_id": export.understanding_report_id,
        "state": export.state.value,
        "text": export.text,
        "source_refs": list(export.source_refs),
        "trace_refs": list(export.trace_refs),
        "fragment_ids": list(export.fragment_ids),
        "cannot_answer_reason_ids": list(export.cannot_answer_reason_ids),
        "reason": export.reason,
    }


def answer_trace_export_from_record(
    record: Mapping[str, object],
) -> AnswerTraceExport:
    """Rebuild an AnswerTraceExport from a persisted record.

    Every epistemic field (identity ids, state, text, reason) is
    required: a record without one is malformed history and fails
    loudly instead of being silently reconstructed with a default
    value (OCME 015).
    """
    if not isinstance(record, Mapping):
        raise ValueError("an answer trace export record must be an object.")

    def required(name: str) -> str:
        value = record.get(name)
        if not isinstance(value, str):
            raise ValueError(f"trace record {name} must be a string.")
        return value

    state_value = record.get("state")
    if not isinstance(state_value, str):
        raise ValueError("trace record state must be a string.")
    return AnswerTraceExport(
        export_id=required("export_id"),
        answer_id=required("answer_id"),
        draft_id=required("draft_id"),
        packet_id=required("packet_id"),
        retrieval_seed_id=required("retrieval_seed_id"),
        target_id=required("target_id"),
        understanding_report_id=required("understanding_report_id"),
        state=AnswerTraceExportState(state_value),
        text=required("text"),
        source_refs=_string_list(record, "source_refs"),
        trace_refs=_string_list(record, "trace_refs"),
        fragment_ids=_string_list(record, "fragment_ids"),
        cannot_answer_reason_ids=_string_list(
            record, "cannot_answer_reason_ids"
        ),
        reason=required("reason"),
    )
