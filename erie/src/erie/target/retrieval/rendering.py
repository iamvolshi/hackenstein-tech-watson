"""Final answer rendering boundary — deterministic, draft-gated output.

ERIE-012 renders a final answer object from a :class:`SupportedAnswerDraft`.
The renderer is downstream of support: it reads only the draft.  It never
reaches back into raw retrieval artifacts, plans, runs, bindings,
sufficiency reports, understanding reports, seeds, or packets to invent
support.

If the draft is ``DRAFT_READY`` the answer text is a deterministic joining
of fragment text.  If the draft is blocked the renderer produces a compact
cannot-answer text from the draft's cannot-answer reasons.  If the draft is
``NO_ACTION`` the renderer produces a compact no-action message.

This module does not invoke a model, does not summarize raw evidence, and
does not mutate the draft.  All IDs are deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from erie.target.retrieval.draft import (
    SupportedAnswerDraft,
    SupportedAnswerDraftState,
)
from erie.target.retrieval.identity import (
    RANS_PREFIX,
    canonical_rendered_answer_id,
)

__all__ = [
    "RANS_PREFIX",
    "RenderedAnswer",
    "RenderedAnswerState",
    "canonical_rendered_answer_id",
    "render_supported_answer",
    "rendered_answer_from_record",
    "rendered_answer_to_record",
]

_NO_FRAGMENTS_REASON = "Draft was ready but contained no supported fragments."
_CANNOT_ANSWER_PREFIX = "Cannot answer from the available evidence:"
_NO_ACTION_TEXT = "No answer action is available."


class RenderedAnswerState(StrEnum):
    """Whether a final answer was rendered, refused, or not applicable."""

    ANSWERED = "answered"
    CANNOT_ANSWER = "cannot_answer"
    NO_ACTION = "no_action"


@dataclass(frozen=True)
class RenderedAnswer:
    """A deterministic final answer rendered only from a supported draft."""

    answer_id: str
    draft_id: str
    packet_id: str
    retrieval_seed_id: str
    target_id: str
    understanding_report_id: str
    state: RenderedAnswerState
    text: str
    source_refs: tuple[str, ...]
    trace_refs: tuple[str, ...]
    fragment_ids: tuple[str, ...]
    cannot_answer_reason_ids: tuple[str, ...]
    reason: str


# ─── text rendering ─────────────────────────────────────────────────────


def _render_ready_text(draft: SupportedAnswerDraft) -> str:
    """Join fragment text deterministically — no paraphrase, no embellishment."""
    return "\n".join(fragment.text for fragment in draft.fragments)


def _render_blocked_text(draft: SupportedAnswerDraft) -> str:
    """Render a compact cannot-answer message from cannot-answer reasons."""
    reasons = [
        reason.reason
        for reason in draft.cannot_answer_reasons
        if reason.reason
    ]
    if reasons:
        joined = "; ".join(reasons)
        return f"{_CANNOT_ANSWER_PREFIX} {joined}"
    if draft.reason:
        return f"{_CANNOT_ANSWER_PREFIX} {draft.reason}"
    return _CANNOT_ANSWER_PREFIX.rstrip(":").strip() + "."


# ─── reference collection ───────────────────────────────────────────────


def _ready_refs(
    draft: SupportedAnswerDraft,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Collect sorted, de-duplicated source and trace refs from fragments."""
    sources: set[str] = set()
    traces: set[str] = set()
    for fragment in draft.fragments:
        sources.update(fragment.source_references)
        traces.update(fragment.trace_references)
    return tuple(sorted(sources)), tuple(sorted(traces))


