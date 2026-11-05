"""Consumer-side adapters for the MCP runtime tests.

Shared, deterministic retrieval adapters mirroring the patterns of
``tests/test_application_persistence.py`` so both the in-process MCP tests
and the subprocess protocol tests exercise identical consumer code.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime

from erie.api.evidence import Evidence, EvidenceReference
from erie.docket import evidence_id_from_reference
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalError,
    RetrievalStep,
    canonical_candidate_id,
)

QUESTION = "Who signed the contract?"
MEMO = "Who authored the memo?"
CONCURRENT_A = "Who signed the contract?"
CONCURRENT_B = "Who authored the memo?"
CONCURRENT_EMPTY = "Who witnessed the delivery?"
CONCURRENT_FAIL = "Who sabotaged the project?"
CONCURRENT_CRASH = "Who triggered the fault?"

SOURCE_ID = "acme-interview"
LOCATION = "transcript/42"
ACQUIRED_AT = datetime(2026, 1, 1, 12, 0, 0)
EXCERPT = "Acme signed the contract on June 4."
EVIDENCE_ID = evidence_id_from_reference(
    EvidenceReference(source_id=SOURCE_ID, location=LOCATION, acquired_at=ACQUIRED_AT)
)


def _evidence() -> Evidence:
    return Evidence(
        content=EXCERPT,
        reference=EvidenceReference(
            source_id=SOURCE_ID, location=LOCATION, acquired_at=ACQUIRED_AT
        ),
    )


def _candidate(step: RetrievalStep) -> EvidenceCandidate:
    content_reference = evidence_id_from_reference(
        _evidence().reference
    )
    return EvidenceCandidate(
        candidate_id=canonical_candidate_id(step.step_id, SOURCE_ID, content_reference),
        target_id=step.target_id,
        plan_id=step.plan_id,
        step_id=step.step_id,
        source_reference=SOURCE_ID,
        content_reference=content_reference,
        excerpt=EXCERPT,
        evidence_kind=step.expected_evidence_kind,
        retrieval_mode=step.mode.value,
        matched_terms=step.query_terms,
        provenance="mcp_test_adapter",
        metadata={
            "evidence": _evidence(),
            "asserts": f"{EXCERPT} (fixture assertion)",
        },
    )


class StubAdapter:
    """Candidates on demand, an honest empty source, or a provider failure."""

    def __init__(self, *, found: bool = True, failure: str | None = None) -> None:
        self._found = found
        self._failure = failure

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        if self._failure is not None:
            raise RetrievalError(self._failure)
        if not self._found:
            return []
        return [_candidate(step)]


class ExplodingAdapter:
    """An adapter whose provider crashes unexpectedly."""

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        raise ZeroDivisionError("adapter exploded")


class RecordingAdapter(StubAdapter):
    """Counts retrieval calls — proves the tool reaches execute_question."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        self.calls += 1
        return super().retrieve(step)


