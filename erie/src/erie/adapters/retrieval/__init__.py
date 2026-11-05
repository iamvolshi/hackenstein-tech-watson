"""Evidence-store-backed retrieval adapter.

A first-party concrete implementation of :class:`~erie.api.retrieval.Retriever`
built on ERIE's existing retrieval architecture (stage contracts + the
sequential pipeline). It operates against the registered
:class:`~erie.api.evidence.EvidenceStore`, so it works with both
``MemoryEvidenceStore`` and ``FileEvidenceStore`` and remains durable across
restart. Underlying candidate retrieval uses the store's supported ``find``
behavior; results are deterministic and read-only.

Consumers obtain it through the Platform surface via
:func:`register_retriever`; they never import implementation internals.
"""

from __future__ import annotations

from datetime import datetime

from erie.api.evidence import Evidence, EvidenceSet, EvidenceStore
from erie.api.retrieval import RetrievalRequest, RetrievalResult, Retriever
from erie.core.registry import ComponentRegistry
from erie.retrieval.context import RawCandidate, RetrievalContext
from erie.retrieval.normalization import EvidenceNormalizer
from erie.retrieval.pipeline import SequentialRetrievalPipeline
from erie.retrieval.stages import CandidateRetriever, SourceSelector

__all__ = [
    "EvidenceStoreCandidateRetriever",
    "EvidenceStoreRetriever",
    "EvidenceStoreSourceSelector",
    "IdentityEvidenceNormalizer",
    "register_retriever",
]

DEFAULT_SOURCE_ID = "evidence_store"


def _evidence_key(evidence: Evidence) -> tuple[str, str, str, str]:
    """A deterministic ordering key for evidence."""
    return (
        evidence.reference.source_id,
        evidence.reference.location,
        _iso(evidence.reference.acquired_at),
        evidence.content,
    )


def _iso(value: datetime) -> str:
    return value.isoformat()


class EvidenceStoreSourceSelector(SourceSelector):
    """Selects the single EvidenceStore source participating in retrieval."""

    def __init__(self, source_id: str = DEFAULT_SOURCE_ID) -> None:
        self._source_id = source_id

    def select(self, context: RetrievalContext) -> tuple[str, ...]:
        return (self._source_id,)


class EvidenceStoreCandidateRetriever(CandidateRetriever):
    """Retrieves raw candidates from an EvidenceStore using its supported ``find``.

    Each candidate carries the store's canonical ``Evidence`` as opaque data;
    normalization converts it back into the evidence set without copying.
    """

    def __init__(
        self, evidence_store: EvidenceStore, source_id: str = DEFAULT_SOURCE_ID
    ) -> None:
        self._evidence_store = evidence_store
        self._source_id = source_id

    def retrieve(self, context: RetrievalContext) -> list[RawCandidate]:
        query = context.request.query
        return [
            RawCandidate(source_id=self._source_id, data=evidence)
            for evidence in self._evidence_store.find(query)
        ]


class IdentityEvidenceNormalizer(EvidenceNormalizer):
    """Converts already-canonical Evidence candidates into a deterministic set.

    The store's ``find`` already returns canonical ``Evidence``, so this
    normalizer passes candidates through, orders them deterministically, and
    honors the request ``limit``. It manufactures no scores and no ranking.
    """

    def normalize(self, context: RetrievalContext) -> EvidenceSet:
        evidence = [
            candidate.data
            for candidate in context.candidates
            if isinstance(candidate.data, Evidence)
        ]
        evidence.sort(key=_evidence_key)
        limit = context.request.limit
        if limit is not None and limit >= 0:
            evidence = evidence[:limit]
        return EvidenceSet(items=tuple(evidence))


class EvidenceStoreRetriever(Retriever):
    """A concrete :class:`Retriever` backed by an ERIE ``EvidenceStore``.

    Composes the evidence-store retrieval stages into ERIE's sequential
    pipeline. ``retrieve`` executes the pipeline and returns a
    :class:`RetrievalResult` whose evidence remains ERIE-owned.
    """

    def __init__(self, evidence_store: EvidenceStore) -> None:
        self._pipeline = SequentialRetrievalPipeline(
            (
                EvidenceStoreSourceSelector(),
                EvidenceStoreCandidateRetriever(evidence_store),
                IdentityEvidenceNormalizer(),
            )
        )

    def retrieve(self, request: RetrievalRequest) -> RetrievalResult:
        return self._pipeline.run(request)


def register_retriever(
    container: ComponentRegistry, evidence_store: EvidenceStore
) -> None:
    """Bind a concrete evidence-store-backed :class:`Retriever` to its contract.

    Resolve :class:`Retriever` from ``container`` after registration to obtain
    a working implementation that retrieves evidence from ``evidence_store``.
    The retriever works with both ``MemoryEvidenceStore`` and
    ``FileEvidenceStore`` (durable across restart).
    """
    container.register(Retriever, EvidenceStoreRetriever(evidence_store))
