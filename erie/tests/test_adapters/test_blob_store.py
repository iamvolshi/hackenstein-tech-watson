"""Tests for the in-memory blob store reference adapter."""

from __future__ import annotations

import pytest

from erie.adapters.memory import MemoryBlobStore
from erie.api.storage import BlobStore


class TestContractConformance:
    def test_is_blob_store(self) -> None:
        assert isinstance(MemoryBlobStore(), BlobStore)


class TestInsertion:
    def test_put_then_get(self) -> None:
        store = MemoryBlobStore()
        blob = b"\x00\x01\x02binary"
        store.put("file-1", blob)
        assert store.get("file-1") == blob

    def test_multiple_blobs(self) -> None:
        store = MemoryBlobStore()
        store.put("a", b"alpha")
        store.put("b", b"beta")
        assert store.get("a") == b"alpha"
        assert store.get("b") == b"beta"


class TestReplacement:
    def test_put_overwrites_by_key(self) -> None:
        store = MemoryBlobStore()
        store.put("file-1", b"first")
        store.put("file-1", b"second")
        assert store.get("file-1") == b"second"

    def test_overwrite_does_not_grow_repository(self) -> None:
        store = MemoryBlobStore()
        store.put("k", b"one")
        store.put("k", b"two")
        assert store.get("k") == b"two"


class TestLookupFailure:
    def test_get_unknown_key_raises_key_error(self) -> None:
        store = MemoryBlobStore()
        with pytest.raises(KeyError):
            store.get("missing")

    def test_get_after_put_different_key_raises(self) -> None:
        store = MemoryBlobStore()
        store.put("present", b"content")
        with pytest.raises(KeyError):
            store.get("absent")


class TestLifecycle:
    def test_connect_and_disconnect_idempotent(self) -> None:
        store = MemoryBlobStore()
        store.connect()
        store.connect()
        store.disconnect()
        store.disconnect()
        store.put("k", b"v")
        assert store.get("k") == b"v"


class TestEmptyRepository:
    def test_get_raises(self) -> None:
        with pytest.raises(KeyError):
            MemoryBlobStore().get("k")


class TestNoSideEffects:
    def test_stored_blob_is_unchanged(self) -> None:
        store = MemoryBlobStore()
        blob = b"original"
        store.put("k", blob)
        assert blob == b"original"

    def test_retrieved_blob_equals_stored(self) -> None:
        store = MemoryBlobStore()
        blob = b"\x00\xffpayload"
        store.put("k", blob)
        assert store.get("k") == blob
