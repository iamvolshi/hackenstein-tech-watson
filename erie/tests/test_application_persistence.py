"""Focused regression for execution persistence and replay (OCME 007).

Proves a completed execution crosses a process boundary without losing or
changing the epistemic record OCMEs 001-006 established — persist → load
reproduces the record exactly, with no recomputation and no provider:

  1. supported execution survives persist/load
  2. insufficient execution survives persist/load
  3. provider failure survives persist/load distinctly
  4. multi-criterion partial support survives persist/load
  5. criterion-specific evidence attribution is identical
  6. unresolved reasons/gaps are identical
  7. target/criterion/answer/trace/docket identities are identical
  8. evidence references/content/provenance are identical
  9. load performs no retrieval/provider call
 10. load performs no cognition-stage recomputation
 11. external-source mutation cannot alter loaded history
 12. process-1 persist → process-2 load succeeds without provider access
 13. repeated loads are deterministic (and saves idempotent)
 14. execute_question/execute_target behavior is unchanged (covered by the
     existing OCME 001-006 regressions)

Plus the repository contract borrowed from the established first-party
repositories: conflict (never overwrite) on different content under an
existing id, and a corrupted or forged store failing clearly on load.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from erie.api.evidence import Evidence, EvidenceReference
from erie.application import (
    ExecutionConflictError,
    ExecutionPersistenceError,
    FileExecutionRepository,
    QuestionExecution,
    execute_question,
    execute_target,
    load_execution,
    persist_execution,
    question_execution_from_record,
    question_execution_to_record,
)
from erie.docket import evidence_id_from_reference
from erie.application.persistence import _decode_value, _encode_value
from erie.target import ActiveTarget, create_intent, create_target
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalError,
    RetrievalStep,
    RunState,
    StepResultState,
    canonical_candidate_id,
)

QUESTION = "Who signed the contract?"
MEMO = "Who authored the memo?"
REFERENCE = EvidenceReference(
    source_id="acme-interview",
    location="transcript/42",
    acquired_at=datetime(2026, 1, 1, 12, 0, 0),
)
EVIDENCE_ID = evidence_id_from_reference(REFERENCE)
EXCERPT = "Acme signed the contract on June 4."

REPO_ROOT = Path(__file__).resolve().parent.parent


def _candidate(
    step: RetrievalStep,
    *,
    reference: EvidenceReference = REFERENCE,
    excerpt: str = EXCERPT,
) -> EvidenceCandidate:
    """The candidate a store-backed adapter would return for this step."""
    content_reference = evidence_id_from_reference(reference)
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
        provenance="test_adapter",
        metadata={
            "evidence": Evidence(content=excerpt, reference=reference),
            "asserts": f"{excerpt} (fixture assertion)",
        },
    )


class _StubAdapter:
    """Adapter stub: candidates on demand, or a provider failure."""

    def __init__(
        self, *, found: bool = True, failure: str | None = None
    ) -> None:
        self._found = found
        self._failure = failure

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        if self._failure is not None:
            raise RetrievalError(self._failure)
        if not self._found:
            return []
        return [_candidate(step)]


class _PartialAdapter:
    """Adapter stub that answers only the steps whose description names it."""

    def __init__(self, *, answering: str) -> None:
        self._answering = answering

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        if self._answering in step.evidence_description.lower():
            return [_candidate(step)]
        return []


class _RecordingAdapter(_StubAdapter):
    """A provider whose calls can be counted — load must never add one."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        self.calls += 1
        return super().retrieve(step)


def _multi_target(descriptions: tuple[str, ...]) -> ActiveTarget:
    """A target with several criteria, built through ERIE's public target API."""
    return create_target(create_intent(QUESTION), descriptions)


def _round_trip(
    execution: QuestionExecution, tmp_path: Path, name: str
) -> QuestionExecution:
    """Persist under a fresh store, then load from a *new* repository instance.

    The fresh instance must rebuild from disk — the in-memory cache of the
    saving repository is deliberately not available to the loader.
    """
    path = tmp_path / f"{name}.json"
    execution_id = persist_execution(execution, FileExecutionRepository(path))
    loaded = load_execution(execution_id, FileExecutionRepository(path))
    assert loaded is not None, "persisted execution must be loadable"
    assert execution_id == execution.answer_id
    return loaded


# --- 1: supported execution survives ----------------------------------------


