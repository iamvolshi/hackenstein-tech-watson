"""Tests for the evidence-store-backed Retriever adapter.

These prove ERIE provides a working concrete ``Retriever`` behind its existing
retrieval architecture, obtainable through the container, operating against both
memory and durable file evidence stores across process restart.
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime

from erie.adapters import (
    EvidenceStoreRetriever,
    FileEvidenceStore,
    MemoryEvidenceStore,
    register_retriever,
)
from erie.adapters.retrieval import (
    EvidenceStoreCandidateRetriever,
    EvidenceStoreSourceSelector,
    IdentityEvidenceNormalizer,
)
from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.api.retrieval import RetrievalRequest, RetrievalResult, Retriever
from erie.core.container import Container
from erie.retrieval.pipeline import SequentialRetrievalPipeline


def _evidence(
    content: str,
    source_id: str = "s1",
    location: str = "l1",
) -> Evidence:
    return Evidence(
        content=content,
        reference=EvidenceReference(
            source_id=source_id,
            location=location,
            acquired_at=datetime(1970, 1, 1),
        ),
    )


class TestResolution:
    def test_container_resolution(self, tmp_path) -> None:
        container = Container()
        store = FileEvidenceStore(tmp_path / "store.json")
        register_retriever(container, store)
        retriever = container.resolve(Retriever)
        assert isinstance(retriever, EvidenceStoreRetriever)

    def test_retriever_is_erie_contract(self) -> None:
        store = MemoryEvidenceStore()
        assert isinstance(EvidenceStoreRetriever(store), Retriever)


class TestRetrieval:
    def _store(self):
        store = MemoryEvidenceStore()
        store.put(_evidence("the contract was signed", source_id="s1"))
        store.put(_evidence("unrelated note", source_id="s2"))
        store.put(_evidence("a second contract clause", source_id="s3"))
        return store

    def test_matching_query(self) -> None:
        retriever = EvidenceStoreRetriever(self._store())
        result = retriever.retrieve(RetrievalRequest(query="contract"))
        assert isinstance(result, RetrievalResult)
        assert len(result.evidence) == 2
        contents = {evidence.content for evidence in result.evidence}
        assert "the contract was signed" in contents
        assert "a second contract clause" in contents

    def test_zero_result_query(self) -> None:
        retriever = EvidenceStoreRetriever(self._store())
        result = retriever.retrieve(RetrievalRequest(query="not present anywhere"))
        assert isinstance(result.evidence, EvidenceSet)
        assert len(result.evidence) == 0

    def test_deterministic_ordering(self) -> None:
        retriever = EvidenceStoreRetriever(self._store())
        first = retriever.retrieve(RetrievalRequest(query="contract"))
        second = retriever.retrieve(RetrievalRequest(query="contract"))
        assert first.evidence == second.evidence
        assert first.evidence.items == second.evidence.items
        # order is by (source_id, location, acquired_at, content)
        keys = [
            (e.reference.source_id, e.reference.location, e.content)
            for e in first.evidence
        ]
        assert keys == sorted(keys)

    def test_limit_honored(self) -> None:
        retriever = EvidenceStoreRetriever(self._store())
        result = retriever.retrieve(RetrievalRequest(query="contract", limit=1))
        assert len(result.evidence) == 1

    def test_zero_limit_returns_no_evidence(self) -> None:
        retriever = EvidenceStoreRetriever(self._store())
        result = retriever.retrieve(RetrievalRequest(query="contract", limit=0))
        assert len(result.evidence) == 0

    def test_retrieval_is_read_only(self) -> None:
        store = self._store()
        before = len(store.find(""))
        retriever = EvidenceStoreRetriever(store)
        retriever.retrieve(RetrievalRequest(query="contract"))
        assert len(store.find("")) == before


class TestStoreStates:
    def test_empty_store_returns_empty_evidence_set(self) -> None:
        retriever = EvidenceStoreRetriever(MemoryEvidenceStore())
        result = retriever.retrieve(RetrievalRequest(query="anything"))
        assert isinstance(result.evidence, EvidenceSet)
        assert len(result.evidence) == 0

    def test_empty_file_store_returns_empty_evidence_set(self, tmp_path) -> None:
        retriever = EvidenceStoreRetriever(FileEvidenceStore(tmp_path / "store.json"))
        result = retriever.retrieve(RetrievalRequest(query="anything"))
        assert isinstance(result.evidence, EvidenceSet)
        assert len(result.evidence) == 0

    def test_single_evidence_is_retrieved(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("the lone contract clause"))
        retriever = EvidenceStoreRetriever(store)
        result = retriever.retrieve(RetrievalRequest(query="contract"))
        assert len(result.evidence) == 1
        assert result.evidence.items[0].content == "the lone contract clause"

    def test_retrieval_is_unchanged_when_single_evidence_does_not_match(
        self,
    ) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("unrelated note"))
        retriever = EvidenceStoreRetriever(store)
        result = retriever.retrieve(RetrievalRequest(query="contract"))
        assert len(result.evidence) == 0


class TestOverwriteBehavior:
    def _overwritten_store(self) -> MemoryEvidenceStore:
        store = MemoryEvidenceStore()
        store.put(
            _evidence(
                "first contract draft",
                source_id="s1",
                location="l1",
            )
        )
        store.put(
            _evidence(
                "final contract text",
                source_id="s1",
                location="l1",
            )
        )
        return store

    def test_overwritten_reference_returns_only_latest_content(self) -> None:
        retriever = EvidenceStoreRetriever(self._overwritten_store())
        result = retriever.retrieve(RetrievalRequest(query="contract"))
        contents = {evidence.content for evidence in result.evidence}
        assert contents == {"final contract text"}

    def test_overwrite_does_not_grow_result_set(self) -> None:
        retriever = EvidenceStoreRetriever(self._overwritten_store())
        result = retriever.retrieve(RetrievalRequest(query="contract"))
        assert len(result.evidence) == 1

    def test_file_store_overwrite_retrieves_only_latest_content(self, tmp_path) -> None:
        store = FileEvidenceStore(tmp_path / "store.json")
        store.put(
            _evidence(
                "first contract draft",
                source_id="s1",
                location="l1",
            )
        )
        store.put(
            _evidence(
                "final contract text",
                source_id="s1",
                location="l1",
            )
        )
        retriever = EvidenceStoreRetriever(store)
        result = retriever.retrieve(RetrievalRequest(query="contract"))
        contents = {evidence.content for evidence in result.evidence}
        assert contents == {"final contract text"}


class TestPipelineCompatibility:
    def test_retriever_matches_sequential_pipeline_output(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("the contract was signed", source_id="s1"))
        store.put(_evidence("a second contract clause", source_id="s2"))

        retriever = EvidenceStoreRetriever(store)
        pipeline = SequentialRetrievalPipeline(
            (
                EvidenceStoreSourceSelector(),
                EvidenceStoreCandidateRetriever(store),
                IdentityEvidenceNormalizer(),
            )
        )

        request = RetrievalRequest(query="contract")
        assert retriever.retrieve(request).evidence == pipeline.run(request).evidence

    def test_pipeline_output_satisfies_retrieval_contract(self) -> None:
        store = MemoryEvidenceStore()
        store.put(_evidence("the contract was signed", source_id="s1"))
        store.put(_evidence("a second contract clause", source_id="s2"))

        pipeline = SequentialRetrievalPipeline(
            (
                EvidenceStoreSourceSelector(),
                EvidenceStoreCandidateRetriever(store),
                IdentityEvidenceNormalizer(),
            )
        )

        result = pipeline.run(RetrievalRequest(query="contract"))

        assert isinstance(result, RetrievalResult)
        assert isinstance(result.evidence, EvidenceSet)
        assert result.query == "contract"
        assert len(result.evidence) == 2


class TestSherlockConsumer:
    def test_sherlock_resolves_retriever_from_container(self) -> None:
        container = Container()
        store = MemoryEvidenceStore()
        store.put(_evidence("the contract was signed", source_id="s1"))
        register_retriever(container, store)

        retriever = container.resolve(Retriever)
        result = retriever.retrieve(RetrievalRequest(query="contract"))

        assert isinstance(retriever, Retriever)
        assert isinstance(result, RetrievalResult)
        assert len(result.evidence) == 1

    def test_sherlock_consumes_retriever_without_implementing_retrieval(
        self,
    ) -> None:
        container = Container()
        store = MemoryEvidenceStore()
        store.put(_evidence("the contract was signed", source_id="s1"))
        store.put(_evidence("unrelated note", source_id="s2"))
        register_retriever(container, store)

        result = SherlockConsumer.retrieve(container, query="contract")

        assert len(result.evidence) == 1
        assert result.evidence.items[0].content == "the contract was signed"


class SherlockConsumer:
    """A stand-in for the Sherlock application consuming ERIE's Retriever.

    Sherlock is a separate application that depends only on ERIE's public
    Platform surface. It never imports adapter internals and never implements
    retrieval itself — it resolves the ``Retriever`` contract from the
    container.
    """

    @staticmethod
    def retrieve(container: Container, query: str) -> RetrievalResult:
        retriever = container.resolve(Retriever)
        return retriever.retrieve(RetrievalRequest(query=query))


class TestBothStores:
    def test_memory_and_file_retrieve_equally(self, tmp_path) -> None:
        memory = MemoryEvidenceStore()
        file_store = FileEvidenceStore(tmp_path / "store.json")
        evidence = _evidence("durable contract clause", source_id="s1")
        memory.put(evidence)
        file_store.put(evidence)

        memory_result = EvidenceStoreRetriever(memory).retrieve(
            RetrievalRequest(query="contract")
        )
        file_result = EvidenceStoreRetriever(file_store).retrieve(
            RetrievalRequest(query="contract")
        )
        assert memory_result.evidence == file_result.evidence


class TestDurableRestart:
    def test_retrieval_across_process_boundary(self, tmp_path) -> None:
        store_path = str(tmp_path / "store.json")

        writer = (
            "import sys\n"
            "from datetime import datetime\n"
            "from erie.api.evidence import Evidence, EvidenceReference, EvidenceStore\n"
            "from erie.adapters import register_file_storage\n"
            "from erie.core.container import Container\n"
            "path = sys.argv[1]\n"
            "container = Container()\n"
            "register_file_storage(container, path)\n"
            "store = container.resolve(EvidenceStore)\n"
            "store.put(Evidence(content='durable contract clause', reference=EvidenceReference(\n"
            "    source_id='s1', location='l1', acquired_at=datetime(1970, 1, 1))))\n"
            "print('written')\n"
        )
        reader = (
            "import sys\n"
            "from erie.api.evidence import EvidenceStore\n"
            "from erie.api.retrieval import RetrievalRequest, Retriever\n"
            "from erie.adapters import register_file_storage, register_retriever\n"
            "from erie.core.container import Container\n"
            "path = sys.argv[1]\n"
            "container = Container()\n"
            "register_file_storage(container, path)\n"
            "store = container.resolve(EvidenceStore)\n"
            "register_retriever(container, store)\n"
            "retriever = container.resolve(Retriever)\n"
            "result = retriever.retrieve(RetrievalRequest(query='contract'))\n"
            "assert len(result.evidence) == 1\n"
            "assert result.evidence.items[0].content == 'durable contract clause'\n"
            "print('recovered')\n"
        )

        writer_result = subprocess.run(
            [sys.executable, "-c", writer, store_path],
            capture_output=True,
            text=True,
        )
        assert writer_result.returncode == 0, writer_result.stderr
        assert "written" in writer_result.stdout

        reader_result = subprocess.run(
            [sys.executable, "-c", reader, store_path],
            capture_output=True,
            text=True,
        )
        assert reader_result.returncode == 0, reader_result.stderr
        assert "recovered" in reader_result.stdout
