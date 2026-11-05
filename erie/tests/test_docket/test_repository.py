"""Tests for ERIE-NEXT-005 — the Docket repository boundary.

The repository is the durable lookup layer for immutable Dockets: save, get,
list, and list-for-target. It stores Docket records only — no evidence
content, no answer/report text — never overwrites different content under an
existing id, rejects invalid Dockets and invalid links, and fails clearly on
malformed store files.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

import erie
from erie.docket import (
    Docket,
    DocketRepository,
    FileDocketRepository,
    create_docket,
    docket_from_record,
    docket_to_record,
)
from erie.docket.exceptions import DocketConflictError, DocketRepositoryError
from erie.docket.identity import canonical_docket_id

EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"

EVENT_CONTENT = "The contract was signed on June 4."


def _raw_docket(**kwargs: Any) -> Docket:
    """Build a Docket bypassing ``__post_init__`` bounds checks."""
    fields: dict[str, Any] = {
        "docket_id": "docket_x",
        "target": "t",
        "member_evidence_ids": (),
        "source_ids": (),
        "retrieval_context_id": None,
        "parent_docket_id": None,
        "unresolved": (),
        "derived_output_ids": (),
        "revision": 1,
    }
    fields.update(kwargs)
    raw = object.__new__(Docket)
    for name, value in fields.items():
        object.__setattr__(raw, name, value)
    return raw


class TestFileDocketRepository:
    def test_saves_and_loads_a_docket_by_id(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        docket = create_docket("establish timeline", (EVIDENCE_A, EVIDENCE_B))
        repo.save(docket)
        assert repo.get(docket.docket_id) == docket

    def test_save_is_idempotent_for_identical_docket(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        repo.save(docket)
        repo.save(docket)
        assert repo.get(docket.docket_id) == docket

    def test_save_rejects_same_id_with_different_content(
        self, tmp_path: Any
    ) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        repo.save(docket)
        forged = _raw_docket(
            docket_id=docket.docket_id,
            target="different target",
            member_evidence_ids=(EVIDENCE_B,),
        )
        with pytest.raises(DocketConflictError) as excinfo:
            repo.save(forged)
        assert "docket_conflict" in str(excinfo.value)
        assert repo.get(docket.docket_id) == docket

    def test_missing_docket_returns_none(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        assert repo.get("docket_missing") is None

    def test_list_returns_deterministic_order(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        dockets = [
            create_docket("target alpha", (EVIDENCE_A,)),
            create_docket("target beta", (EVIDENCE_B,)),
            create_docket("target gamma", (EVIDENCE_A, EVIDENCE_B)),
        ]
        for docket in dockets:
            repo.save(docket)
        listed = repo.list()
        ids = [d.docket_id for d in listed]
        assert ids == sorted(ids)
        assert set(ids) == {d.docket_id for d in dockets}

    def test_list_for_target_returns_only_matching_target(
        self, tmp_path: Any
    ) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        repo.save(create_docket("establish timeline", (EVIDENCE_A,)))
        repo.save(create_docket("refine timeline", (EVIDENCE_A, EVIDENCE_B)))
        repo.save(create_docket("establish timeline", (EVIDENCE_B,)))
        matching = repo.list_for_target("establish timeline")
        assert len(matching) == 2
        assert all(d.target == "establish timeline" for d in matching)
        ids = [d.docket_id for d in matching]
        assert ids == sorted(ids)

    def test_list_for_target_normalizes_query_like_creation(
        self, tmp_path: Any
    ) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        repo.save(create_docket("Establish Timeline", (EVIDENCE_A,)))
        assert len(repo.list_for_target("  ESTABLISH TIMELINE  ")) == 1

    def test_file_repository_persists_across_new_instance(
        self, tmp_path: Any
    ) -> None:
        path = tmp_path / "dockets.json"
        first = FileDocketRepository(path)
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A,),
            source_ids=("source_x",),
            unresolved=("date unknown",),
        )
        first.save(docket)
        second = FileDocketRepository(path)
        assert second.get(docket.docket_id) == docket
        assert second.list() == (docket,)


class TestSerialization:
    def test_round_trips_tuples_correctly(self) -> None:
        docket = create_docket(
            "establish timeline",
            (EVIDENCE_A, EVIDENCE_B),
            source_ids=("source_x", "source_y"),
            unresolved=("date unknown",),
            derived_output_ids=("report_2",),
        )
        record = docket_to_record(docket)
        restored = docket_from_record(record)
        assert restored == docket
        assert isinstance(restored.member_evidence_ids, tuple)
        assert isinstance(restored.source_ids, tuple)
        assert isinstance(restored.unresolved, tuple)
        assert isinstance(restored.derived_output_ids, tuple)

    def test_record_uses_lists_and_known_fields_only(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        record = docket_to_record(docket)
        assert isinstance(record["member_evidence_ids"], list)
        assert set(record) == {
            "docket_id",
            "target",
            "member_evidence_ids",
            "source_ids",
            "retrieval_context_id",
            "parent_docket_id",
            "unresolved",
            "derived_output_ids",
            "revision",
        }

    def test_invalid_serialized_record_fails_clearly(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        record = docket_to_record(docket)
        record["target"] = 42
        with pytest.raises(DocketRepositoryError):
            docket_from_record(record)
        record["member_evidence_ids"] = ("not_a_list",)
        with pytest.raises(DocketRepositoryError):
            docket_from_record(record)

    def test_identity_inconsistent_record_fails_clearly(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        record = docket_to_record(docket)
        record["docket_id"] = "docket_0000000000000000"
        with pytest.raises(DocketRepositoryError) as excinfo:
            docket_from_record(record)
        assert "docket_id_mismatch" in str(excinfo.value)

    def test_unknown_record_keys_are_ignored(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        record = docket_to_record(docket)
        record["evidence_content"] = EVENT_CONTENT
        restored = docket_from_record(record)
        assert restored == docket


class TestRepositoryValidation:
    def test_repository_rejects_invalid_docket(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        invalid = _raw_docket(
            docket_id="docket_x",
            target=" ",
            member_evidence_ids=(EVIDENCE_A,),
        )
        with pytest.raises(DocketRepositoryError) as excinfo:
            repo.save(invalid)
        assert "empty_target" in str(excinfo.value)
        assert repo.list() == ()

    def test_repository_rejects_invalid_docket_links(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        docket_id = canonical_docket_id(
            "t", (EVIDENCE_A,), parent_docket_id="not_a_docket"
        )
        invalid = _raw_docket(
            docket_id=docket_id,
            target="t",
            member_evidence_ids=(EVIDENCE_A,),
            parent_docket_id="not_a_docket",
        )
        with pytest.raises(DocketRepositoryError) as excinfo:
            repo.save(invalid)
        assert "malformed_parent_id" in str(excinfo.value)
        assert repo.list() == ()

    def test_repository_implements_contract(self, tmp_path: Any) -> None:
        assert issubclass(FileDocketRepository, DocketRepository)
        repo: DocketRepository = FileDocketRepository(tmp_path / "dockets.json")
        assert repo.list() == ()


class TestRepositoryBoundary:
    def test_stores_references_only_not_evidence_content(
        self, tmp_path: Any
    ) -> None:
        path = tmp_path / "dockets.json"
        repo = FileDocketRepository(path)
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        repo.save(docket)
        text = path.read_text(encoding="utf-8")
        assert EVENT_CONTENT not in text
        assert "evidence_content" not in text
        assert "answer" not in text
        assert "report" not in text
        assert docket.docket_id in text

    def test_malformed_store_file_fails_clearly(self, tmp_path: Any) -> None:
        path = tmp_path / "dockets.json"
        path.write_text("{ not json", encoding="utf-8")
        with pytest.raises(DocketRepositoryError) as excinfo:
            FileDocketRepository(path)
        assert "malformed" in str(excinfo.value)

    def test_unsupported_format_and_version_fail_clearly(
        self, tmp_path: Any
    ) -> None:
        wrong_format = tmp_path / "wrong_format.json"
        wrong_format.write_text(
            json.dumps({"format": "other.store", "schema_version": 1, "dockets": {}}),
            encoding="utf-8",
        )
        with pytest.raises(DocketRepositoryError) as excinfo:
            FileDocketRepository(wrong_format)
        assert "unsupported format" in str(excinfo.value)

        wrong_version = tmp_path / "wrong_version.json"
        wrong_version.write_text(
            json.dumps(
                {"format": "erie.docket.store", "schema_version": 99, "dockets": {}}
            ),
            encoding="utf-8",
        )
        with pytest.raises(DocketRepositoryError) as excinfo:
            FileDocketRepository(wrong_version)
        assert "schema version" in str(excinfo.value)

    def test_key_mismatch_in_store_file_fails_clearly(self, tmp_path: Any) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        record = docket_to_record(docket)
        path = tmp_path / "dockets.json"
        path.write_text(
            json.dumps(
                {
                    "format": "erie.docket.store",
                    "schema_version": 1,
                    "dockets": {"docket_wrong_key": record},
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(DocketRepositoryError) as excinfo:
            FileDocketRepository(path)
        assert "does not match" in str(excinfo.value)

    def test_top_level_package_exports_remain_untouched(self) -> None:
        assert not any("docket" in name.lower() for name in erie.__all__)
        assert not hasattr(erie, "Docket")