"""ERIE — retrieval, deterministic and model-free, over the DURABLE pool.

This is the REAL ERIE engine, vendored verbatim at ``erie/`` (volshi-ai/ERIE
@ 801a9c3 — see ``erie/PROVENANCE.md``), driven through its own composed
entry point. It replaces the minimal port that used to live in this file
(v0.4).

What is real here: a question goes through ERIE's full composition —
planner derives the target and criteria from the question, a retrieval
plan is built, this adapter executes each step against the K-record
pool, the executor binds candidates to criteria, the sufficiency gate
decides whether the evidence supports the criterion, the readiness
packet gates the answer, and the render is either an answer or an
explicit cannot-answer. Every hit carries provenance (absolute day,
tick, KID, event id, author name). No model call anywhere in this
path: the planner is deterministic, the adapter is keyword match,
sufficiency is a metadata declaration (``asserts``), not a judgment.

The adapter's job, and its only job: implement ERIE's own
``RetrievalAdapter`` protocol over the durable K-record pool. The
pool is turns as dicts with content/day/tick/kid/event_id/author_name
(KATIE records expose exactly this shape). A step's query terms are
lowercased and keyword-matched against turn content words (stopwords
removed, length > 2); a match becomes an ``EvidenceCandidate`` whose
id is ERIE's canonical id for (step, source, content), whose
``evidence_kind`` is the step's expected kind, and whose metadata
carries the turn's provenance plus ``asserts`` = the turn's content
— the declaration the sufficiency gate reads.

ERIE does not verify the pool's contents. A hit is a record of
what was said, when — not a claim that it was true.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Real ERIE lives vendored in this repo. Its src/ goes first on the
# path so `import erie` finds the vendored engine, never anything
# installed site-wide.
_ROOT = Path(__file__).resolve().parents[2]
_ERIE_SRC = _ROOT / "erie" / "src"
if str(_ERIE_SRC) not in sys.path:
    sys.path.insert(0, str(_ERIE_SRC))

from erie.application.execution import execute_question  # noqa: E402
from erie.target.retrieval import EvidenceCandidate  # noqa: E402
from erie.target.retrieval.identity import canonical_candidate_id  # noqa: E402
from erie.target.retrieval.readiness import AnswerReadinessState  # noqa: E402
from erie.target.retrieval.rendering import RenderedAnswerState  # noqa: E402

_WORD = re.compile(r"[a-z0-9]+")

# Words too common to retrieve on.
_STOPWORDS = frozenset({
    "what", "when", "where", "which", "who", "whom", "whose", "why",
    "how", "does", "did", "have", "has", "been", "were", "are",
    "the", "and", "for", "you", "your", "that", "this", "with",
    "about", "there", "here", "said", "say", "tell", "know",
})


@dataclass(frozen=True)
class ErieHit:
    """One retrieved turn, with its provenance."""

    day: int
    tick: int
    text: str
    kid: str = ""
    event_id: str = ""
    author_name: str = ""


@dataclass
class ErieResult:
    """A retrieval result: hits, or an honest cannot-answer."""

    found: bool
    hits: list[ErieHit] = field(default_factory=list)

    @classmethod
    def cannot_answer(cls) -> ErieResult:
        return cls(found=False, hits=[])


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOPWORDS}


def _content_words(text: str) -> set[str]:
    """Content words of a turn: length > 2, stopwords removed."""
    return {w for w in _words(text) if len(w) > 2}


class _PoolAdapter:
    """ERIE's RetrievalAdapter, over the durable K-record pool.

    Knows nothing about targets, sufficiency, or binding — it only
    retrieves, exactly as the protocol requires.
    """

    def __init__(self, pool: list[dict]) -> None:
        self._pool = pool

    def retrieve(self, step) -> list[EvidenceCandidate]:
        terms = {t.lower() for t in step.query_terms}
        out: list[EvidenceCandidate] = []
        for turn in self._pool:
            text = str(turn.get("content", ""))
            hit = terms & _content_words(text)
            if not hit:
                continue
            source = (
                f"k-record:{turn.get('kid', '')}:{turn.get('event_id', '')}"
            )
            out.append(
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id, source, str(turn.get("event_id", ""))
                    ),
                    target_id="",
                    plan_id="",
                    step_id=step.step_id,
                    source_reference=source,
                    content_reference=str(turn.get("event_id", "")),
                    excerpt=text,
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode="keyword",
                    matched_terms=tuple(sorted(hit)),
                    provenance="k-record",
                    metadata={
                        "day": int(turn.get("day", -1)),
                        "tick": int(turn.get("tick", -1)),
                        "kid": str(turn.get("kid", "")),
                        "event_id": str(turn.get("event_id", "")),
                        "author_name": str(turn.get("author_name", "")),
                        "asserts": text,
                    },
                )
            )
        return out


class ErieRetriever:
    """ERIE retrieval port, over the durable K-record pool.

    Same contract as the minimal port it replaces: a question in, a
    supported answer or an explicit cannot-answer out. The difference
    is what runs in between — the real engine's planner, binder,
    sufficiency gate, readiness packet, and render, not a local
    keyword score.
    """

    def retrieve(
        self, *, pool: list[dict], query: str, limit: int = 3,
    ) -> ErieResult:
        """Deterministic retrieval through real ERIE. No model, no invention.

        `pool` is turns as dicts with content/day/tick (KATIE
        records expose exactly this shape — see katie.KatieRecord).
        Returns hits only when ERIE's readiness packet says READY and
        its render says ANSWERED; anything else is an explicit
        cannot-answer, with the blocker preserved on ERIE's side.
        """
        if not str(query or "").strip():
            return ErieResult.cannot_answer()
        execution = execute_question(query, _PoolAdapter(pool))
        if (
            execution.readiness.readiness_state is not AnswerReadinessState.READY
            or execution.answer.state is not RenderedAnswerState.ANSWERED
        ):
            return ErieResult.cannot_answer()
        supporting = list(execution.supporting_evidence) or list(
            execution.retrieved_evidence
        )
        scored: list[tuple[int, int, ErieHit]] = []
        for candidate in supporting:
            meta = candidate.metadata or {}
            scored.append(
                (
                    len(candidate.matched_terms),
                    int(meta.get("tick", -1)),
                    ErieHit(
                        day=int(meta.get("day", -1)),
                        tick=int(meta.get("tick", -1)),
                        text=candidate.excerpt,
                        kid=str(meta.get("kid", "")),
                        event_id=str(meta.get("event_id", "")),
                        author_name=str(meta.get("author_name", "")),
                    ),
                )
            )
        if not scored:
            return ErieResult.cannot_answer()
        scored.sort(key=lambda item: (-item[0], -item[1]))
        return ErieResult(
            found=True, hits=[hit for _, _, hit in scored[:limit]]
        )


# Backwards-compatible name: the live bot called it ErieSocket.
ErieSocket = ErieRetriever
