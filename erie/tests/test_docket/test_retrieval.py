"""Tests for ERIE-NEXT-007 — creating Dockets from retrieval results.

The retrieval bridge adapts the existing ERIE retrieval surface
(``RetrievalResult``/``EvidenceSet``) into Dockets. It never calls retrieval,
never loads the evidence store, stores references only, and never synthesizes
fields the retrieval output does not carry.
"""

from __future__ import annotations

import inspect
from datetime import datetime
from typing import Any

import pytest

import erie
from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.api.retrieval import RetrievalResult
from erie.docket import (
    Docket,
    FileDocketRepository,
    create_docket,
    create_docket_from_retrieved_refs,
    docket_from_retrieval_result,
    evidence_id_from_reference,
    save_docket_from_retrieval,
)
from erie.docket.exceptions import DocketCompositionError, DocketConflictError

EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"
EVENT_CONTENT = "The contract was signed on June 4."


def _evidence(source_id: str, location: str) -> Evidence:
    return Evidence(
        content=EVENT_CONTENT,
        reference=EvidenceReference(
            source_id=source_id,
            location=location,
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        ),
    )


def _result(query: str, *evidence: Evidence) -> RetrievalResult:
    return RetrievalResult(query=query, evidence=EvidenceSet(items=evidence))


class TestRefsBoundary:
    def test_creates_docket_from_retrieval_evidence_ids(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="establish timeline", evidence_ids=(EVIDENCE_A, EVIDENCE_B)
        )
        assert docket.member_evidence_ids == (EVIDENCE_A, EVIDENCE_B)

    def test_preserves_retrieval_target(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="establish timeline", evidence_ids=(EVIDENCE_A,)
        )
        assert docket.target == "establish timeline"

    def test_preserves_source_ids_when_supplied(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(EVIDENCE_A,),
            source_ids=("source_x", "source_y"),
        )
        assert docket.source_ids == ("source_x", "source_y")

    def test_preserves_retrieval_context_id_when_supplied(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(EVIDENCE_A,),
            retrieval_context_id="retrieval_ctx_1",
        )
        assert docket.retrieval_context_id == "retrieval_ctx_1"

    def test_preserves_parent_docket_id_when_supplied(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(EVIDENCE_A,),
            parent_docket_id="docket_0000000000000001",
        )
        assert docket.parent_docket_id == "docket_0000000000000001"

    def test_preserves_unresolved_refs_when_supplied(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(EVIDENCE_A,),
            unresolved=("exact date unknown",),
        )
        assert docket.unresolved == ("exact date unknown",)

    def test_preserves_derived_output_ids_when_supplied(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(EVIDENCE_A,),
            derived_output_ids=("answer_1",),
        )
        assert docket.derived_output_ids == ("answer_1",)

    def test_rejects_empty_evidence_without_allow_empty(self) -> None:
        with pytest.raises(DocketCompositionError):
            create_docket_from_retrieved_refs(target="t", evidence_ids=())

    def test_creates_no_support_docket_with_allow_empty(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t", evidence_ids=(), allow_empty=True
        )
        assert docket.member_evidence_ids == ()

    def test_no_support_docket_preserves_unresolved_reason(self) -> None:
        docket = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(),
            unresolved=("no evidence located for target",),
            allow_empty=True,
        )
        assert docket.unresolved == ("no evidence located for target",)

    def test_canonicalizes_refs_consistently_with_create_docket(self) -> None:
        adapter = create_docket_from_retrieved_refs(
            target="t",
            evidence_ids=(" " + EVIDENCE_B + " ", EVIDENCE_A, EVIDENCE_B),
            source_ids=("source_y", "source_x", "source_y"),
        )
        direct = create_docket(
            "t",
            (EVIDENCE_A, EVIDENCE_B),
            source_ids=("source_x", "source_y"),
        )
        assert adapter == direct

    def test_deterministic_docket_id_for_same_retrieval_refs(self) -> None:
        first = create_docket_from_retrieved_refs(
            target="t", evidence_ids=(EVIDENCE_A, EVIDENCE_B)
        )
        second = create_docket_from_retrieved_refs(
            target="t", evidence_ids=(EVIDENCE_B, EVIDENCE_A)
        )
        assert first.docket_id == second.docket_id

    def test_changed_evidence_set_changes_docket_id(self) -> None:
        one = create_docket_from_retrieved_refs(
            target="t", evidence_ids=(EVIDENCE_A,)
        )
        two = create_docket_from_retrieved_refs(
            target="t", evidence_ids=(EVIDENCE_A, EVIDENCE_B)
        )
        assert one.docket_id != two.docket_id