class ConcurrentKeyedAdapter:
    """Question-keyed adapter with thread-safe overlap telemetry (OCME 019).

    Consumer-owned policy: CONCURRENT_A/CONCURRENT_B return distinct keyed
    evidence, CONCURRENT_EMPTY returns an honest empty source,
    CONCURRENT_FAIL raises RetrievalError, CONCURRENT_CRASH raises an
    unexpected exception. Optionally holds inside retrieve() so a second
    call can prove genuine overlap. All counters are lock-guarded; the
    adapter carries NO ERIE state.
    """

    def __init__(self, *, hold_seconds: float = 0.0) -> None:
        self._hold_seconds = hold_seconds
        self._lock = threading.Lock()
        self.calls = 0
        self.max_active = 0
        self.active = 0
        self.entry_order: list[int] = []
        self.exit_order: list[int] = []

    def _candidate_for(self, key: str, step: RetrievalStep) -> EvidenceCandidate:
        reference = EvidenceReference(
            source_id=f"ocme-019-{key.lower()}",
            location=f"record/{key}",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        content_reference = evidence_id_from_reference(reference)
        excerpt = (
            "Acme signed the contract on June 4."
            if key == "A"
            else "The memo was authored by Dana on May 2."
        )
        return EvidenceCandidate(
            candidate_id=canonical_candidate_id(
                step.step_id, reference.source_id, content_reference
            ),
            target_id=step.target_id,
            plan_id=step.plan_id,
            step_id=step.step_id,
            source_reference=reference.source_id,
            content_reference=content_reference,
            excerpt=excerpt,
            evidence_kind=step.expected_evidence_kind,
            retrieval_mode=step.mode.value,
            matched_terms=step.query_terms,
            provenance=f"consumer_adapter_{key}",
            metadata={
                "evidence": Evidence(content=excerpt, reference=reference),
                "asserts": f"{excerpt} (fixture assertion)",
            },
        )

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        with self._lock:
            self.calls += 1
            call_index = self.calls
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.entry_order.append(call_index)
        try:
            if self._hold_seconds:
                # deterministic hold: a second call entering now proves overlap
                time.sleep(self._hold_seconds)
            if step.evidence_description == CONCURRENT_FAIL:
                raise RetrievalError("provider down")
            if step.evidence_description == CONCURRENT_CRASH:
                raise ZeroDivisionError("adapter exploded")
            if step.evidence_description == CONCURRENT_A:
                return [self._candidate_for("A", step)]
            if step.evidence_description == CONCURRENT_B:
                return [self._candidate_for("B", step)]
            return []  # CONCURRENT_EMPTY and anything else: honest empty source
        finally:
            with self._lock:
                self.active -= 1
                self.exit_order.append(call_index)


class ScheduledAdapter:
    """Deliberately stateful, consumer-owned adapter with an explicit script.

    Call N behaves per ``schedule`` (1-based): "found" returns the evidence
    candidate, "empty" returns an honest empty source, and "fail" raises
    :class:`RetrievalError`. After the schedule is exhausted the adapter
    sticks to its final behavior. All state transitions are recorded so the
    tests can distinguish consumer-owned state from ERIE runtime leakage.
    """

    def __init__(self, schedule: tuple[str, ...]) -> None:
        self._schedule = list(schedule)
        self._position = 0
        self.calls = 0
        self.behaviors: list[str] = []

    def _behavior(self) -> str:
        if self._position < len(self._schedule):
            behavior = self._schedule[self._position]
            self._position += 1
            return behavior
        return self._schedule[-1]

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        self.calls += 1
        behavior = self._behavior()
        self.behaviors.append(behavior)
        if behavior == "empty":
            return []
        if behavior == "fail":
            raise RetrievalError("provider down")
        return [_candidate(step)]


class CrashAdapter:
    """Raises an unexpected (non-RetrievalError) exception per schedule.

    "crash" positions raise ZeroDivisionError; other positions return the
    evidence candidate. Lets tests prove an unexpected adapter exception
    stays request-local under the engine's FAILED-step semantics.
    """

    def __init__(self, schedule: tuple[str, ...]) -> None:
        self._schedule = list(schedule)
        self._position = 0
        self.calls = 0
        self.behaviors: list[str] = []

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        self.calls += 1
        if self._position < len(self._schedule):
            behavior = self._schedule[self._position]
            self._position += 1
        else:
            behavior = self._schedule[-1]
        self.behaviors.append(behavior)
        if behavior == "crash":
            raise ZeroDivisionError("adapter exploded")
        if behavior == "empty":
            return []
        return [_candidate(step)]


class LeakProbeAdapter:
    """Found-behavior adapter that records exactly what ERIE passes per call.

    Each request must present the adapter a fresh, request-scoped step. The
    probe records every observed (step_id, query_terms, evidence_description)
    so tests can assert each call was shaped only by its own request — any
    accumulated prior-request content would appear as repeated inputs.
    """

    def __init__(self) -> None:
        self.calls = 0
        self.observations: list[tuple[str, tuple[str, ...], str]] = []

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        self.calls += 1
        self.observations.append(
            (step.step_id, step.query_terms, step.evidence_description)
        )
        return [_candidate(step)]
