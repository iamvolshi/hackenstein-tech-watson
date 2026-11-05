"""Cross-process history consistency regressions (OCME 013).

The three first-party file stores each rewrite a whole JSON document from
constructor-time memory.  Before OCME 013, two independent instances (or
processes) writing the same store silently deleted each other's records:
B staged from its own stale memory and published a document without A's
successfully persisted record.  The repair serializes saves on an
exclusive lock file beside the store (``erie.shared.filelock``) and makes
every save reconcile against the *current durable state* before staging.

Proven here with real separate processes where the acceptance matrix
requires it, and with independent in-process instances where they carry
the same fact deterministically:

  1. different ids, two processes  -> both records durable;
  2. same id + same content        -> idempotent, one durable record;
  3. same id + different content   -> one winner + ExecutionConflictError,
                                      never a silent overwrite;
  4. stale instance                -> adopts newer durable history instead
                                      of erasing it;
  5. reader during writer          -> whole documents only, monotonic;
  6. failed save                   -> memory and disk exactly as before;
  7. crash before publication      -> prior history preserved.

The OCME 011 tamper checks and the OCME 012 atomic-write guarantees are
pinned by their own suites (``test_persistence_tamper.py``,
``test_persistence_concurrency.py``), which run against the same
coordinated save path.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest

from erie.adapters.file import FileEvidenceStore
from erie.api.evidence import Evidence, EvidenceReference
from erie.application import (
    FileExecutionRepository,
    execute_question,
)
from erie.application.exceptions import ExecutionPersistenceError
from erie.docket import create_docket, evidence_id_from_reference
from erie.docket.file_repository import FileDocketRepository
from erie.shared.filelock import LockTimeoutError, exclusive_file_lock
from erie.target.retrieval import (
    EvidenceCandidate,
    RetrievalStep,
    canonical_candidate_id,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

QUESTION = "Who signed the contract?"
OTHER_QUESTION = "Who witnessed the delivery?"
REFERENCE = EvidenceReference(
    source_id="acme-interview",
    location="transcript/42",
    acquired_at=datetime(2026, 1, 1, 12, 0, 0),
)
EXCERPT = "Acme signed the contract on June 4."
EVIDENCE_ID = evidence_id_from_reference(REFERENCE)


class _EmptyAdapter:
    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        return []


class _ExcerptAdapter:
    """One candidate per step with a caller-controlled excerpt."""

    def __init__(self, excerpt: str = EXCERPT) -> None:
        self._excerpt = excerpt

    def retrieve(self, step: RetrievalStep) -> list[EvidenceCandidate]:
        reference = EvidenceReference(
            source_id=REFERENCE.source_id,
            location=REFERENCE.location,
            acquired_at=REFERENCE.acquired_at,
        )
        content_reference = evidence_id_from_reference(reference)
        return [
            EvidenceCandidate(
                candidate_id=canonical_candidate_id(
                    step.step_id, reference.source_id, content_reference
                ),
                target_id=step.target_id,
                plan_id=step.plan_id,
                step_id=step.step_id,
                source_reference=reference.source_id,
                content_reference=content_reference,
                excerpt=self._excerpt,
                evidence_kind=step.expected_evidence_kind,
                retrieval_mode=step.mode.value,
                matched_terms=step.query_terms,
                provenance="test_adapter",
                metadata={"evidence": Evidence(content=self._excerpt, reference=reference)},
            )
        ]


def _orphan_temp_files(path: Path) -> list[Path]:
    return sorted(path.parent.glob(path.name + ".*.tmp"))


# ── in-process independent instances (deterministic, no scheduling) ────────


def test_stale_execution_instance_adopts_instead_of_erasing(tmp_path: Path) -> None:
    path = tmp_path / "executions.json"
    first = FileExecutionRepository(path)
    second = FileExecutionRepository(path)

    execution_a = execute_question(QUESTION, _EmptyAdapter())
    execution_b = execute_question(OTHER_QUESTION, _EmptyAdapter())

    first.save(execution_a)
    second.save(execution_b)  # holds stale state without A

    fresh = FileExecutionRepository(path)
    assert fresh.get(execution_a.answer_id) == execution_a
    assert fresh.get(execution_b.answer_id) == execution_b
    # The adopting instance's memory now reflects durable state for later ops.
    assert second.get(execution_a.answer_id) == execution_a
    assert _orphan_temp_files(path) == []


def test_stale_docket_instance_adopts_instead_of_erasing(tmp_path: Path) -> None:
    path = tmp_path / "dockets.json"
    first = FileDocketRepository(path)
    second = FileDocketRepository(path)

    docket_a = create_docket("timeline one", ("canonical_aaa",))
    docket_b = create_docket("timeline two", ("canonical_bbb",))

    first.save(docket_a)
    second.save(docket_b)  # holds stale state without A

    fresh = FileDocketRepository(path)
    assert fresh.get(docket_a.docket_id) == docket_a
    assert fresh.get(docket_b.docket_id) == docket_b
    assert second.get(docket_a.docket_id) == docket_a
    assert _orphan_temp_files(path) == []


def test_stale_evidence_instance_adopts_instead_of_erasing(tmp_path: Path) -> None:
    path = tmp_path / "evidence.json"
    first = FileEvidenceStore(path)
    second = FileEvidenceStore(path)

    reference_a = EvidenceReference(
        source_id="src-a", location="loc/1", acquired_at=datetime(2026, 1, 1)
    )
    reference_b = EvidenceReference(
        source_id="src-b", location="loc/2", acquired_at=datetime(2026, 1, 2)
    )
    first.put(Evidence(content="alpha", reference=reference_a))
    second.put(Evidence(content="beta", reference=reference_b))  # stale

    fresh = FileEvidenceStore(path)
    assert fresh.get(reference_a).content == "alpha"
    assert fresh.get(reference_b).content == "beta"
    assert second.get(reference_a).content == "alpha"
    assert _orphan_temp_files(path) == []


# ── lock semantics ──────────────────────────────────────────────────────────


def test_lock_is_reentrant_across_sequential_acquires(tmp_path: Path) -> None:
    lock = tmp_path / "store.json.lock"
    with exclusive_file_lock(lock):
        pass
    with exclusive_file_lock(lock):  # a released lock never blocks anyone
        pass


def test_lock_conflicts_within_one_process(tmp_path: Path) -> None:
    lock = tmp_path / "store.json.lock"
    with exclusive_file_lock(lock):
        with pytest.raises(OSError):
            # The deadline waits ~30s before translating to LockTimeoutError,
            # but an in-process second exclusive lock conflicts immediately
            # on the first poll.
            with exclusive_file_lock(lock):
                pass  # pragma: no cover


def test_lock_deadline_fails_loudly(tmp_path: Path) -> None:
    lock = tmp_path / "store.json.lock"
    holder = exclusive_file_lock(lock)
    holder.__enter__()
    try:
        # A zero-deadline acquire surfaces the timeout immediately instead
        # of hanging; the production deadline is finite (30s) by design.
        import erie.shared.filelock as filelock_module

        original = filelock_module._LOCK_DEADLINE_SECONDS
        filelock_module._LOCK_DEADLINE_SECONDS = 0.0
        try:
            with pytest.raises(LockTimeoutError):
                with exclusive_file_lock(lock):
                    pass  # pragma: no cover
        finally:
            filelock_module._LOCK_DEADLINE_SECONDS = original
    finally:
        holder.__exit__(None, None, None)


# ── multi-process acceptance matrix ─────────────────────────────────────────

# Worker source: opens the repository for ``kind`` at ``store``, signals
# ready, waits for the go marker (deterministic rendezvous — both workers
# have open repositories before either saves), performs its saves, and
# writes a JSON result file.  No sleeps, no hope.
_WORKER = r'''
import json
import os
import sys
import time
from datetime import datetime

repo, kind, store, role, ready_path, go_path, pairs_json = sys.argv[1:8]
sys.path.insert(0, os.path.join(repo, "src"))

pairs = json.loads(pairs_json)


def signal_and_wait():
    with open(ready_path, "w", encoding="utf-8") as fh:
        fh.write("1")
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if os.path.exists(go_path):
            return
        time.sleep(0.002)
    raise SystemExit("timeout waiting for go marker")


QUESTION = "Who signed the contract?"
REFERENCE_SOURCE = "acme-interview"
REFERENCE_LOCATION = "transcript/42"
REFERENCE_ACQUIRED = "2026-01-01T12:00:00"
EXCERPT = "Acme signed the contract on June 4."


class _ExcerptAdapter:
    def __init__(self, excerpt):
        self._excerpt = excerpt

    def retrieve(self, step):
        from erie.api.evidence import Evidence, EvidenceReference
        from erie.docket import evidence_id_from_reference
        from erie.target.retrieval import EvidenceCandidate, canonical_candidate_id

        reference = EvidenceReference(
            source_id=REFERENCE_SOURCE,
            location=REFERENCE_LOCATION,
            acquired_at=datetime.fromisoformat(REFERENCE_ACQUIRED),
        )
        content_reference = evidence_id_from_reference(reference)
        return [
            EvidenceCandidate(
                candidate_id=canonical_candidate_id(
                    step.step_id, reference.source_id, content_reference
                ),
                target_id=step.target_id,
                plan_id=step.plan_id,
                step_id=step.step_id,
                source_reference=reference.source_id,
                content_reference=content_reference,
                excerpt=self._excerpt,
                evidence_kind=step.expected_evidence_kind,
                retrieval_mode=step.mode.value,
                matched_terms=step.query_terms,
                provenance="test_adapter",
                metadata={"evidence": Evidence(content=self._excerpt, reference=reference)},
            )
        ]


outcomes = []
if kind == "exec":
    from erie.application import FileExecutionRepository, execute_question

    repository = FileExecutionRepository(store)
    signal_and_wait()
    for name, question, excerpt in pairs:
        try:
            execution = execute_question(question, _ExcerptAdapter(excerpt))
            repository.save(execution)
            outcomes.append(["saved", execution.answer_id, name])
        except Exception as exc:  # noqa: BLE001
            outcomes.append(["error", type(exc).__name__, name])
elif kind == "docket":
    from erie.docket import create_docket
    from erie.docket.file_repository import FileDocketRepository

    repository = FileDocketRepository(store)
    signal_and_wait()
    for name, target, member in pairs:
        try:
            docket = create_docket(target, (member,))
            repository.save(docket)
            outcomes.append(["saved", docket.docket_id, name])
        except Exception as exc:  # noqa: BLE001
            outcomes.append(["error", type(exc).__name__, name])
elif kind == "evidence":
    from erie.adapters.file import FileEvidenceStore
    from erie.api.evidence import Evidence, EvidenceReference

    store_obj = FileEvidenceStore(store)
    signal_and_wait()
    for name, content in pairs:
        try:
            reference = EvidenceReference(
                source_id=name,
                location="loc/1",
                acquired_at=datetime(2026, 1, 1, 12, 0, 0),
            )
            store_obj.put(Evidence(content=content, reference=reference))
            outcomes.append(["saved", name])
        except Exception as exc:  # noqa: BLE001
            outcomes.append(["error", type(exc).__name__, name])
else:
    raise SystemExit(f"unknown kind {kind}")

with open(f"{store}.{role}.result", "w", encoding="utf-8") as fh:
    json.dump(outcomes, fh)
'''


def _run_two_processes(
    kind: str,
    store: Path,
    a_pairs: list,
    b_pairs: list,
    *,
    crash_b: bool = False,
):
    ready_a, ready_b = str(store) + ".readyA", str(store) + ".readyB"
    go = str(store) + ".go"
    for marker in (ready_a, ready_b, go):
        if os.path.exists(marker):
            os.unlink(marker)
    env = {
        **os.environ,
        "PYTHONPATH": str(REPO_ROOT / "src")
        + os.pathsep
        + os.environ.get("PYTHONPATH", ""),
    }

    def spawn(role: str, pairs: list) -> subprocess.Popen[str]:
        argv = [
            sys.executable,
            "-c",
            _WORKER,
            str(REPO_ROOT),
            kind,
            str(store),
            role,
            ready_a if role == "A" else ready_b,
            go,
            json.dumps(pairs),
        ]
        return subprocess.Popen(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(REPO_ROOT),
            env=env,
        )

    def wait_marker(path: str) -> None:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if os.path.exists(path):
                return
            time.sleep(0.005)
        raise TimeoutError(f"worker never became ready: {path}")

    pa, pb = spawn("A", a_pairs), spawn("B", b_pairs)
    try:
        wait_marker(ready_a)
        wait_marker(ready_b)
        if crash_b:
            pb.kill()
        Path(go).write_text("1", encoding="utf-8")
        out_a = pa.communicate(timeout=120)
        out_b = (None, None) if crash_b else pb.communicate(timeout=120)
    finally:
        for process in (pa, pb):
            if process.poll() is None:
                process.kill()

    def results(role: str):
        path = Path(str(store) + f".{role}.result")
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    return results("A"), results("B"), (out_a, out_b)


def _assert_worker_outcome(results, role: str) -> None:
    assert results is not None, f"worker {role} never wrote results"
    for outcome in results:
        if outcome[0] == "error":
            raise AssertionError(f"worker {role} failed: {outcome}")


@pytest.mark.parametrize("kind", ["exec", "docket", "evidence"])
def test_two_processes_save_different_records_both_durable(
    tmp_path: Path, kind: str
) -> None:
    store = tmp_path / {
        "exec": "executions.json",
        "docket": "dockets.json",
        "evidence": "evidence.json",
    }[kind]
    a_pairs, b_pairs = {
        "exec": (
            [("A", QUESTION, EXCERPT)],
            [("B", OTHER_QUESTION, EXCERPT)],
        ),
        "docket": (
            [("A", "timeline one", "canonical_aaa")],
            [("B", "timeline two", "canonical_bbb")],
        ),
        "evidence": ([("A", "alpha proof")], [("B", "beta proof")]),
    }[kind]

    for _ in range(2):  # repeated multi-process runs stay deterministic
        ra, rb, _ = _run_two_processes(kind, store, a_pairs, b_pairs)
        _assert_worker_outcome(ra, "A")
        _assert_worker_outcome(rb, "B")

    if kind == "exec":
        fresh = FileExecutionRepository(store)
        assert fresh.get(ra[0][1]) == execute_question(
            QUESTION, _ExcerptAdapter(EXCERPT)
        )
        assert fresh.get(rb[0][1]) == execute_question(
            OTHER_QUESTION, _ExcerptAdapter(EXCERPT)
        )
    elif kind == "docket":
        fresh = FileDocketRepository(store)
        assert fresh.get(ra[0][1]) == create_docket("timeline one", ("canonical_aaa",))
        assert fresh.get(rb[0][1]) == create_docket("timeline two", ("canonical_bbb",))
    else:
        fresh = FileEvidenceStore(store)
        reference_a = EvidenceReference(
            source_id="A", location="loc/1", acquired_at=datetime(2026, 1, 1, 12, 0, 0)
        )
        reference_b = EvidenceReference(
            source_id="B", location="loc/1", acquired_at=datetime(2026, 1, 1, 12, 0, 0)
        )
        assert fresh.get(reference_a).content == "alpha proof"
        assert fresh.get(reference_b).content == "beta proof"
    assert _orphan_temp_files(store) == []


def test_two_processes_same_id_same_content_is_idempotent(tmp_path: Path) -> None:
    store = tmp_path / "executions.json"
    a_pairs = [("A", QUESTION, EXCERPT)]
    b_pairs = [("B", QUESTION, EXCERPT)]  # same question -> same identity chain

    ra, rb, _ = _run_two_processes("exec", store, a_pairs, b_pairs)
    _assert_worker_outcome(ra, "A")
    _assert_worker_outcome(rb, "B")
    assert ra[0][1] == rb[0][1]  # one identity, one record

    fresh = FileExecutionRepository(store)
    assert fresh.get(ra[0][1]) == execute_question(
        QUESTION, _ExcerptAdapter(EXCERPT)
    )
    data = json.loads(store.read_text(encoding="utf-8"))
    assert len(data["executions"]) == 1


def test_two_processes_same_id_different_content_conflicts(tmp_path: Path) -> None:
    store = tmp_path / "executions.json"
    a_pairs = [("A", QUESTION, EXCERPT)]
    b_pairs = [("B", QUESTION, "Tampered excerpt.")]  # same id, different content

    ra, rb, _ = _run_two_processes("exec", store, a_pairs, b_pairs)
    all_outcomes = [row[0] for row in (ra or []) + (rb or [])]
    assert sorted(all_outcomes) == ["error", "saved"]

    saved = next(row for row in (ra or []) + (rb or []) if row[0] == "saved")
    errored = next(row for row in (ra or []) + (rb or []) if row[0] == "error")
    assert errored[1] == "ExecutionConflictError"

    # Exactly one durable winner: the record that was persisted first.
    fresh = FileExecutionRepository(store)
    data = json.loads(store.read_text(encoding="utf-8"))
    assert list(data["executions"]) == [saved[1]]
    winner_excerpt = EXCERPT if saved[2] == "A" else "Tampered excerpt."
    assert fresh.get(saved[1]) == execute_question(
        QUESTION, _ExcerptAdapter(winner_excerpt)
    )  # identity-equal reconstruction, byte-for-byte content


def test_reader_during_coordinated_writer_never_sees_partial(
    tmp_path: Path,
) -> None:
    path = tmp_path / "executions.json"
    persist = FileExecutionRepository(path)
    persist.save(execute_question(QUESTION, _EmptyAdapter()))

    rounds = 8
    read_sizes: list[int] = []
    read_errors: list[str] = []
    start = threading.Barrier(2)

    def writer() -> None:
        repo = FileExecutionRepository(path)
        start.wait()
        for i in range(rounds):
            repo.save(execute_question(f"{OTHER_QUESTION} ({i})", _EmptyAdapter()))

    def reader() -> None:
        start.wait()
        for _ in range(rounds * 3):
            try:
                repo = FileExecutionRepository(path)
                read_sizes.append(len(repo._executions))
            except Exception as exc:  # noqa: BLE001
                read_errors.append(type(exc).__name__)

    threads = [threading.Thread(target=writer), threading.Thread(target=reader)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    # Under the coordinated save path every read is a whole document and
    # grows monotonically — never a torn or shrunken view.  (The reader may
    # finish its polling loop before all writes land; the durable end state
    # is asserted separately.)
    assert read_errors == []
    assert read_sizes == sorted(read_sizes)
    fresh = FileExecutionRepository(path)
    assert len(fresh._executions) == 1 + rounds
    assert _orphan_temp_files(path) == []


def test_failed_coordinated_save_is_coherent_everywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "executions.json"
    first = execute_question(QUESTION, _EmptyAdapter())
    repo = FileExecutionRepository(path)
    repo.save(first)

    second = execute_question(OTHER_QUESTION, _EmptyAdapter())

    def crashing_replace(src, dst):
        raise OSError("simulated crash before publication")

    monkeypatch.setattr(os, "replace", crashing_replace)
    with pytest.raises(ExecutionPersistenceError):
        repo.save(second)
    monkeypatch.undo()

    assert repo.get(second.answer_id) is None
    assert repo.get(first.answer_id) == first
    fresh = FileExecutionRepository(path)
    assert fresh.get(first.answer_id) == first
    assert fresh.get(second.answer_id) is None
    assert _orphan_temp_files(path) == []


def test_process_crash_before_publication_preserves_history(
    tmp_path: Path,
) -> None:
    store = tmp_path / "executions.json"
    a_pairs = [("A", QUESTION, EXCERPT)]
    b_pairs = [("B", OTHER_QUESTION, EXCERPT)]

    ra, _, _ = _run_two_processes("exec", store, a_pairs, b_pairs, crash_b=True)
    _assert_worker_outcome(ra, "A")

    fresh = FileExecutionRepository(store)
    assert fresh.get(ra[0][1]) == execute_question(
        QUESTION, _ExcerptAdapter(EXCERPT)
    )
    data = json.loads(store.read_text(encoding="utf-8"))
    assert list(data["executions"]) == [ra[0][1]]  # nothing partial, nothing lost
    assert _orphan_temp_files(store) == []


# ── lock file is inert on disk ──────────────────────────────────────────────


def test_lock_file_is_inert_sidecar_not_store_content(tmp_path: Path) -> None:
    path = tmp_path / "executions.json"
    repo = FileExecutionRepository(path)
    repo.save(execute_question(QUESTION, _EmptyAdapter()))

    lock = tmp_path / "executions.json.lock"
    assert lock.exists()  # created by the coordinated save...
    assert lock.read_bytes() == b""  # ...and never written to
    # The store itself remains a clean, loadable document.
    fresh = FileExecutionRepository(path)
    assert len(fresh._executions) == 1


def test_store_without_prior_file_creates_coherently(tmp_path: Path) -> None:
    path = tmp_path / "fresh.json"
    repo = FileExecutionRepository(path)
    execution = execute_question(QUESTION, _EmptyAdapter())
    repo.save(execution)
    fresh = FileExecutionRepository(path)
    assert fresh.get(execution.answer_id) == execution
    # No pre-existing file means nothing to reconcile; the save path is the
    # same coordinated one either way.
    assert _orphan_temp_files(path) == []
