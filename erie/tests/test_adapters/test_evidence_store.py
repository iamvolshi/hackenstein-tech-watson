"""Tests for the in-memory evidence store reference adapter."""

from __future__ import annotations

from datetime import datetime

import pytest

from erie.adapters.memory import MemoryEvidenceStore
from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet, EvidenceStore


def _reference(source_id: str = "source-a", location: str = "loc-1") -> EvidenceReference:
    return EvidenceReference(
        source_id=source_id,
        location=location,
        acquired_at=datetime(2026, 1, 1),
    )


def _evidence(content: str, source_id: str = "source-a", location: str = "loc-1") -> Evidence:
    return Evidence(content=content, reference=_reference(source_id, location))


class TestContractConformance:
    def test_is_evidence_store(self) -> None:
        assert isinstance(MemoryEvidenceStore(), EvidenceStore)


class TestInsertion:
    def test_put_then_get(self) -> None:
        store = MemoryEvidenceStore()
        evidence = _evidence("The suspect arrived at 9pm.")
        store.put(evidence)
        assert store.get(_reference()) == evidence

    def test_multiple_records(self) -> None:
        store = MemoryEvidenceStore()
        a = _evidence("alpha", location="loc-a")
        b = _evidence("beta", location="loc-b")
        store.put(a)
        store.put(b)
        assert store.get(_reference(location="loc-a")) == a
        assert store.get(_reference(location="loc-b")) == b

    def test_get_returns_an_isolated_snapshot(self) -> None:
        store = MemoryEvidenceStore()
        evidence = _evidence("content")
        store.put(evidence)
        retrieved = store.get(_reference())
        assert retrieved == evidence
        assert retrieved is not evidence


class TestReplacement:
    def test_put_overwrites_by_reference(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("first version"))
        store.put(_evidence("second version"))
        assert store.get(_reference()).content == "second version"

    def test_overwrite_does_not_grow_repository(self) -> None:
        store = MemoryEvidenceStore()
        for _ in range(3):
            store.put(_evidence("updated"))
        assert store.find("").items == (store.get(_reference()),)


class TestLookupFailure:
    def test_get_unknown_reference_raises_key_error(self) -> None:
        store = MemoryEvidenceStore()
        with pytest.raises(KeyError):
            store.get(_reference())

    def test_get_after_put_with_different_location_raises(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("content", location="loc-a"))
        with pytest.raises(KeyError):
            store.get(_reference(location="loc-b"))


class TestSearching:
    def test_find_substring(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("The witness saw the red car.", location="loc-a"))
        store.put(_evidence("No other details recorded.", location="loc-b"))
        result = store.find("red car")
        assert isinstance(result, EvidenceSet)
        assert len(result) == 1
        assert result.items[0].content == "The witness saw the red car."

    def test_find_case_insensitive(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("RED CAR", location="loc-a"))
        assert len(store.find("red")) == 1

    def test_find_no_match_returns_empty(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("alpha", location="loc-a"))
        assert store.find("ghost") == EvidenceSet()

    def test_empty_query_matches_all(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("alpha", location="loc-a"))
        store.put(_evidence("beta", location="loc-b"))
        assert len(store.find("")) == 2

    def test_deterministic_insertion_order(self) -> None:
        store = MemoryEvidenceStore()
        for index in ("first", "second", "third"):
            store.put(_evidence(index, location=f"loc-{index}"))
        result = store.find("")
        assert [e.content for e in result.items] == ["first", "second", "third"]

    def test_find_on_empty_repository(self) -> None:
        store = MemoryEvidenceStore()
        assert store.find("anything") == EvidenceSet()


class TestDuplicateIdentifiers:
    def test_duplicate_reference_is_single_record(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("version one"))
        store.put(_evidence("version two"))
        assert len(store.find("version")) == 1

    def test_distinct_references_same_content_are_distinct(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("same text", location="loc-a"))
        store.put(_evidence("same text", location="loc-b"))
        assert len(store.find("same text")) == 2


class TestEmptyRepository:
    def test_get_raises(self) -> None:
        with pytest.raises(KeyError):
            MemoryEvidenceStore().get(_reference())

    def test_find_returns_empty_set(self) -> None:
        assert MemoryEvidenceStore().find("x") == EvidenceSet()


class TestNoSideEffects:
    def test_put_does_not_mutate_input(self) -> None:
        store = MemoryEvidenceStore()
        evidence = _evidence("content")
        store.put(evidence)
        assert evidence.content == "content"
        assert evidence.reference == _reference()

    def test_retrieval_does_not_mutate_repository(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("alpha"))
        before = store.find("")
        store.get(_reference())
        after = store.find("")
        assert before == after

    def test_mutating_nested_metadata_does_not_change_stored_record(self) -> None:
        store = MemoryEvidenceStore()
        evidence = _evidence("content")
        evidence.metadata["nested"] = {"tags": ["original"]}
        store.put(evidence)
        evidence.metadata["nested"]["tags"].append("input mutation")
        retrieved = store.get(_reference())
        retrieved.metadata["nested"]["tags"].append("output mutation")
        assert store.get(_reference()).metadata == {"nested": {"tags": ["original"]}}
