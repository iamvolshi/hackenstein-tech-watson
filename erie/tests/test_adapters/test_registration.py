"""Tests for memory adapter package exports and Platform integration."""

from __future__ import annotations

from datetime import datetime

from erie.adapters import (
    MemoryBlobStore,
    MemoryDocumentStore,
    MemoryEvidenceStore,
    register_memory_storage,
)
from erie.adapters.memory import register_memory_storage as _register_memory_storage
from erie.api.evidence import Evidence, EvidenceReference, EvidenceStore
from erie.api.storage import BlobStore, DocumentStore
from erie.core import Container


class TestPackageExports:
    def test_adapters_exports(self) -> None:
        import erie.adapters as adapters_pkg

        assert hasattr(adapters_pkg, "MemoryEvidenceStore")
        assert hasattr(adapters_pkg, "MemoryDocumentStore")
        assert hasattr(adapters_pkg, "MemoryBlobStore")
        assert hasattr(adapters_pkg, "register_memory_storage")

    def test_memory_package_exports(self) -> None:
        import erie.adapters.memory as memory_pkg

        assert hasattr(memory_pkg, "MemoryEvidenceStore")
        assert hasattr(memory_pkg, "MemoryDocumentStore")
        assert hasattr(memory_pkg, "MemoryBlobStore")
        assert hasattr(memory_pkg, "register_memory_storage")

    def test_same_registration_function(self) -> None:
        assert register_memory_storage is _register_memory_storage


class TestPlatformRegistration:
    def test_registers_all_three_contracts(self) -> None:
        container = Container()
        register_memory_storage(container)
        assert isinstance(container.resolve(EvidenceStore), MemoryEvidenceStore)
        assert isinstance(container.resolve(DocumentStore), MemoryDocumentStore)
        assert isinstance(container.resolve(BlobStore), MemoryBlobStore)

    def test_registration_is_idempotent(self) -> None:
        container = Container()
        register_memory_storage(container)
        register_memory_storage(container)
        assert isinstance(container.resolve(EvidenceStore), MemoryEvidenceStore)
        assert isinstance(container.resolve(DocumentStore), MemoryDocumentStore)
        assert isinstance(container.resolve(BlobStore), MemoryBlobStore)

    def test_engines_resolve_contracts_not_implementations(self) -> None:
        container = Container()
        register_memory_storage(container)
        assert container.resolve(EvidenceStore) is not None
        assert container.resolve(DocumentStore) is not None
        assert container.resolve(BlobStore) is not None


class TestSherlockConsumerScenario:
    def test_application_obtains_working_evidence_store(self) -> None:
        """Sherlock obtains a working EvidenceStore through ERIE's public
        interfaces without implementing one itself."""
        container = Container()
        register_memory_storage(container)
        store = container.resolve(EvidenceStore)

        reference = EvidenceReference(
            source_id="interview",
            location="transcript/42",
            acquired_at=datetime(2026, 1, 1),
        )
        evidence = Evidence(content="The witness identified the vehicle.", reference=reference)
        store.put(evidence)

        assert store.get(reference) == evidence
        assert len(store.find("vehicle")) == 1
