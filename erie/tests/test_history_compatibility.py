"""Focused regressions for persisted-history compatibility (OCME 015).

Proves that persisted execution history is recognized, preserved, and
safely handled across schema evolution:

- frozen V1 fixtures (never regenerated at runtime) load exactly, with
  every canonical identity intact, in this process and a fresh one;
- unknown envelope versions fail loudly without partial loading or
  rewriting the file;
- known-version malformed records (missing epistemic fields, unknown
  enum values, identity tampering) fail as corruption;
- the open-record policy for unknown extra fields is pinned explicitly;
- loading is observational: no read rewrites persisted bytes.

The fixtures under ``tests/fixtures/compatibility`` are frozen historical
bytes: they were generated once by the current serializer and committed,
and the tests never regenerate them.  If a future change to ERIE's
serializer makes one of these fixtures fail to load, that is exactly the
compatibility signal this suite exists to raise.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from erie.adapters.file import EvidenceStoreError, FileEvidenceStore
from erie.api.evidence import Evidence, EvidenceReference
from erie.application import FileExecutionRepository
from erie.application.exceptions import ExecutionPersistenceError
from erie.docket import create_docket
from erie.docket.exceptions import DocketRepositoryError
from erie.docket.file_repository import FileDocketRepository

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "compatibility"

V1_STORE = FIXTURES / "v1_execution_store.json"
V1_IDENTITY = FIXTURES / "v1_expected_identity.json"
NEWER_STORE = FIXTURES / "newer_version" / "execution_store_version_2.json"
UNKNOWN_FIELDS_STORE = FIXTURES / "unknown_extra_fields.json"
MALFORMED_STORES = sorted((FIXTURES / "malformed").glob("*.json"))

EXPECTED_IDENTITY = json.loads(V1_IDENTITY.read_text(encoding="utf-8"))


def _fixture_doc(path: Path) -> dict:  # type: ignore[type-arg]
    return json.loads(path.read_text(encoding="utf-8"))


def _answer_id() -> str:
    return EXPECTED_IDENTITY["answer_id"]


def _load_store(path: Path) -> FileExecutionRepository:
    return FileExecutionRepository(path)


# ── current frozen V1 fixture loads exactly ─────────────────────────────────


def test_frozen_v1_fixture_loads_exactly() -> None:
    repo = _load_store(V1_STORE)
    loaded = repo.get(_answer_id())
    assert loaded is not None
    assert loaded.target_id == EXPECTED_IDENTITY["target_id"]
    assert loaded.answer_id == EXPECTED_IDENTITY["answer_id"]
    assert loaded.trace_id == EXPECTED_IDENTITY["trace_id"]
    assert loaded.docket_id == EXPECTED_IDENTITY["docket_id"]
    assert loaded.state.value == EXPECTED_IDENTITY["state"]
    assert loaded.text == EXPECTED_IDENTITY["text"]


def test_repeated_compatibility_loads_are_deterministic() -> None:
    first = _load_store(V1_STORE).get(_answer_id())
    second = _load_store(V1_STORE).get(_answer_id())
    third = _load_store(V1_STORE).get(_answer_id())
    assert first is not None and second is not None and third is not None
    assert first == second == third


def test_all_malformed_fixtures_fail_loudly() -> None:
    # Missing required fields and unknown enum values are corruption of a
    # known-version record: every fixture here must be rejected, never
    # partially loaded or silently defaulted.
    for path in MALFORMED_STORES:
        with pytest.raises(ExecutionPersistenceError):
            _load_store(path)


def test_unknown_envelope_version_fails_loudly() -> None:
    with pytest.raises(ExecutionPersistenceError) as excinfo:
        _load_store(NEWER_STORE)
    message = str(excinfo.value)
    # The diagnostic must identify the version problem, not masquerade as
    # generic corruption.
    assert "schema version" in message
    assert "2" in message


@pytest.mark.parametrize("version", [0, 999, None, "1", ""])
def test_wrong_envelope_versions_are_rejected(
    tmp_path: Path, version: object
) -> None:
    # Note: a JSON float 1.0 compares equal to int 1 in Python and is
    # therefore indistinguishable from V1 at this boundary; a strict
    # type check would be a new contract, not a compatibility repair.
    # (JSON true/1 shares the same numeric-equality quirk.)
    doc = _fixture_doc(V1_STORE)
    doc["schema_version"] = version
    store = tmp_path / "version_variant.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError) as excinfo:
        _load_store(store)
    assert "schema version" in str(excinfo.value)


def test_wrong_format_name_is_rejected(tmp_path: Path) -> None:
    doc = _fixture_doc(V1_STORE)
    doc["format"] = "erie.execution.store.v2"
    store = tmp_path / "format_variant.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError) as excinfo:
        _load_store(store)
    assert "unsupported format" in str(excinfo.value)


# ── unknown extra fields: pinned open-record policy ─────────────────────────


def test_unknown_extra_fields_are_tolerated_at_every_layer() -> None:
    # Pinned policy: the V1 records are open at the envelope, record, and
    # nested-artifact layers.  A future writer may add fields; this
    # runtime reads past them without dropping its own history.
    repo = _load_store(UNKNOWN_FIELDS_STORE)
    loaded = repo.get(_answer_id())
    assert loaded is not None
    assert loaded.answer_id == EXPECTED_IDENTITY["answer_id"]


def test_unknown_extra_fields_are_not_carried_into_reconstruction() -> None:
    doc = _fixture_doc(UNKNOWN_FIELDS_STORE)
    doc["schema_version"] = 1  # neutralize the future envelope marker
    doc.pop("future_envelope_field")
    baseline_repo = _load_store(V1_STORE)
    variant_store = V1_STORE.with_name("variant_untracked.json")
    variant_store.write_text(json.dumps(doc), encoding="utf-8")
    try:
        variant_repo = _load_store(variant_store)
        assert (
            variant_repo.get(_answer_id()) == baseline_repo.get(_answer_id())
        )
    finally:
        variant_store.unlink()


# ── identity tampering remains corruption (OCME 011 preserved) ──────────────


@pytest.mark.parametrize(
    "mutate",
    [
        lambda doc, aid: doc["executions"][aid].__setitem__(
            "target_input", {}
        ),
        lambda doc, aid: doc["executions"][aid]["answer"].__setitem__(
            "answer_id", "rans_forged"
        ),
        lambda doc, aid: doc["executions"][aid]["trace"].__setitem__(
            "export_id", "atexp_forged"
        ),
        lambda doc, aid: doc["executions"][aid]["readiness"].__setitem__(
            "packet_id", "arpkt_forged"
        ),
    ],
    ids=["missing-target-input", "forged-answer-id", "forged-trace-id", "forged-packet-id"],
)
def test_identity_tampering_still_fails(
    tmp_path: Path, mutate: object
) -> None:
    doc = _fixture_doc(V1_STORE)
    aid = _answer_id()
    mutate(doc, aid)
    store = tmp_path / "tampered.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        _load_store(store)


# ── loading is observational: no rewrite-on-read ────────────────────────────


def test_load_does_not_rewrite_persisted_bytes() -> None:
    before = V1_STORE.read_bytes()
    _load_store(V1_STORE)
    assert V1_STORE.read_bytes() == before


def test_failed_version_check_does_not_rewrite_persisted_bytes(
    tmp_path: Path,
) -> None:
    doc = _fixture_doc(NEWER_STORE)
    store = tmp_path / "newer_copy.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    before = store.read_bytes()
    with pytest.raises(ExecutionPersistenceError):
        _load_store(store)
    assert store.read_bytes() == before


# ── fresh-process compatibility proof ───────────────────────────────────────


_LOADER = r"""
import json
import os
import sys

