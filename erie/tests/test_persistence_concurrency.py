"""Concurrent-persistence regressions (OCME 012).

The three first-party file stores (``FileExecutionRepository``,
``FileDocketRepository``, ``FileEvidenceStore``) publish whole JSON documents
through ``os.replace``. These tests pin the two guarantees the stores actually
document — and that a shared temporary file once broke:

1. a published store is always one whole, self-consistent document
   (a concurrent save must never tear it);
2. a failed save leaves the repository exactly as it was: memory untouched,
   durable file intact, no orphaned temporary files.

Cross-process lost updates and same-id saves through separate repository
instances require writer coordination (locking or a coordination protocol)
and are recorded as OCME 012 UNDEFINED POLICY findings, not decided here.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path

import pytest

from erie.adapters.file import EvidenceStoreError, FileEvidenceStore
from erie.api.evidence import Evidence, EvidenceReference
from erie.application import (
    FileExecutionRepository,
    execute_question,
)
from erie.application.exceptions import ExecutionPersistenceError
from erie.docket import create_docket
from erie.docket.exceptions import DocketRepositoryError
from erie.docket.file_repository import FileDocketRepository


class _EmptyAdapter:
    def retrieve(self, step):
        return []


def _execution(tag: str = ""):
    question = "Who signed the contract?" if not tag else (
        f"Who signed the contract? ({tag})"
    )
    return execute_question(question, _EmptyAdapter())


def _orphan_temp_files(path: Path) -> list[Path]:
    return sorted(path.parent.glob(path.name + ".*.tmp"))


# ── Guarantee 1: concurrent saves never tear the published store ────────────


def test_concurrent_saves_publish_whole_store(tmp_path: Path) -> None:
    path = tmp_path / "executions.json"
    seed = _execution()
    persist = FileExecutionRepository(path)
    persist.save(seed)

    rounds = 12
    start = threading.Barrier(2)

    def writer(tag: str) -> None:
        repo = FileExecutionRepository(path)
        start.wait()
        for i in range(rounds):
            try:
                repo.save(_execution(f"{tag}{i}"))
            except ExecutionPersistenceError:
                # Windows can transiently refuse a concurrent replace. The
                # save fails loudly; the store itself must remain valid.
                pass

    threads = [
        threading.Thread(target=writer, args=("a",)),
        threading.Thread(target=writer, args=("b",)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    # The published store is one whole document in the canonical format.
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["format"] == "erie.execution.store"
    assert isinstance(data["executions"], dict)
    # The seed survived every concurrent rewrite.
    assert seed.answer_id in data["executions"]
    # No writer left a temporary file behind.
    assert _orphan_temp_files(path) == []


def test_concurrent_saves_every_intermediate_read_is_whole(
    tmp_path: Path,
) -> None:
    path = tmp_path / "executions.json"
    persist = FileExecutionRepository(path)
    persist.save(_execution())

    rounds = 10
    read_views: list[int] = []
    read_errors: list[str] = []
    start = threading.Barrier(2)

    def writer() -> None:
        repo = FileExecutionRepository(path)
        start.wait()
        for i in range(rounds):
            try:
                repo.save(_execution(f"w{i}"))
            except ExecutionPersistenceError:
                pass  # transient Windows replace failure; store stays valid

    def reader() -> None:
        start.wait()
        for _ in range(rounds):
            try:
                repo = FileExecutionRepository(path)
                read_views.append(len(repo._executions))
            except Exception as exc:  # noqa: BLE001
                read_errors.append(type(exc).__name__)

    threads = [threading.Thread(target=writer), threading.Thread(target=reader)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    # Every open during concurrent saves saw a whole, valid document —
    # never a torn one. (Before the per-writer temp-file repair this read
    # the torn bytes another writer had appended.)
    assert read_errors == []
    assert read_views == sorted(read_views)  # monotonic growth only


# ── Guarantee 2: a failed save leaves the repository exactly as it was ──────


def test_failed_execution_save_is_invisible_everywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "executions.json"
    first = _execution()
    repo = FileExecutionRepository(path)
    repo.save(first)

    second = _execution("second")

    def crashing_replace(src, dst):
        raise OSError("simulated crash before replace")

    monkeypatch.setattr(os, "replace", crashing_replace)
    with pytest.raises(ExecutionPersistenceError):
        repo.save(second)

    # Memory unchanged in content (OCME 013 reconciliation re-creates
    # in-memory state from durable state on each save, so identity is by
    # value), durable store unchanged, no temp file orphaned.
    assert repo.get(second.answer_id) is None
    assert repo.get(first.answer_id) == first
    fresh = FileExecutionRepository(path)
    assert fresh.get(first.answer_id) is not None
    assert fresh.get(second.answer_id) is None
    assert _orphan_temp_files(path) == []


def test_failed_docket_save_leaves_memory_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "dockets.json"
    repo = FileDocketRepository(path)
    doomed = create_docket("establish timeline", ("ev-a", "ev-b"))
    survivor = create_docket("establish timeline", ("ev-c",))

    def crashing_replace(src, dst):
        raise OSError("simulated crash before durable write")

    monkeypatch.setattr(os, "replace", crashing_replace)
    with pytest.raises(DocketRepositoryError):
        repo.save(doomed)
    monkeypatch.undo()

    # The failed record exists in memory or on disk nowhere.
    assert repo.get(doomed.docket_id) is None

    # A later unrelated save must not durably write the failed record.
    repo.save(survivor)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert doomed.docket_id not in data["dockets"]
    assert survivor.docket_id in data["dockets"]


def test_failed_evidence_put_leaves_memory_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "evidence.json"
    store = FileEvidenceStore(path)
    evidence = Evidence(
        content="kept",
        reference=EvidenceReference(
            source_id="src-1",
            location="loc/1",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        ),
    )
    store.put(evidence)
    doomed = Evidence(
        content="lost",
        reference=EvidenceReference(
            source_id="src-2",
            location="loc/2",
            acquired_at=datetime(2026, 1, 1, 12, 0, 1),
        ),
    )

    def crashing_replace(src, dst):
        raise OSError("simulated crash before durable write")

    monkeypatch.setattr(os, "replace", crashing_replace)
    with pytest.raises(EvidenceStoreError):
        store.put(doomed)

    with pytest.raises(KeyError):
        store.get(doomed.reference)
    fresh = FileEvidenceStore(path)
    assert fresh.get(evidence.reference).content == "kept"


# ── Distinct saves get distinct temp files (the tear mechanism) ────────────


def test_temp_file_name_is_per_writer_unique(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "executions.json"
    repo = FileExecutionRepository(path)
    seen: list[Path] = []
    real_replace_calls: list[tuple[Path, Path]] = []

    import os

    real_replace = os.replace

    def spy_replace(src, dst):
        seen.append(Path(src))
        real_replace_calls.append((Path(src), Path(dst)))
        return real_replace(src, dst)

    monkeypatch.setattr(os, "replace", spy_replace)
    repo.save(_execution("one"))
    repo.save(_execution("two"))

    assert len(real_replace_calls) == 2
    first_tmp, second_tmp = (src for src, _ in real_replace_calls)
    assert first_tmp != second_tmp  # never the same temp file twice
    assert all(name.name.endswith(".tmp") for name in seen)
    assert _orphan_temp_files(path) == []