def _blocked_refs(
    draft: SupportedAnswerDraft,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Collect sorted, de-duplicated source and trace refs from reasons."""
    sources: set[str] = set()
    traces: set[str] = set()
    for reason in draft.cannot_answer_reasons:
        sources.update(reason.source_references)
        traces.update(reason.trace_references)
    return tuple(sorted(sources)), tuple(sorted(traces))


# ─── public entry point ─────────────────────────────────────────────────


def render_supported_answer(
    draft: SupportedAnswerDraft,
) -> RenderedAnswer:
    """Render a final answer object from a supported answer draft.

    - ``DRAFT_READY`` with fragments → ``ANSWERED`` with joined fragment text.
    - ``DRAFT_READY`` with no fragments → ``CANNOT_ANSWER`` (no fabrication).
    - Blocked states → ``CANNOT_ANSWER`` with deterministic refusal text.
    - ``NO_ACTION`` → ``NO_ACTION`` with a compact message.

    The renderer receives only the draft and never mutates it.
    """
    if draft is None:
        raise ValueError("Cannot render supported answer from None.")

    state = draft.state
    if state == SupportedAnswerDraftState.DRAFT_READY and draft.fragments:
        answer_state = RenderedAnswerState.ANSWERED
        text = _render_ready_text(draft)
        source_refs, trace_refs = _ready_refs(draft)
        reason = ""
    elif state == SupportedAnswerDraftState.DRAFT_READY:
        answer_state = RenderedAnswerState.CANNOT_ANSWER
        text = f"{_CANNOT_ANSWER_PREFIX} {_NO_FRAGMENTS_REASON}"
        source_refs, trace_refs = _ready_refs(draft)
        if not source_refs:
            source_refs = draft.required_source_references
        if not trace_refs:
            trace_refs = draft.required_trace_ids
        reason = _NO_FRAGMENTS_REASON
    elif state == SupportedAnswerDraftState.NO_ACTION:
        answer_state = RenderedAnswerState.NO_ACTION
        text = _NO_ACTION_TEXT
        source_refs = draft.required_source_references
        trace_refs = draft.required_trace_ids
        reason = draft.reason
    else:
        answer_state = RenderedAnswerState.CANNOT_ANSWER
        text = _render_blocked_text(draft)
        source_refs, trace_refs = _blocked_refs(draft)
        if not source_refs:
            source_refs = draft.required_source_references
        if not trace_refs:
            trace_refs = draft.required_trace_ids
        reason = draft.reason

    answer_id = canonical_rendered_answer_id(draft.draft_id, answer_state.value)

    return RenderedAnswer(
        answer_id=answer_id,
        draft_id=draft.draft_id,
        packet_id=draft.packet_id,
        retrieval_seed_id=draft.seed_id,
        target_id=draft.target_id,
        understanding_report_id=draft.understanding_report_id,
        state=answer_state,
        text=text,
        source_refs=source_refs,
        trace_refs=trace_refs,
        fragment_ids=tuple(f.fragment_id for f in draft.fragments),
        cannot_answer_reason_ids=tuple(
            r.reason_id for r in draft.cannot_answer_reasons
        ),
        reason=reason,
    )


# ─── serialization ──────────────────────────────────────────────────────


def _string_list(
    record: Mapping[str, object], name: str
) -> tuple[str, ...]:
    value = record.get(name)
    if not isinstance(value, list):
        raise ValueError(f"answer record {name} must be a list of strings.")
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"answer record {name} must contain only strings.")
    return tuple(value)


def rendered_answer_to_record(answer: RenderedAnswer) -> dict[str, Any]:
    """Serialize a RenderedAnswer into a deterministic record."""
    if not isinstance(answer, RenderedAnswer):
        raise ValueError(
            "rendered_answer_to_record requires a RenderedAnswer."
        )
    return {
        "answer_id": answer.answer_id,
        "draft_id": answer.draft_id,
        "packet_id": answer.packet_id,
        "retrieval_seed_id": answer.retrieval_seed_id,
        "target_id": answer.target_id,
        "understanding_report_id": answer.understanding_report_id,
        "state": answer.state.value,
        "text": answer.text,
        "source_refs": list(answer.source_refs),
        "trace_refs": list(answer.trace_refs),
        "fragment_ids": list(answer.fragment_ids),
        "cannot_answer_reason_ids": list(answer.cannot_answer_reason_ids),
        "reason": answer.reason,
    }


def _required_string(record: Mapping[str, object], name: str) -> str:
    """Extract a required string field from a record.

    Reconstruction is the historical record, so an absent field is a
    malformed record — never silently defaulted to fabricated epistemic
    content (OCME 015).
    """
    value = record.get(name)
    if not isinstance(value, str):
        raise ValueError(f"answer record {name} must be a string.")
    return value


def _required_state(record: Mapping[str, object]) -> RenderedAnswerState:
    """The answer state is an epistemic fact and is never defaulted."""
    value = record.get("state")
    if not isinstance(value, str):
        raise ValueError("answer record state must be a string.")
    return RenderedAnswerState(value)


def rendered_answer_from_record(
    record: Mapping[str, object],
) -> RenderedAnswer:
    """Rebuild a RenderedAnswer from a persisted record.

    Every epistemic field (identity ids, state, text) is required: a
    record without one is malformed history and fails loudly instead of
    being silently reconstructed with a default value (OCME 015).
    """
    if not isinstance(record, Mapping):
        raise ValueError("a rendered answer record must be an object.")
    return RenderedAnswer(
        answer_id=_required_string(record, "answer_id"),
        draft_id=_required_string(record, "draft_id"),
        packet_id=_required_string(record, "packet_id"),
        retrieval_seed_id=_required_string(record, "retrieval_seed_id"),
        target_id=_required_string(record, "target_id"),
        understanding_report_id=_required_string(
            record, "understanding_report_id"
        ),
        state=_required_state(record),
        text=_required_string(record, "text"),
        source_refs=_string_list(record, "source_refs"),
        trace_refs=_string_list(record, "trace_refs"),
        fragment_ids=_string_list(record, "fragment_ids"),
        cannot_answer_reason_ids=_string_list(
            record, "cannot_answer_reason_ids"
        ),
        reason=_required_string(record, "reason"),
    )
