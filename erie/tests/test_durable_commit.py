"""Focused regressions for the durable commit boundary (OCME 014).

Proves what a successful first-party file-store save means with respect to
durable storage: the durable-publication sequence (unique temp → write →
flush → fsync → atomic replace → best-available directory durability)
completes *before* ``save`` reports success, every pre-publication failure
leaves the prior committed history and in-memory state exactly as they
were, and a post-replace durability failure is reported honestly instead
of being acknowledged as a confirmed durable commit.

Platform note: on Windows the buffered write/close of the temporary file
go through C I/O and are not observable through Python-level ``os`` hooks.
The ordering facts asserted here are those observable at the OS boundary —
``fsync`` of the temp file strictly before ``replace`` — plus the
publication outcome under injected faults at every controllable point.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

import pytest

from erie.adapters.file import EvidenceStoreError, FileEvidenceStore
from erie.api.evidence import Evidence, EvidenceReference
from erie.application import FileExecutionRepository, execute_question
from erie.application.exceptions import ExecutionPersistenceError
from erie.docket import create_docket
from erie.docket.exceptions import DocketRepositoryError
from erie.docket.file_repository import FileDocketRepository
from erie.shared import durable
from erie.target.retrieval import RetrievalStep

REPO_ROOT = Path(__file__).resolve().parent.parent

QUESTION = "Who signed the contract?"
OTHER_QUESTION = "Who witnessed the delivery?"


class _EmptyAdapter:
    def retrieve(self, step: RetrievalStep) -> list:
        return []


def _execution(question: str = QUESTION):
    return execute_question(question, _EmptyAdapter())


def _orphan_temp_files(path: Path) -> list[Path]:
    return sorted(path.parent.glob(path.name + ".*.tmp"))


# ── publication observation and fault injection scaffolding ─────────────────


class _PublicationSpy:
    """Records the observable OS-level durable-publication sequence.

    Patches ``os.open``/``os.fsync``/``os.replace`` (and ``os.write``/
    ``os.close`` for completeness) for the context duration, tagging only
    operations on a store's unique ``.tmp`` file.
    """

    def __init__(self) -> None:
        self.calls: list[str] = []
        self._tmp_fds: set[int] = set()
        self._real = {
            name: getattr(os, name)
            for name in ("open", "write", "fsync", "close", "replace")
        }

    def __enter__(self) -> "_PublicationSpy":
        real, spy = self._real, self

        def open_hook(path, flags, *args, **kwargs):
            fd = real["open"](path, flags, *args, **kwargs)
            if str(path).endswith(".tmp"):
                spy._tmp_fds.add(fd)
                spy.calls.append("create")
            elif fd in spy._tmp_fds:
                # The tmp fd was closed without going through os.close
                # (C-level close via os.fdopen) and its number reused for
                # a non-tmp file (e.g. the directory fsync): stop tagging.
                spy._tmp_fds.discard(fd)
            return fd

        def write_hook(fd, data):
            if fd in spy._tmp_fds:
                spy.calls.append("write")
            return real["write"](fd, data)

        def fsync_hook(fd):
            if fd in spy._tmp_fds:
                spy.calls.append("fsync")
            return real["fsync"](fd)

        def close_hook(fd):
            if fd in spy._tmp_fds:
                spy.calls.append("close")
                spy._tmp_fds.discard(fd)
            return real["close"](fd)

        def replace_hook(src, dst):
            if str(src).endswith(".tmp"):
                spy.calls.append("replace")
            return real["replace"](src, dst)

        os.open, os.write, os.fsync, os.close, os.replace = (
            open_hook,
            write_hook,
            fsync_hook,
            close_hook,
            replace_hook,
        )
        return self

    def __exit__(self, *exc_info: object) -> None:
        for name, fn in self._real.items():
            setattr(os, name, fn)


class _FailingHandle:
    """Proxy over a buffered handle whose ``write`` or ``flush`` fails."""

    def __init__(self, handle: object, fail_attr: str) -> None:
        self._handle = handle
        self._fail_attr = fail_attr

    def _fail(self, *args: object) -> None:
        raise OSError(5, f"injected failure at {self._fail_attr}")

    def __getattr__(self, name: str) -> object:
        if name == self._fail_attr:
            return self._fail
        return getattr(self._handle, name)

    def __enter__(self) -> "_FailingHandle":
        self._handle.__enter__()  # type: ignore[attr-defined]
        return self

    def __exit__(self, *exc_info: object) -> object:
        return self._handle.__exit__(*exc_info)  # type: ignore[attr-defined]


class _Fault:
    """Injects one OSError at a chosen pre-publication boundary.

    Boundaries: ``before-temp-creation`` (temp open fails), ``during-write``
    (buffered write fails), ``during-flush`` (buffered flush fails),
    ``during-fsync`` (file fsync fails), ``during-replace`` (atomic replace
    fails).  Every hook restores the real ``os`` attribute on exit.
    """

    def __init__(self, boundary: str) -> None:
        self.boundary = boundary
        self._tmp_fds: set[int] = set()
        self._real = {
            name: getattr(os, name)
            for name in ("open", "fdopen", "fsync", "replace")
        }

    def __enter__(self) -> "_Fault":
        real, fault = self._real, self

        def open_hook(path, flags, *args, **kwargs):
            if (
                fault.boundary == "before-temp-creation"
                and str(path).endswith(".tmp")
            ):
                raise OSError(5, "injected failure before temp creation")
            fd = real["open"](path, flags, *args, **kwargs)
            if str(path).endswith(".tmp"):
                fault._tmp_fds.add(fd)
            return fd

        def fdopen_hook(fd, mode="wb", *args, **kwargs):
            handle = real["fdopen"](fd, mode, *args, **kwargs)
            if fd in fault._tmp_fds and fault.boundary in (
                "during-write",
                "during-flush",
            ):
                return _FailingHandle(handle, fault.boundary.removeprefix("during-"))
            return handle

        def fsync_hook(fd):
            if fault.boundary == "during-fsync" and fd in fault._tmp_fds:
                raise OSError(5, "injected failure during file fsync")
            return real["fsync"](fd)

        def replace_hook(src, dst):
            if fault.boundary == "during-replace" and str(src).endswith(".tmp"):
                raise OSError(5, "injected failure during replace")
            return real["replace"](src, dst)

        os.open, os.fdopen, os.fsync, os.replace = (
            open_hook,
            fdopen_hook,
            fsync_hook,
            replace_hook,
        )
        return self

    def __exit__(self, *exc_info: object) -> None:
        for name, fn in self._real.items():
            setattr(os, name, fn)


# ── successful saves complete durable publication before returning ──────────


@pytest.mark.parametrize("build", ["executions", "dockets", "evidence"])
def test_successful_save_completes_durable_publication(
    tmp_path: Path, build: str
) -> None:
    store = tmp_path / f"{build}.json"
    with _PublicationSpy() as spy:
        if build == "executions":
            persist = FileExecutionRepository(store)
            record = _execution()
            persist.save(record)
            identity = record.answer_id
        elif build == "dockets":
            persist = FileDocketRepository(store)
            record = create_docket("durable timeline", ("canonical_d014",))
            persist.save(record)
            identity = record.docket_id
        else:
            persist = FileEvidenceStore(store)
            reference = EvidenceReference(
                source_id="src-d014",
                location="loc/d014",
                acquired_at=datetime(2026, 1, 1, 12, 0, 0),
            )
            record = Evidence(content="durable evidence", reference=reference)
            persist.put(record)
            identity = reference.location

    # fsync of the temp file strictly precedes publication.
    assert spy.calls == ["create", "fsync", "replace"], spy.calls
    # The record is durably published and readable by a fresh instance.
    assert store.exists()
    assert identity in store.read_text(encoding="utf-8")
    assert _orphan_temp_files(store) == []


# ── pre-publication failures preserve prior committed history ───────────────


@pytest.mark.parametrize("boundary", ["before-temp-creation", "during-write"])
def test_pre_publication_failure_preserves_prior_history(
    tmp_path: Path, boundary: str
) -> None:
    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    survivor = _execution(QUESTION)
    persist.save(survivor)

    with _Fault(boundary):
        with pytest.raises(ExecutionPersistenceError):
            persist.save(_execution(OTHER_QUESTION))

    # Memory did not claim the failed record.
    assert set(persist._executions) == {survivor.answer_id}
    # Disk still holds exactly the prior committed history.
    data = json.loads(store.read_text(encoding="utf-8"))
    assert set(data["executions"]) == {survivor.answer_id}
    assert _orphan_temp_files(store) == []


@pytest.mark.parametrize("boundary", ["during-flush", "during-fsync", "during-replace"])
def test_flush_sync_and_replace_failures_preserve_prior_history(
    tmp_path: Path, boundary: str
) -> None:
    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    survivor = _execution(QUESTION)
    persist.save(survivor)

    with _Fault(boundary):
        with pytest.raises(ExecutionPersistenceError):
            persist.save(_execution(OTHER_QUESTION))

    assert set(persist._executions) == {survivor.answer_id}
    fresh = FileExecutionRepository(store)
    assert fresh.get(survivor.answer_id) == survivor
    assert _orphan_temp_files(store) == []


def test_docket_store_failure_preserves_memory_and_disk(tmp_path: Path) -> None:
    store = tmp_path / "dockets.json"
    persist = FileDocketRepository(store)
    survivor = create_docket("survivor timeline", ("canonical_aaa",))
    persist.save(survivor)

    with _Fault("during-write"):
        with pytest.raises(DocketRepositoryError):
            persist.save(create_docket("doomed timeline", ("canonical_bbb",)))

    assert set(persist._dockets) == {survivor.docket_id}
    fresh = FileDocketRepository(store)
    assert fresh.get(survivor.docket_id) == survivor
    assert _orphan_temp_files(store) == []


def test_evidence_store_failure_preserves_memory_and_disk(tmp_path: Path) -> None:
    store = tmp_path / "evidence.json"
    persist = FileEvidenceStore(store)
    survivor_ref = EvidenceReference(
        source_id="src-keep",
        location="loc/keep",
        acquired_at=datetime(2026, 1, 1, 12, 0, 0),
    )
    persist.put(Evidence(content="kept", reference=survivor_ref))
    doomed_ref = EvidenceReference(
        source_id="src-lose",
        location="loc/lose",
        acquired_at=datetime(2026, 1, 1, 12, 0, 1),
    )

    with _Fault("during-write"):
        with pytest.raises(EvidenceStoreError):
            persist.put(Evidence(content="lost", reference=doomed_ref))

    with pytest.raises(KeyError):
        persist.get(doomed_ref)
    fresh = FileEvidenceStore(store)
    assert fresh.get(survivor_ref).content == "kept"
    assert _orphan_temp_files(store) == []


# ── post-replace durability failure is honest, not silent success ───────────


def test_post_replace_durability_failure_is_reported_honestly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    survivor = _execution(QUESTION)
    persist.save(survivor)
    incoming = _execution(OTHER_QUESTION)

    def failing_directory_durability(directory: Path) -> None:
        raise OSError(5, "injected post-replace durability failure")

    monkeypatch.setattr(durable, "_persist_directory", failing_directory_durability)
    with pytest.raises(ExecutionPersistenceError):
        persist.save(incoming)
    monkeypatch.undo()

    # The record IS published (replace already happened); the save reports
    # failure anyway instead of acknowledging an unconfirmed durable commit.
    data = json.loads(store.read_text(encoding="utf-8"))
    assert set(data["executions"]) == {survivor.answer_id, incoming.answer_id}
    # Memory did not silently commit as though success was confirmed.
    assert set(persist._executions) == {survivor.answer_id}
    assert _orphan_temp_files(store) == []


# ── memory never commits before durable publication ─────────────────────────


def test_memory_commits_only_after_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import erie.application.persistence as persistence_module

    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    persist.save(_execution(QUESTION))

    memory_states: list[bool] = []
    original = durable.durable_atomic_replace

    def observing_publication(target: Path, data: bytes) -> None:
        # Before publication completes, the incoming record must not be
        # visible in repository memory.
        memory_states.append(incoming.answer_id in persist._executions)
        original(target, data)

    monkeypatch.setattr(persistence_module, "durable_atomic_replace", observing_publication)
    incoming = _execution(OTHER_QUESTION)
    persist.save(incoming)
    monkeypatch.undo()

    assert memory_states == [False]
    assert incoming.answer_id in persist._executions


# ── process-boundary proofs: deterministic fault points, real processes ─────


_CRASH_WORKER = r"""
import os
import sys