store = sys.argv[1]
sys.path.insert(0, os.getcwd() + os.sep + "src")
from erie.application import FileExecutionRepository

repo = FileExecutionRepository(store)
expected = json.loads(open(sys.argv[2], encoding="utf-8").read())
record = repo.get(expected["answer_id"])
assert record is not None, "fixture record not found"
assert record.target_id == expected["target_id"]
assert record.answer_id == expected["answer_id"]
assert record.trace_id == expected["trace_id"]
assert record.docket_id == expected["docket_id"]
assert record.state.value == expected["state"]
assert record.text == expected["text"]
print("OK")
"""


def test_fresh_process_loads_frozen_fixture(tmp_path: Path) -> None:
    # The subprocess imports only the authoritative source tree and reads
    # only the fixture path — no fixture regeneration, no copied source.
    env = {
        **os.environ,
        "PYTHONPATH": str(REPO_ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
    result = subprocess.run(
        [sys.executable, "-c", _LOADER, str(V1_STORE), str(V1_IDENTITY)],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env=env,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout


# ── docket and evidence envelopes: version + no-rewrite parity ──────────────


def test_docket_envelope_rejects_unknown_version(tmp_path: Path) -> None:
    path = tmp_path / "dockets.json"
    repository = FileDocketRepository(path)
    docket = create_docket("compat timeline", ("canonical_015",))
    repository.save(docket)
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["schema_version"] = 2
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(DocketRepositoryError) as excinfo:
        FileDocketRepository(path)
    assert "schema version" in str(excinfo.value)


def test_docket_envelope_load_does_not_rewrite(tmp_path: Path) -> None:
    path = tmp_path / "dockets.json"
    repository = FileDocketRepository(path)
    docket = create_docket("compat timeline", ("canonical_015",))
    repository.save(docket)
    before = path.read_bytes()
    FileDocketRepository(path).get(docket.docket_id)
    assert path.read_bytes() == before


def test_evidence_envelope_rejects_unknown_version(tmp_path: Path) -> None:
    path = tmp_path / "evidence.json"
    store = FileEvidenceStore(path)
    reference = EvidenceReference(
        source_id="src-015",
        location="loc/015",
        acquired_at=__import__("datetime").datetime(2026, 1, 1, 12, 0, 0),
    )
    store.put(Evidence(content="compat evidence", reference=reference))
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["schema_version"] = 2
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(EvidenceStoreError) as excinfo:
        FileEvidenceStore(path)
    assert "schema version" in str(excinfo.value)


def test_evidence_envelope_load_does_not_rewrite(tmp_path: Path) -> None:
    path = tmp_path / "evidence.json"
    store = FileEvidenceStore(path)
    reference = EvidenceReference(
        source_id="src-015",
        location="loc/015",
        acquired_at=__import__("datetime").datetime(2026, 1, 1, 12, 0, 0),
    )
    store.put(Evidence(content="compat evidence", reference=reference))
    before = path.read_bytes()
    FileEvidenceStore(path).get(reference)
    assert path.read_bytes() == before


# ── the readiness silent-default defect is closed at the owning boundary ────


@pytest.mark.parametrize(
    ("field", "old_default"),
    [
        ("next_action", "wait"),
        ("readiness_state", "not_ready"),
        ("target_objective", ""),
        ("reason", ""),
    ],
    ids=[
        "next-action-was-fabricated-WAIT",
        "readiness-state-was-fabricated-NOT_READY",
        "target-objective-was-fabricated-empty",
        "reason-was-fabricated-empty",
    ],
)
def test_readiness_epistemic_fields_are_required(
    tmp_path: Path, field: str, old_default: str
) -> None:
    doc = _fixture_doc(V1_STORE)
    aid = _answer_id()
    del doc["executions"][aid]["readiness"][field]
    store = tmp_path / f"missing_{field}.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        _load_store(store)


@pytest.mark.parametrize("field", ["answer_id", "draft_id", "state", "text"])
def test_answer_epistemic_fields_are_required(
    tmp_path: Path, field: str
) -> None:
    doc = _fixture_doc(V1_STORE)
    aid = _answer_id()
    del doc["executions"][aid]["answer"][field]
    store = tmp_path / f"missing_answer_{field}.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        _load_store(store)


@pytest.mark.parametrize("field", ["export_id", "state", "text"])
def test_trace_epistemic_fields_are_required(
    tmp_path: Path, field: str
) -> None:
    doc = _fixture_doc(V1_STORE)
    aid = _answer_id()
    del doc["executions"][aid]["trace"][field]
    store = tmp_path / f"missing_trace_{field}.json"
    store.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ExecutionPersistenceError):
        _load_store(store)