def test_supported_execution_survives_persist_and_load(tmp_path) -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    loaded = _round_trip(execution, tmp_path, "supported")

    assert loaded == execution
    assert loaded.state.value == "answered"
    assert loaded.readiness_state.value == "ready"
    assert loaded.text == execution.text
    assert loaded.evidence_ids == (EVIDENCE_ID,)
    assert loaded.source_references == ("acme-interview",)
    assert loaded.unresolved_gaps == ()
    assert loaded.retrieval_failures == ()


# --- 2: insufficient execution survives -------------------------------------


def test_insufficient_execution_survives_persist_and_load(tmp_path) -> None:
    execution = execute_question(QUESTION, _StubAdapter(found=False))

    loaded = _round_trip(execution, tmp_path, "insufficient")

    assert loaded == execution
    assert loaded.state.value == "cannot_answer"
    assert loaded.unresolved_gaps == execution.unresolved_gaps
    assert loaded.unresolved_gaps, "the gap must be preserved, not dropped"
    assert loaded.supporting_evidence == ()
    # An honest empty retrieval must not acquire a synthetic failure.
    assert loaded.retrieval_failures == ()


# --- 3: provider failure survives distinctly --------------------------------


def test_provider_failure_survives_persist_and_load_distinctly(tmp_path) -> None:
    failed = execute_question(QUESTION, _StubAdapter(failure="provider down"))
    empty = execute_question(QUESTION, _StubAdapter(found=False))

    loaded_failed = _round_trip(failed, tmp_path, "provider_failure")
    loaded_empty = _round_trip(empty, tmp_path, "empty_again")

    assert loaded_failed == failed
    assert loaded_failed.state.value == "cannot_answer"
    assert loaded_failed.run.state.value == "partial"
    assert loaded_failed.retrieval_failures == ("provider down",)
    # The failure does not collapse into ordinary insufficiency...
    assert loaded_failed.retrieval_failures != loaded_empty.retrieval_failures
    # ...and insufficiency does not acquire a failure.
    assert loaded_empty.retrieval_failures == ()


# --- 4/5/6: multi-criterion partial support survives ------------------------


def test_multi_criterion_partial_support_survives_persist_and_load(tmp_path) -> None:
    execution = execute_target(
        _multi_target((QUESTION, MEMO)), _PartialAdapter(answering="contract")
    )

    loaded = _round_trip(execution, tmp_path, "partial")

    assert loaded == execution
    # The five simultaneous truths a partial execution must keep:
    supported, unresolved = loaded.criterion_support
    assert supported.state.value == "sufficient"
    assert supported.supporting_evidence
    assert unresolved.state.value == "insufficient"
    assert unresolved.supporting_evidence == ()
    assert unresolved.unresolved_reason
    assert loaded.state.value == "cannot_answer"
    assert loaded.readiness_state.value == "blocked_insufficient_evidence"
    # Criterion-level attribution is ERIE's, unchanged by the round trip (5).
    assert loaded.criterion_support == execution.criterion_support
    assert loaded.supported_criteria == (supported.criterion_id,)
    assert loaded.unresolved_criteria == (unresolved.criterion_id,)
    # An unsupported criterion never inherits another's evidence.
    assert unresolved.criterion_id in loaded.unresolved_gaps
    assert supported.criterion_id not in loaded.unresolved_gaps
    # Blockers — why readiness refused — survive verbatim (6).
    assert loaded.blockers == execution.blockers
    assert loaded.unresolved_gaps == execution.unresolved_gaps
    assert (
        unresolved.unresolved_reason
        == execution.criterion_support[1].unresolved_reason
    )


# --- 7/8: identities and evidence provenance are identical ------------------


def test_identities_are_identical_after_round_trip(tmp_path) -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    loaded = _round_trip(execution, tmp_path, "identities")

    assert loaded.target_id == execution.target_id
    assert [s.criterion_id for s in loaded.criterion_support] == [
        s.criterion_id for s in execution.criterion_support
    ]
    assert loaded.answer_id == execution.answer_id
    assert loaded.trace_id == execution.trace_id
    assert loaded.docket_id == execution.docket_id
    assert loaded.trace == execution.trace
    assert loaded.docket == execution.docket
    assert loaded.docketed == execution.docketed
    assert loaded.docket.member_evidence_ids == (EVIDENCE_ID,)
    assert loaded.docket.retrieval_context_id == execution.run.run_id


