"""External ERIE consumer — OCME 001 reference proof.

This module lives OUTSIDE ``src/erie`` and demonstrates that an application can
consume ERIE as an engine: it submits a real question, ERIE plans and executes
retrieval against an evidence source, evaluates sufficiency, and returns either
a supported answer or an explicit cannot-answer — always with provenance
(evidence references, a Docket, and an answer trace).

ERIE owns the cognition sequence. ``erie.application.execute_question`` composes
the whole path (target, plan, retrieval run, binding, sufficiency,
understanding, readiness, draft, rendered answer, trace, docket), so this
consumer owns only what belongs to an application:

- which evidence source to use (an adapter over a store, or a real provider),
- its presentation of the result (the ``Answer`` record and the CLI).

It reads the result surface — ``state``, ``text``, ``supporting_evidence``,
``retrieved_evidence``, ``source_references``, ``evidence_ids``,
``unresolved_gaps``, ``retrieval_failures``, and the trace/docket ids — and
never walks retrieval steps or candidate internals to reassemble them.

It imports only public ERIE surfaces:

- ``erie.api`` contracts (EvidenceStore, Evidence, EvidenceReference)
- ``erie.application`` the composed execution entry point
- ``erie.target.retrieval`` the adapter protocol and candidate contract
- ``erie.adapters`` first-party reference stores (MemoryEvidenceStore)
- ``erie.docket`` the canonical evidence-id derivation used by the adapter

No domain internals, no private names, no vendor SDKs.

Usage:

    python examples/erie_consumer.py ask --store evidence.json "Who signed the contract?"
    python examples/erie_consumer.py ask "Who signed the contract?"

The store file is a JSON list of records:

    [
        {
            "source_id": "acme-interview",
            "location": "transcript/42",
            "content": "Acme signed the contract on June 4.",
            "acquired_at": "2026-01-01T12:00:00",
            "asserts": "Acme signed the contract on June 4."
        }
    ]

The optional ``asserts`` string is the provider's declaration that the
record establishes the step's proposition; without it the record stays
retrieved-but-not-supporting under ERIE's sufficiency contract (OCME 032).
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from erie.adapters import MemoryEvidenceStore
from erie.api.evidence import Evidence, EvidenceReference, EvidenceStore
from erie.application import execute_question
from erie.docket import evidence_id_from_reference
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalAdapter,
    RetrievalStep,
    canonical_candidate_id,
)

__all__ = [
    "Answer",
    "ERIEAnswerEngine",
    "EvidenceView",
    "StoreRetrievalAdapter",
    "load_assertions",
    "main",
]

MAX_CANDIDATES_PER_STEP = 5


@dataclass(frozen=True)
class EvidenceView:
    """One evidence candidate, as this application displays it.

    A flat reading of the candidate ERIE returned: which evidence record it
    is, which source it came from, the excerpt the provider supplied, the
    provider's own provenance string, and what kind of evidence it was
    expected to be. No field is derived by this consumer.
    """

    candidate_id: str
    source_reference: str
    content_reference: str
    excerpt: str
    provenance: str
    evidence_kind: str

    @classmethod
    def of(cls, candidate: EvidenceCandidate) -> "EvidenceView":
        return cls(
            candidate_id=candidate.candidate_id,
            source_reference=candidate.source_reference,
            content_reference=candidate.content_reference,
            excerpt=candidate.excerpt,
            provenance=candidate.provenance,
            evidence_kind=candidate.evidence_kind,
        )


@dataclass(frozen=True)
class Answer:
    """The consumer's presentation of one ERIE execution.

    Every value is read from the execution ERIE returned. ``provider_failures``
    carries ERIE's FAILED retrieval-step messages and is empty whenever
    retrieval merely found nothing — so a broken provider is always
    distinguishable from honest "evidence says no".

    ``evidence`` is the evidence behind the answer and ``retrieved_evidence``
    everything retrieval turned up, including items that did not support the
    answer; both come straight off the result surface.
    """

    question: str
    state: str
    readiness: str
    text: str
    docket_id: str
    source_references: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    unresolved_gaps: tuple[str, ...]
    answer_id: str
    trace_id: str
    provider_failures: tuple[str, ...] = ()
    evidence: tuple[EvidenceView, ...] = ()
    retrieved_evidence: tuple[EvidenceView, ...] = ()


class StoreRetrievalAdapter:
    """Bridges ERIE's ``RetrievalAdapter`` protocol to a public ``EvidenceStore``.

    This is the single integration seam an external consumer owns: it turns
    retrieval steps into source queries and source records into evidence
    candidates. ERIE owns identity, provenance linkage, and sufficiency.

    Store records may carry an optional ``asserts`` claim string — the
    provider's declaration that the record establishes the step's
    proposition (OCME 032's sufficiency contract).  The adapter passes the
    declaration through as candidate metadata, keying it by the same
    canonical evidence id the store query produced; it never invents one.
    """

    def __init__(
        self,
        store: EvidenceStore,
        assertions: dict[str, str] | None = None,
    ) -> None:
        self._store = store
        self._assertions = dict(assertions or {})

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        # Honest relevance policy: only tokens specific enough to identify
        # evidence are queried; generic short tokens match everything and
        # would feed ERIE meaningless bindings. A production adapter would
        # use embeddings or an index here — the seam, not the policy, is
        # what ERIE prescribes.
        terms = tuple(term for term in step.query_terms if len(term) >= 4)
        queries: list[str] = []
        if terms:
            queries.append(" ".join(terms))
            queries.extend(terms)
        elif step.evidence_description:
            queries.append(step.evidence_description)

        seen: dict[str, Evidence] = {}
        assertions: dict[str, str] = {}
        for query in queries:
            for evidence in self._store.find(query):
                key = evidence_id_from_reference(evidence.reference)
                if key not in seen:
                    seen[key] = evidence
                    assertions[key] = self._assertions.get(key, "")
            if len(seen) >= MAX_CANDIDATES_PER_STEP:
                break

        candidates: list[EvidenceCandidate] = []
        for evidence in list(seen.values())[:MAX_CANDIDATES_PER_STEP]:
            key = evidence_id_from_reference(evidence.reference)
            metadata: dict[str, Any] = {"evidence": evidence}
            assertion = assertions.get(key, "")
            if assertion:
                metadata["asserts"] = assertion
            candidates.append(
                EvidenceCandidate(
                    candidate_id=canonical_candidate_id(
                        step.step_id,
                        evidence.reference.source_id,
                        key,
                    ),
                    target_id=step.target_id,
                    plan_id=step.plan_id,
                    step_id=step.step_id,
                    source_reference=evidence.reference.source_id,
                    content_reference=key,
                    excerpt=evidence.content,
                    evidence_kind=step.expected_evidence_kind,
                    retrieval_mode=step.mode.value,
                    matched_terms=step.query_terms,
                    provenance="evidence_store",
                    metadata=metadata,
                )
            )
        return candidates


class ERIEAnswerEngine:
    """Thin external wrapper around ERIE's application execution entry point.

    Picks the evidence source (a store, or any object implementing ERIE's
    ``RetrievalAdapter`` protocol such as a real provider), asks ERIE, and
    presents the result. The cognition sequence itself is ERIE's:
    ``erie.application.execute_question`` composes it, so this class contains
    no retrieval, sufficiency, readiness, rendering, or provenance logic.
    """

    def __init__(
        self,
        store: EvidenceStore | None = None,
        retrieval_adapter: RetrievalAdapter | None = None,
        assertions: dict[str, str] | None = None,
    ) -> None:
        if retrieval_adapter is None:
            if store is None:
                raise ValueError(
                    "An evidence store or a retrieval adapter is required."
                )
            retrieval_adapter = StoreRetrievalAdapter(store, assertions=assertions)
        self._adapter: RetrievalAdapter = retrieval_adapter

    def ask(self, question: str) -> Answer:
        execution = execute_question(str(question).strip(), self._adapter)

        return Answer(
            question=execution.question,
            state=execution.state.value,
            readiness=execution.readiness_state.value,
            text=execution.text,
            docket_id=execution.docket_id,
            source_references=execution.source_references,
            evidence_ids=execution.evidence_ids,
            unresolved_gaps=execution.unresolved_gaps,
            answer_id=execution.answer_id,
            trace_id=execution.trace_id,
            provider_failures=execution.retrieval_failures,
            evidence=tuple(
                EvidenceView.of(candidate)
                for candidate in execution.supporting_evidence
            ),
            retrieved_evidence=tuple(
                EvidenceView.of(candidate)
                for candidate in execution.retrieved_evidence
            ),
        )


def load_evidence_store(path: str | None) -> EvidenceStore:
    """Load the consumer's evidence into a public in-memory store."""
    store: EvidenceStore = MemoryEvidenceStore()
    if not path:
        return store

    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Evidence file must contain a JSON list of records.")
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each evidence record must be a JSON object.")
        try:
            source_id = record["source_id"]
            location = record["location"]
            content = record["content"]
        except KeyError as missing:
            raise ValueError(
                f"Evidence record is missing required field: {missing}."
            ) from None
        acquired_at = datetime.fromisoformat(
            record.get("acquired_at", "1970-01-01T00:00:00")
        )
        store.put(
            Evidence(
                content=str(content),
                reference=EvidenceReference(
                    source_id=str(source_id),
                    location=str(location),
                    acquired_at=acquired_at,
                ),
            )
        )
    return store


def load_assertions(path: str | None) -> dict[str, str]:
    """The per-record ``asserts`` declarations in a store file.

    Keyed by the same canonical evidence id the store adapter derives, so
    :class:`StoreRetrievalAdapter` can pass each declaration through as
    candidate metadata.  Records without a non-empty ``asserts`` string
    contribute nothing — the loader never invents support.
    """
    if not path:
        return {}
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Evidence file must contain a JSON list of records.")
    assertions: dict[str, str] = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        asserts = record.get("asserts")
        if not (isinstance(asserts, str) and asserts.strip()):
            continue
        try:
            source_id = record["source_id"]
            location = record["location"]
        except KeyError:
            continue
        acquired_at = datetime.fromisoformat(
            record.get("acquired_at", "1970-01-01T00:00:00")
        )
        reference = EvidenceReference(
            source_id=str(source_id),
            location=str(location),
            acquired_at=acquired_at,
        )
        assertions[evidence_id_from_reference(reference)] = asserts
    return assertions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="erie_consumer",
        description="Ask ERIE a question; receive a supported or cannot answer.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    ask = commands.add_parser("ask", help="Submit a question to ERIE.")
    ask.add_argument("--store", default="", help="Optional JSON evidence file.")
    ask.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")
    ask.add_argument("question", nargs="+", help="The question to investigate.")
    args = parser.parse_args(argv)

    engine = ERIEAnswerEngine(
        load_evidence_store(args.store),
        assertions=load_assertions(args.store),
    )
    result = engine.ask(" ".join(args.question))
    print(json.dumps(asdict(result), indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
