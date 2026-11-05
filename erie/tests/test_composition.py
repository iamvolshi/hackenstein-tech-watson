"""Tests that retrieval contracts register cleanly in the composition root.

Importing every subsystem already proves the module dependency graph is acyclic
(an import cycle would fail collection). This module additionally verifies that
all retrieval contracts can be bound and resolved in a container.
"""

from erie.core import Container
from erie.retrieval import (
    CandidateRetriever,
    EvidenceFilter,
    EvidenceNormalizer,
    EvidenceRanker,
    RetrievalPipeline,
    RetrievalPlanner,
    SequentialRetrievalPipeline,
    SourceSelector,
)
from tests.test_retrieval_pipeline import (
    FixedNormalizer,
    FixedPlanner,
    FixedRanker,
    FixedRetriever,
    FixedSelector,
    KeepAllFilter,
)


def test_all_retrieval_contracts_register_in_container() -> None:
    container = Container()
    container.register(RetrievalPipeline, SequentialRetrievalPipeline([]))
    container.register(RetrievalPlanner, FixedPlanner())
    container.register(SourceSelector, FixedSelector())
    container.register(CandidateRetriever, FixedRetriever())
    container.register(EvidenceNormalizer, FixedNormalizer())
    container.register(EvidenceRanker, FixedRanker())
    container.register(EvidenceFilter, KeepAllFilter())

    assert container.resolve(RetrievalPipeline) is not None
    assert container.resolve(RetrievalPlanner) is not None
    assert container.resolve(SourceSelector) is not None
    assert container.resolve(CandidateRetriever) is not None
    assert container.resolve(EvidenceNormalizer) is not None
    assert container.resolve(EvidenceRanker) is not None
    assert container.resolve(EvidenceFilter) is not None
