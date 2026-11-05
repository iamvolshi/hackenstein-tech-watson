"""Tests for the durable file-backed EvidenceStore.

These prove ERIE can persist canonical Evidence through a first-party durable
EvidenceStore, terminate completely, restart in a new process, resolve the store
through the public container/adapter interface, and recover the exact same
evidence without assistance from a consuming application.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime

import pytest

from erie.adapters import FileEvidenceStore, MemoryEvidenceStore, register_file_storage
from erie.adapters.file.evidence_store import EvidenceStoreError
from erie.api.evidence import Evidence, EvidenceReference, EvidenceStore
from erie.core.container import Container
from erie.evidence import canonical_id


def _evidence(
    content: str,
    source_id: str = "source_a",
    location: str = "loc_a",
    acquired_at: datetime = datetime(1970, 1, 1),
    metadata: dict | None = None,
) -> Evidence:
    return Evidence(
        content=content,
        reference=EvidenceReference(
            source_id=source_id, location=location, acquired_at=acquired_at
        ),
        metadata=dict(metadata or {}),
    )


def _reference(
    source_id: str = "source_a",
    location: str = "loc_a",
    acquired_at: datetime = datetime(1970, 1, 1),
) -> EvidenceReference:
    return EvidenceReference(
        source_id=source_id, location=location, acquired_at=acquired_at
    )


class TestStoreOperations:
    def test_put_and_get(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        evidence = _evidence("durable content")
        store.put(evidence)
        assert store.get(evidence.reference) == evidence

    def test_get_unknown_raises_keyerror(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        with pytest.raises(KeyError):
            store.get(_reference())

    def test_find_substring(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        store.put(_evidence("alpha transfer", source_id="s1", location="l1"))
        store.put(_evidence("beta withdrawal", source_id="s2", location="l2"))
        result = store.find("transfer")
        assert len(result) == 1
        assert result.items[0].content == "alpha transfer"

    def test_find_empty_query_returns_all(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        store.put(_evidence("a", source_id="s1", location="l1"))
        store.put(_evidence("b", source_id="s2", location="l2"))
        assert len(store.find("")) == 2

    def test_multiple_records_persist(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        first = _evidence("first")
        second = _evidence("second", source_id="source_b", location="loc_b")
        store.put(first)
        store.put(second)
        reopened = FileEvidenceStore(tmp_path / "store.json")
        assert reopened.get(first.reference) == first
        assert reopened.get(second.reference) == second

    def test_put_overwrites_by_reference(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        original = _evidence("original")
        store.put(original)
        replacement = _evidence("replacement")
        store.put(replacement)
        assert store.get(original.reference).content == "replacement"

    def test_failed_put_leaves_store_state_unchanged(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        first = _evidence("durable record")
        store.put(first)
        real_replace = os.replace

        def failing_replace(src, dst):
            raise OSError("simulated durability failure")

        os.replace = failing_replace
        try:
            with pytest.raises(EvidenceStoreError, match="simulated durability failure"):
                store.put(_evidence("record that fails to persist"))
        finally:
            os.replace = real_replace

        assert len(store._records) == 1
        assert store.get(first.reference) == first
        reopened = FileEvidenceStore(tmp_path / "store.json")
        assert reopened.get(first.reference) == first
        assert len(reopened._records) == 1


class TestRoundTrip:
    def test_exact_evidence_round_trip(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        store = FileEvidenceStore(path)
        evidence = _evidence(
            "exact content",
            metadata={"tag": "financial", "kind": "ledger"},
        )
        store.put(evidence)
        reopened = FileEvidenceStore(path)
        assert reopened.get(evidence.reference) == evidence
        assert reopened.get(evidence.reference).metadata == evidence.metadata

    def test_canonical_identity_preserved(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        store = FileEvidenceStore(path)
        evidence = _evidence("identity preserved")
        store.put(evidence)
        before = canonical_id(evidence.content)
        reopened = FileEvidenceStore(path)
        recovered = reopened.get(evidence.reference)
        assert canonical_id(recovered.content) == before

    def test_deterministic_representation(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        first = FileEvidenceStore(path)
        first.put(_evidence("a"))
        first.put(_evidence("b", source_id="source_b", location="loc_b"))
        first_content = path.read_text(encoding="utf-8")

        other_path = tmp_path / "other.json"
        second = FileEvidenceStore(other_path)
        second.put(_evidence("b", source_id="source_b", location="loc_b"))
        second.put(_evidence("a"))
        second_content = other_path.read_text(encoding="utf-8")
        assert first_content == second_content


class TestCorruption:
    def test_malformed_rejection(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        path.write_text("not json at all", encoding="utf-8")
        with pytest.raises(EvidenceStoreError, match="malformed"):
            FileEvidenceStore(path)

    def test_unsupported_schema_version(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        path.write_text(
            json.dumps({"format": "erie.evidence.store", "schema_version": 99, "records": []}),
            encoding="utf-8",
        )
        with pytest.raises(EvidenceStoreError, match="schema version"):
            FileEvidenceStore(path)

    def test_unsupported_format(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        path.write_text(
            json.dumps({"format": "other", "schema_version": 1, "records": []}),
            encoding="utf-8",
        )
        with pytest.raises(EvidenceStoreError, match="unsupported format"):
            FileEvidenceStore(path)

    def test_corrupted_record_rejected(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        store = FileEvidenceStore(path)
        store.put(_evidence("original content"))
        data = json.loads(path.read_text(encoding="utf-8"))
        data["records"][0]["content"] = "tampered content"
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(EvidenceStoreError, match="fingerprint"):
            FileEvidenceStore(path)

    def test_incomplete_record_rejected(self, tmp_path) -> None:
        path = tmp_path / "store.json"
        path.write_text(
            json.dumps(
                {
                    "format": "erie.evidence.store",
                    "schema_version": 1,
                    "records": [{"content": "no reference"}],
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(EvidenceStoreError):
            FileEvidenceStore(path)


class TestCoexistenceAndRegistration:
    def test_memory_store_unchanged(self) -> None:
        store = MemoryEvidenceStore()
        evidence = _evidence("in memory")
        store.put(evidence)
        assert store.get(evidence.reference) == evidence

    def test_file_and_memory_independent(self, tmp_path) -> None:
        file_container = Container()
        register_file_storage(file_container, str(tmp_path / "store.json"))
        memory_container = Container()
        from erie.adapters import register_memory_storage

        register_memory_storage(memory_container)
        assert isinstance(file_container.resolve(EvidenceStore), FileEvidenceStore)
        assert isinstance(memory_container.resolve(EvidenceStore), MemoryEvidenceStore)

    def test_container_resolution(self, tmp_path) -> None:
        container = Container()
        register_file_storage(container, str(tmp_path / "store.json"))
        store = container.resolve(EvidenceStore)
        assert isinstance(store, FileEvidenceStore)
        evidence = _evidence("resolved")
        store.put(evidence)
        assert container.resolve(EvidenceStore).get(evidence.reference) == evidence


class TestProcessBoundary:
    def test_genuine_process_boundary_recovery(self, tmp_path) -> None:
        path = str(tmp_path / "store.json")
        content = "durable across restart"

        writer = (
            "import sys\n"
            "from datetime import datetime\n"
            "from erie.api.evidence import Evidence, EvidenceReference, EvidenceStore\n"
            "from erie.adapters import register_file_storage\n"
            "from erie.core.container import Container\n"
            "path, content = sys.argv[1], sys.argv[2]\n"
            "container = Container()\n"
            "register_file_storage(container, path)\n"
            "store = container.resolve(EvidenceStore)\n"
            "store.put(Evidence(content=content, reference=EvidenceReference(\n"
            "    source_id='source_p', location='loc_p', acquired_at=datetime(1970, 1, 1))))\n"
        )
        reader = (
            "import sys\n"
            "from datetime import datetime\n"
            "from erie.api.evidence import Evidence, EvidenceReference, EvidenceStore\n"
            "from erie.evidence import canonical_id\n"
            "from erie.adapters import register_file_storage\n"
            "from erie.core.container import Container\n"
            "path, content = sys.argv[1], sys.argv[2]\n"
            "container = Container()\n"
            "register_file_storage(container, path)\n"
            "store = container.resolve(EvidenceStore)\n"
            "recovered = store.get(EvidenceReference(\n"
            "    source_id='source_p', location='loc_p', acquired_at=datetime(1970, 1, 1)))\n"
            "assert recovered.content == content\n"
            "assert canonical_id(recovered.content) == canonical_id(content)\n"
            "print(recovered.content)\n"
        )

        writer_result = subprocess.run(
            [sys.executable, "-c", writer, path, content],
            capture_output=True,
            text=True,
        )
        assert writer_result.returncode == 0, writer_result.stderr

        reader_result = subprocess.run(
            [sys.executable, "-c", reader, path, content],
            capture_output=True,
            text=True,
        )
        assert reader_result.returncode == 0, reader_result.stderr
        assert content in reader_result.stdout


@pytest.mark.parametrize(
    "source_id,location",
    [(123, "loc"), ("source", 456)],
)
def test_put_rejects_non_string_reference_fields(
    tmp_path, source_id: object, location: object
) -> None:
    path = tmp_path / "store.json"
    store = FileEvidenceStore(path)
    evidence = Evidence(
        content="content",
        reference=EvidenceReference(
            source_id=source_id,  # type: ignore[arg-type]
            location=location,  # type: ignore[arg-type]
            acquired_at=datetime(1970, 1, 1),
        ),
    )

    with pytest.raises(EvidenceStoreError, match="string source_id and location"):
        store.put(evidence)

    assert not path.exists()


def test_put_rejects_non_object_metadata(tmp_path) -> None:
    path = tmp_path / "store.json"
    store = FileEvidenceStore(path)
    evidence = Evidence(
        content="content",
        reference=_reference(),
        metadata=[("tag", "value")],  # type: ignore[arg-type]
    )

    with pytest.raises(EvidenceStoreError, match="metadata must be an object"):
        store.put(evidence)

    assert not path.exists()


def test_put_rejects_non_finite_metadata(tmp_path) -> None:
    path = tmp_path / "store.json"
    store = FileEvidenceStore(path)
    evidence = _evidence("content", metadata={"weight": float("nan")})

    with pytest.raises(EvidenceStoreError, match="JSON-serializable"):
        store.put(evidence)

    assert not path.exists()


def test_load_rejects_non_standard_json_numbers(tmp_path) -> None:
    path = tmp_path / "store.json"
    store = FileEvidenceStore(path)
    store.put(_evidence("content"))
    data = json.loads(path.read_text(encoding="utf-8"))
    data["records"][0]["metadata"] = {"weight": float("nan")}
    path.write_text(json.dumps(data, allow_nan=True), encoding="utf-8")

    with pytest.raises(EvidenceStoreError, match="malformed"):
        FileEvidenceStore(path)


def test_put_snapshots_nested_metadata(tmp_path) -> None:
    path = tmp_path / "store.json"
    store = FileEvidenceStore(path)
    evidence = _evidence(
        "snapshot",
        metadata={"nested": {"labels": ["original"]}},
    )
    store.put(evidence)

    evidence.metadata["nested"]["labels"].append("caller-change")
    stored = store.get(evidence.reference)
    assert stored.metadata == {"nested": {"labels": ["original"]}}

    stored.metadata["nested"]["labels"].append("returned-change")
    assert store.get(evidence.reference).metadata == {
        "nested": {"labels": ["original"]}
    }
    reopened = FileEvidenceStore(path)
    assert reopened.get(evidence.reference).metadata == {
        "nested": {"labels": ["original"]}
    }


def test_find_returns_metadata_snapshots(tmp_path) -> None:
    store = FileEvidenceStore(tmp_path / "store.json")
    evidence = _evidence("matching", metadata={"nested": {"value": 1}})
    store.put(evidence)

    found = store.find("matching").items[0]
    found.metadata["nested"]["value"] = 2

    assert store.get(evidence.reference).metadata == {"nested": {"value": 1}}
