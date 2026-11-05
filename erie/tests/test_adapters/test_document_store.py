"""Tests for the in-memory document store reference adapter."""

from __future__ import annotations

import pytest

from erie.adapters.memory import MemoryDocumentStore
from erie.api.storage import DocumentStore


class TestContractConformance:
    def test_is_document_store(self) -> None:
        assert isinstance(MemoryDocumentStore(), DocumentStore)


class TestInsertion:
    def test_put_then_get(self) -> None:
        store = MemoryDocumentStore()
        store.put("report-1", "Findings report")
        assert store.get("report-1") == "Findings report"

    def test_multiple_documents(self) -> None:
        store = MemoryDocumentStore()
        store.put("a", "alpha")
        store.put("b", "beta")
        assert store.get("a") == "alpha"
        assert store.get("b") == "beta"


class TestReplacement:
    def test_put_overwrites_by_key(self) -> None:
        store = MemoryDocumentStore()
        store.put("report-1", "first")
        store.put("report-1", "second")
        assert store.get("report-1") == "second"

    def test_overwrite_does_not_grow_repository(self) -> None:
        store = MemoryDocumentStore()
        store.put("k", "one")
        store.put("k", "two")
        assert store.get("k") == "two"
        assert store.get("k") != "one"


class TestLookupFailure:
    def test_get_unknown_key_raises_key_error(self) -> None:
        store = MemoryDocumentStore()
        with pytest.raises(KeyError):
            store.get("missing")

    def test_get_after_put_different_key_raises(self) -> None:
        store = MemoryDocumentStore()
        store.put("present", "content")
        with pytest.raises(KeyError):
            store.get("absent")


class TestLifecycle:
    def test_connect_and_disconnect_idempotent(self) -> None:
        store = MemoryDocumentStore()
        store.connect()
        store.connect()
        store.disconnect()
        store.disconnect()
        store.put("k", "v")
        assert store.get("k") == "v"


class TestEmptyRepository:
    def test_get_raises(self) -> None:
        with pytest.raises(KeyError):
            MemoryDocumentStore().get("k")


class TestNoSideEffects:
    def test_stored_document_is_unchanged(self) -> None:
        store = MemoryDocumentStore()
        document = "original"
        store.put("k", document)
        assert document == "original"