class TestResultAdapter:
    def test_adapts_real_retrieval_result(self) -> None:
        result = _result(
            "establish timeline",
            _evidence("source_x", "doc_a"),
            _evidence("source_y", "doc_b"),
        )
        docket = docket_from_retrieval_result(result)
        assert docket.target == "establish timeline"
        assert len(docket.member_evidence_ids) == 2
        assert docket.source_ids == ("source_x", "source_y")

    def test_evidence_id_is_reference_derived_and_content_free(self) -> None:
        reference = EvidenceReference(
            source_id="source_x",
            location="doc_a",
            acquired_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        evidence_id = evidence_id_from_reference(reference)
        assert evidence_id == "source_x|doc_a|2026-01-01T12:00:00"
        assert EVENT_CONTENT not in evidence_id

    def test_member_ids_are_reference_derived_not_content(self) -> None:
        result = _result("t", _evidence("source_x", "doc_a"))
        docket = docket_from_retrieval_result(result)
        assert docket.member_evidence_ids == ("source_x|doc_a|2026-01-01T12:00:00",)
        assert EVENT_CONTENT not in repr(docket)
        assert not any(EVENT_CONTENT in member for member in docket.member_evidence_ids)

    def test_empty_result_requires_allow_empty(self) -> None:
        result = _result("t")
        with pytest.raises(DocketCompositionError):
            docket_from_retrieval_result(result)
        no_support = docket_from_retrieval_result(
            result, allow_empty=True, unresolved=("no evidence located",)
        )
        assert no_support.member_evidence_ids == ()
        assert no_support.unresolved == ("no evidence located",)

    def test_adapter_does_not_call_retrieval(self) -> None:
        signature = inspect.signature(docket_from_retrieval_result)
        assert set(signature.parameters) == {
            "result",
            "parent_docket_id",
            "derived_output_ids",
            "unresolved",
            "allow_empty",
        }

    def test_adapter_does_not_load_evidence_store(self) -> None:
        result = _result("t", _evidence("source_x", "doc_a"))
        before = result.evidence.items
        docket_from_retrieval_result(result)
        assert result.evidence.items == before
        signature = inspect.signature(docket_from_retrieval_result)
        assert "store" not in signature.parameters


class TestRepositorySave:
    def test_optional_repository_save_stores_docket(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        docket = save_docket_from_retrieval(
            repo,
            target="establish timeline",
            evidence_ids=(EVIDENCE_A, EVIDENCE_B),
        )
        assert repo.get(docket.docket_id) == docket

    def test_repeated_repository_save_is_idempotent(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        first = save_docket_from_retrieval(
            repo, target="t", evidence_ids=(EVIDENCE_A,)
        )
        second = save_docket_from_retrieval(
            repo, target="t", evidence_ids=(EVIDENCE_A,)
        )
        assert first == second
        assert repo.list() == (first,)

    def test_conflict_behavior_is_delegated_to_repository(
        self, tmp_path: Any
    ) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        docket = save_docket_from_retrieval(
            repo, target="t", evidence_ids=(EVIDENCE_A,)
        )
        forged = Docket(
            docket_id=docket.docket_id,
            target="different",
            member_evidence_ids=(EVIDENCE_B,),
        )
        with pytest.raises(DocketConflictError):
            repo.save(forged)
        assert repo.get(docket.docket_id) == docket
        again = save_docket_from_retrieval(repo, target="t", evidence_ids=(EVIDENCE_A,))
        assert again == docket

    def test_adapter_stores_references_only_no_evidence_content(
        self, tmp_path: Any
    ) -> None:
        path = tmp_path / "dockets.json"
        repo = FileDocketRepository(path)
        save_docket_from_retrieval(
            repo,
            target="establish timeline",
            evidence_ids=(EVIDENCE_A,),
            source_ids=("source_x",),
        )
        text = path.read_text(encoding="utf-8")
        assert EVENT_CONTENT not in text
        assert "evidence_content" not in text


class TestBoundary:
    def test_top_level_package_exports_remain_untouched(self) -> None:
        assert not any("docket" in name.lower() for name in erie.__all__)
        assert not hasattr(erie, "Docket")