def test_evidence_content_and_provenance_are_identical_after_round_trip(
    tmp_path,
) -> None:
    execution = execute_question(QUESTION, _StubAdapter())

    loaded = _round_trip(execution, tmp_path, "evidence")

    (original,) = execution.retrieved_evidence
    (restored,) = loaded.retrieved_evidence
    assert restored.candidate_id == original.candidate_id
    assert restored.content_reference == original.content_reference
    assert restored.source_reference == original.source_reference
    assert restored.excerpt == original.excerpt
    assert restored.provenance == original.provenance
    assert restored.matched_terms == original.matched_terms
    # The provider's Evidence — reference and acquisition time included —
    # round-trips as the same object, not a lossy stand-in.
    restored_evidence = restored.metadata["evidence"]
    assert isinstance(restored_evidence, Evidence)
    assert restored_evidence == original.metadata["evidence"]
    assert restored_evidence.reference == REFERENCE
    assert restored_evidence.reference.acquired_at == REFERENCE.acquired_at
    assert loaded.retrieved_evidence == execution.retrieved_evidence
    assert loaded.supporting_evidence == execution.supporting_evidence


# --- 9/10: load performs no recomputation and never calls a provider --------


def test_load_performs_no_recomputation_and_no_provider_call(monkeypatch, tmp_path) -> None:
    provider = _RecordingAdapter()
    execution = execute_question(QUESTION, provider)
    path = tmp_path / "replay.json"
    execution_id = persist_execution(execution, FileExecutionRepository(path))
    calls_after_execute = provider.calls
    assert calls_after_execute > 0

    def _forbidden(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("loading history must not re-run a cognition stage")

    import erie.application.execution as facade
    import erie.docket as docket_package
    import erie.target as target_package
    import erie.target.retrieval as retrieval

    stage_names = (
        "plan_retrieval",
        "execute_retrieval_plan",  # the only path to any adapter
        "bind_evidence_to_criteria",
        "evaluate_evidence_sufficiency",
        "build_retrieval_understanding_report",
        "build_retrieval_understanding_seed",
        "build_answer_readiness_packet",
        "build_supported_answer_draft",
        "render_supported_answer",
        "export_answer_trace",
    )
    for name in stage_names:
        monkeypatch.setattr(retrieval, name, _forbidden)
        monkeypatch.setattr(facade, name, _forbidden, raising=False)
    # Docket compilation and target derivation are off-limits too; only the
    # pairing of already-loaded artifacts (attach_docket_to_answer) may run.
    monkeypatch.setattr(docket_package, "create_docket", _forbidden)
    monkeypatch.setattr(facade, "create_docket", _forbidden, raising=False)
    monkeypatch.setattr(target_package, "create_target", _forbidden)
    monkeypatch.setattr(target_package, "create_intent", _forbidden)
    monkeypatch.setattr(facade, "create_target", _forbidden, raising=False)
    monkeypatch.setattr(facade, "create_intent", _forbidden, raising=False)

    loaded = load_execution(execution_id, FileExecutionRepository(path))

    assert loaded == execution
    # No provider call happened during load (9) and no stage ran (10).
    assert provider.calls == calls_after_execute


# --- 11: external-source mutation cannot alter loaded history ---------------


class _LiveSourceAdapter:
    """An external source held as a mutable list — it can change between runs."""

    def __init__(self, records: list[Evidence]) -> None:
        self._records = records

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        return [
            _candidate(
                step,
                reference=record.reference,
                excerpt=record.content,
            )
            for record in self._records
        ]


def test_external_source_mutation_cannot_alter_loaded_history(tmp_path) -> None:
    records = [Evidence(content=EXCERPT, reference=REFERENCE)]
    adapter = _LiveSourceAdapter(records)

    execution = execute_question(QUESTION, adapter)
    path = tmp_path / "history.json"
    execution_id = persist_execution(execution, FileExecutionRepository(path))

    # Mutate the external source: same source id, new location and content —
    # a provider that would now answer differently.
    records[0] = Evidence(
        content="REWRITTEN: Acme denied signing anything.",
        reference=EvidenceReference(
            source_id="acme-interview",
            location="transcript/99",
            acquired_at=datetime(2026, 6, 6, 8, 30, 0),
        ),
    )
    reexecuted = execute_question(QUESTION, adapter)

    historical = load_execution(execution_id, FileExecutionRepository(path))

    assert historical is not None
    # What ERIE established then is exactly what comes back...
    assert historical == execution
    assert historical.retrieved_evidence[0].excerpt == EXCERPT
    # ...distinct from what ERIE would establish if asked again now.
    assert reexecuted.retrieved_evidence[0].excerpt != EXCERPT
    assert reexecuted != historical


# --- 12: process 1 persists, process 2 loads with no provider ---------------

_EVIDENCE_FILE = [
    {
        "source_id": "acme-interview",
        "location": "transcript/42",
        "content": "Acme signed the contract on June 4.",
        "acquired_at": "2026-01-01T12:00:00",
        "asserts": "Acme signed the contract on June 4.",
    },
    {
        "source_id": "news-archive",
        "location": "clipping/17",
        "content": "Unrelated note about weather patterns.",
        "acquired_at": "2026-01-03T09:00:00",
    },
]

_SURFACE = """{
    "execution_id": execution_id,
    "state": execution.state.value,
    "readiness": execution.readiness_state.value,
    "text": execution.text,
    "question": execution.question,
    "target_id": execution.target_id,
    "answer_id": execution.answer_id,
    "trace_id": execution.trace_id,
    "docket_id": execution.docket_id,
    "source_references": list(execution.source_references),
    "evidence_ids": list(execution.evidence_ids),
    "unresolved_gaps": list(execution.unresolved_gaps),
    "retrieval_failures": list(execution.retrieval_failures),
    "supporting": [c.candidate_id for c in execution.supporting_evidence],
    "retrieved": [
        {
            "candidate_id": c.candidate_id,
            "excerpt": c.excerpt,
            "source_reference": c.source_reference,
            "content_reference": c.content_reference,
            "provenance": c.provenance,
        }
        for c in execution.retrieved_evidence
    ],
    "criteria": [
        {
            "criterion_id": s.criterion_id,
            "state": s.state.value,
            "supporting": [c.candidate_id for c in s.supporting_evidence],
            "missing": list(s.missing_evidence),
            "unresolved_reason": s.unresolved_reason,
        }
        for s in execution.criterion_support
    ],
}"""

# Process 1: execute against the store adapter, persist, exit.
_P1_SOURCE = (
    "import json, sys\n"
    "from examples.erie_consumer import (\n"
    "    StoreRetrievalAdapter, load_assertions, load_evidence_store\n"
    ")\n"
    "from erie.application import FileExecutionRepository, execute_question, persist_execution\n"
    "execution = execute_question('Who signed the contract?', "
    "StoreRetrievalAdapter(\n"
    "        load_evidence_store(sys.argv[1]), assertions=load_assertions(sys.argv[1])\n"
    "    ))\n"
    "execution_id = persist_execution(execution, FileExecutionRepository(sys.argv[2]))\n"
    "print(json.dumps(" + _SURFACE + "))\n"
)

# Process 2: load by persisted identity. No adapter, no store, no provider —
# only erie.application's read path is importable from this source.
_P2_SOURCE = (
    "import json, sys\n"
    "from erie.application import FileExecutionRepository, load_execution\n"
    "execution_id = sys.argv[2]\n"
    "execution = load_execution(execution_id, FileExecutionRepository(sys.argv[1]))\n"
    "assert execution is not None, 'persisted execution not found'\n"
    "print(json.dumps(" + _SURFACE + "))\n"
)


def _run_python(source: str, *args: str) -> dict[str, object]:
    result = subprocess.run(
        [sys.executable, "-c", source, *args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_second_process_loads_history_without_any_provider(tmp_path) -> None:
    store = tmp_path / "store.json"
    store.write_text(json.dumps(_EVIDENCE_FILE), encoding="utf-8")
    executions = tmp_path / "executions.json"

    original = _run_python(_P1_SOURCE, str(store), str(executions))
    reloaded = _run_python(_P2_SOURCE, str(executions), str(original["execution_id"]))

    # Process 2 had no retrieval provider available at all.
    assert "Adapter" not in _P2_SOURCE
    assert "examples" not in _P2_SOURCE
    # The full surface — state, criteria, evidence, gaps, failures, ids —
    # matches what process 1 established in memory.
    assert reloaded == original
    assert reloaded["state"] == "answered"
    assert reloaded["retrieved"][0]["excerpt"] == EXCERPT
    assert reloaded["docket_id"].startswith("docket_")


# --- 13: repeated loads are deterministic; saves are idempotent -------------


def test_repeated_loads_are_deterministic_and_saves_idempotent(tmp_path) -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    path = tmp_path / "determinism.json"
    repository = FileExecutionRepository(path)
    execution_id = persist_execution(execution, repository)
    first_bytes = path.read_bytes()

    first = load_execution(execution_id, repository)
    second = load_execution(execution_id, repository)
    fresh = load_execution(execution_id, FileExecutionRepository(path))

    assert first == second == fresh == execution
    # Saving the identical execution again is a no-op — no rewrite, no drift.
    assert persist_execution(execution, repository) == execution_id
    assert path.read_bytes() == first_bytes
    # Explicit absence for an unknown id; a malformed id is a clear error.
    assert load_execution("rans_does_not_exist", repository) is None
    with pytest.raises(ExecutionPersistenceError):
        load_execution("", repository)


def test_execution_repository_isolates_mutable_metadata(tmp_path) -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    candidate = execution.run.step_results[0].candidates[0]
    candidate.metadata["snapshot_test"] = {"items": ["original"]}
    expected = question_execution_from_record(question_execution_to_record(execution))
    path = tmp_path / "snapshot.json"
    repository = FileExecutionRepository(path)
    execution_id = persist_execution(execution, repository)

    candidate.metadata["snapshot_test"]["items"].append("caller mutation")
    first_read = repository.get(execution_id)
    assert first_read is not None
    first_metadata = first_read.run.step_results[0].candidates[0].metadata
    assert first_metadata["snapshot_test"] == {"items": ["original"]}

    first_metadata["snapshot_test"]["items"].append("reader mutation")
    second_read = repository.get(execution_id)
    assert second_read is not None
    assert second_read.run.step_results[0].candidates[0].metadata["snapshot_test"] == {
        "items": ["original"]
    }
    assert load_execution(execution_id, FileExecutionRepository(path)) == expected


# --- repository contract: conflict, never overwrite -------------------------


def test_saving_different_content_under_an_existing_id_conflicts(tmp_path) -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    path = tmp_path / "conflict.json"
    repository = FileExecutionRepository(path)
    execution_id = persist_execution(execution, repository)

    # Same identities, different excerpt: history must never be overwritten.
    altered_run = replace(
        execution.run,
        step_results=(
            replace(
                execution.run.step_results[0],
                candidates=(
                    replace(
                        execution.run.step_results[0].candidates[0],
                        excerpt="tampered excerpt",
                    ),
                ),
            ),
        ),
    )
    altered = replace(execution, run=altered_run)
    assert altered.answer_id == execution.answer_id

    with pytest.raises(ExecutionConflictError):
        persist_execution(altered, repository)

    # The stored history is exactly what was written first.
    assert load_execution(execution_id, FileExecutionRepository(path)) == execution


# --- corrupted or forged stores fail clearly on load ------------------------


def test_corrupted_or_forged_store_fails_clearly(tmp_path) -> None:
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{not json", encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        FileExecutionRepository(malformed)

    wrong_format = tmp_path / "wrong_format.json"
    wrong_format.write_text(
        json.dumps({"format": "other.store", "schema_version": 1, "executions": {}}),
        encoding="utf-8",
    )
    with pytest.raises(ExecutionPersistenceError):
        FileExecutionRepository(wrong_format)

    # Non-finite metadata cannot enter history through either the
    # in-memory record decoder or the durable JSON parser.
    execution = execute_question(QUESTION, _StubAdapter())
    non_finite_record = question_execution_to_record(execution)
    candidate = non_finite_record["run"]["step_results"][0]["candidates"][0]
    candidate.setdefault("metadata", {})["invalid"] = float("nan")
    with pytest.raises(ExecutionPersistenceError, match="non-finite float"):
        question_execution_from_record(non_finite_record)

    nonstandard = tmp_path / "nonstandard.json"
    nonstandard.write_text(
        '{"format":"erie.execution.store","schema_version":1,'
        '"executions":{},"extra":NaN}',
        encoding="utf-8",
    )
    with pytest.raises(ExecutionPersistenceError, match="malformed"):
        FileExecutionRepository(nonstandard)

    # A forged record whose run points at a different target fails the
    # cross-artifact coherence check instead of entering the system.
    execution = execute_question(QUESTION, _StubAdapter())
    path = tmp_path / "forged.json"
    execution_id = persist_execution(execution, FileExecutionRepository(path))
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["executions"][execution_id]["run"]["target_id"] = "target_forged00000000"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        FileExecutionRepository(path)

    # A criterion marked sufficient cannot omit the ingredient that carries
    # its supporting evidence. The loader must reject it as a persistence
    # error rather than leaking StopIteration from an internal lookup.
    forged_record = question_execution_to_record(execution)
    forged_record["readiness"]["answer_ingredients"] = []
    with pytest.raises(
        ExecutionPersistenceError,
        match="exactly one answer ingredient",
    ):
        question_execution_from_record(forged_record)

    # A record filed under the wrong key fails rather than masquerading.
    payload = {
        "format": "erie.execution.store",
        "schema_version": 1,
        "executions": {
            "rans_bogus_identity": question_execution_to_record(execution)
        },
    }
    wrong_key = tmp_path / "wrong_key.json"
    wrong_key.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        FileExecutionRepository(wrong_key)


def test_plain_metadata_cannot_masquerade_as_encoded_evidence() -> None:
    ambiguous_metadata = {
        "__erie_evidence__": {
            "content": "plain JSON value",
            "reference": {},
            "metadata": {},
        }
    }

    with pytest.raises(ExecutionPersistenceError, match="reserved Evidence tag"):
        _encode_value(ambiguous_metadata)



def test_nested_evidence_metadata_round_trips() -> None:
    nested = Evidence(content="nested", reference=REFERENCE)
    original = Evidence(
        content="outer",
        reference=REFERENCE,
        metadata={"inner": nested},
    )

    restored = _decode_value(_encode_value(original))

    assert restored == original


def test_execution_persistence_rejects_candidates_on_failed_steps() -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    failed_step = replace(
        execution.run.step_results[0],
        state=StepResultState.FAILED,
        error_message="provider failed",
    )
    failed_run = replace(
        execution.run,
        step_results=(failed_step,),
        total_candidates=0,
        failed_count=1,
        state=RunState.PARTIAL,
    )
    forged_execution = replace(execution, run=failed_run)

    with pytest.raises(
        ExecutionPersistenceError,
        match="non-complete retrieval steps cannot carry candidates",
    ):
        question_execution_to_record(forged_execution)

@pytest.mark.parametrize("malformed", ["false", 0, None])
def test_readiness_record_rejects_coerced_required_flags(
    malformed: object,
) -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    record = question_execution_to_record(execution)
    record["readiness"]["answer_ingredients"][0]["required"] = malformed

    with pytest.raises(ExecutionPersistenceError, match="required must be a boolean"):
        question_execution_from_record(record)


def test_readiness_record_rejects_ingredient_criterion_mismatch() -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    record = question_execution_to_record(execution)
    record["readiness"]["answer_ingredients"][0]["required"] = False

    with pytest.raises(
        ExecutionPersistenceError,
        match="disagrees with its understanding summary",
    ):
        question_execution_from_record(record)


def test_readiness_record_rejects_missing_blocker_state() -> None:
    execution = execute_question(QUESTION, _StubAdapter(found=False))
    record = question_execution_to_record(execution)
    del record["readiness"]["blockers"][0]["blocker_state"]

    with pytest.raises(
        ExecutionPersistenceError,
        match="blocker_state must be a string",
    ):
        question_execution_from_record(record)

def test_execution_persistence_rejects_forged_readiness_criterion_lists() -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    readiness = replace(
        execution.readiness,
        satisfied_criterion_ids=(
            *execution.readiness.satisfied_criterion_ids,
            "criterion_forged",
        ),
    )
    forged_execution = replace(execution, readiness=readiness)

    with pytest.raises(
        ExecutionPersistenceError,
        match="satisfied criteria do not match",
    ):
        question_execution_to_record(forged_execution)

def test_execution_persistence_rejects_forged_candidate_identity() -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    record = question_execution_to_record(execution)
    record["run"]["step_results"][0]["candidates"][0]["candidate_id"] = (
        "rcand_forged"
    )

    with pytest.raises(ExecutionPersistenceError, match="candidate_id does not match"):
        question_execution_from_record(record)


def test_execution_persistence_rejects_duplicate_candidate_ids() -> None:
    execution = execute_question(QUESTION, _StubAdapter())
    record = question_execution_to_record(execution)
    step = record["run"]["step_results"][0]
    step["candidates"].append(dict(step["candidates"][0]))
    record["run"]["total_candidates"] = 2

    with pytest.raises(ExecutionPersistenceError, match="repeats a candidate_id"):
        question_execution_from_record(record)