repo_root, store, mode, ready = sys.argv[1:5]
sys.path.insert(0, repo_root + os.sep + "src")

from erie.application import FileExecutionRepository, execute_question
from erie.shared import durable


class _EmptyAdapter:
    def retrieve(self, step):
        return []


persist = FileExecutionRepository(store)
persist.save(execute_question("Who signed the contract?", _EmptyAdapter()))

if mode == "crash_before_publication":
    def crashing_replace(src, dst):
        # The temp file is already durable; die before publication.
        os._exit(9)

    os.replace = crashing_replace
elif mode == "crash_after_publication_before_ack":
    def crashing_directory_durability(directory):
        # The replace already published the record; die before the save
        # can acknowledge a confirmed durable commit.
        os._exit(9)

    durable._persist_directory = crashing_directory_durability

with open(ready, "w", encoding="utf-8") as fh:
    fh.write("armed")
try:
    persist.save(execute_question("Who witnessed the delivery?", _EmptyAdapter()))
except BaseException:
    pass
"""

_LOADER = r"""
import json
import os
import sys

repo_root, store = sys.argv[1:3]
sys.path.insert(0, repo_root + os.sep + "src")
from erie.application import FileExecutionRepository

persist = FileExecutionRepository(store)
records = sorted(
    (record.target_id, record.answer_id) for record in persist._executions.values()
)
temps = sorted(p.name for p in persist._path.parent.glob(persist._path.name + ".*.tmp"))
print(json.dumps({"records": records, "orphan_temps": temps}))
"""


def _run_worker(script: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "PYTHONPATH": str(REPO_ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    return subprocess.run(
        [sys.executable, "-c", script, str(REPO_ROOT), *args],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
        timeout=120,
    )


def _crash_worker(store: Path, mode: str) -> None:
    ready = str(store) + ".ready"
    if os.path.exists(ready):
        os.unlink(ready)
    result = _run_worker(_CRASH_WORKER, str(store), mode, ready)
    assert result.returncode == 9, (
        f"worker exit {result.returncode}: {result.stderr}"
    )
    assert os.path.exists(ready), "worker never reached its fault point"


def test_process_death_before_publication_preserves_history(tmp_path: Path) -> None:
    store = tmp_path / "executions.json"
    _crash_worker(store, "crash_before_publication")

    # A fresh process sees only the prior committed history; the durable
    # orphan temp left by the dead writer cannot masquerade as store state.
    expected = (_execution().target_id, _execution().answer_id)
    loaded = _run_worker(_LOADER, str(store))
    assert loaded.returncode == 0, loaded.stderr
    state = json.loads(loaded.stdout)
    assert state["records"] == [list(expected)]
    assert len(state["orphan_temps"]) == 1


def test_process_death_after_publication_keeps_published_record(tmp_path: Path) -> None:
    store = tmp_path / "executions.json"
    _crash_worker(store, "crash_after_publication_before_ack")

    # Publication completed before the crash, so a fresh process sees the
    # published record even though the writer never acknowledged success.
    seed, published = _execution(), _execution(OTHER_QUESTION)
    expected = sorted(
        [
            [seed.target_id, seed.answer_id],
            [published.target_id, published.answer_id],
        ]
    )
    loaded = _run_worker(_LOADER, str(store))
    assert loaded.returncode == 0, loaded.stderr
    state = json.loads(loaded.stdout)
    assert state["records"] == expected
    assert state["orphan_temps"] == []


def test_normal_save_then_fresh_process_loads_committed_result(tmp_path: Path) -> None:
    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    execution = _execution()
    persist.save(execution)

    loaded = _run_worker(_LOADER, str(store))
    assert loaded.returncode == 0, loaded.stderr
    assert json.loads(loaded.stdout)["records"] == [
        [execution.target_id, execution.answer_id]
    ]


# ── lock/durability interaction and OCME 012/013 preservation ────────────────


def test_durability_failure_releases_lock_and_allows_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import erie.application.persistence as persistence_module

    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    persist.save(_execution(QUESTION))

    original = durable.durable_atomic_replace
    calls = {"n": 0}

    def flaky_publication(target: Path, data: bytes) -> None:
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError(5, "injected one-shot publication failure")
        original(target, data)

    monkeypatch.setattr(persistence_module, "durable_atomic_replace", flaky_publication)
    with pytest.raises(ExecutionPersistenceError):
        persist.save(_execution(OTHER_QUESTION))
    # Memory did not claim the failed record before the retry.
    assert len(persist._executions) == 1

    monkeypatch.undo()
    # The lock was released by the failure: an immediate retry succeeds.
    persist.save(_execution(OTHER_QUESTION))
    fresh = FileExecutionRepository(store)
    assert len(fresh._executions) == 2
    assert _orphan_temp_files(store) == []


def test_concurrent_durable_saves_remain_serialized(tmp_path: Path) -> None:
    store = tmp_path / "executions.json"
    persist = FileExecutionRepository(store)
    persist.save(_execution())

    rounds = 6
    start = threading.Barrier(2)

    def writer(tag: str) -> None:
        repo = FileExecutionRepository(store)
        start.wait()
        for i in range(rounds):
            repo.save(_execution(f"{tag}{i}"))

    threads = [
        threading.Thread(target=writer, args=("a",)),
        threading.Thread(target=writer, args=("b",)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    fresh = FileExecutionRepository(store)
    assert len(fresh._executions) == 1 + 2 * rounds
    assert _orphan_temp_files(store) == []
