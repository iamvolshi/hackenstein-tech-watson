"""Tests for the retrieval execution pipeline.

These tests verify the execution model — stage ordering and context flow —
using trivial test stages. They contain no retrieval implementations and no
vendor mocks.
"""

from datetime import datetime

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.api.retrieval import RetrievalRequest, RetrievalResult
from erie.retrieval import (
    CandidateRetriever,
    EvidenceFilter,
    EvidenceNormalizer,
    EvidenceRanker,
    RawCandidate,
    RetrievalContext,
    RetrievalPipeline,
    RetrievalPlan,
    RetrievalPlanner,
    RetrievalStage,
    SequentialRetrievalPipeline,
    SourceSelector,
)


class RecordingStage(RetrievalStage):
    """A stage that records its execution into a shared list."""

    def __init__(self, name: str, events: list[str]) -> None:
        self._name = name
        self._events = events

    def execute(self, context: RetrievalContext) -> RetrievalContext:
        self._events.append(self._name)
        return context


class FixedPlanner(RetrievalPlanner):
    def plan(self, context: RetrievalContext) -> RetrievalPlan:
        return RetrievalPlan(strategy="test")


class FixedSelector(SourceSelector):
    def select(self, context: RetrievalContext) -> tuple[str, ...]:
        return ("test-source",)


class FixedRetriever(CandidateRetriever):
    def retrieve(self, context: RetrievalContext) -> list[RawCandidate]:
        return [RawCandidate(source_id="test-source", data="candidate-a")]


class FixedNormalizer(EvidenceNormalizer):
    def normalize(self, context: RetrievalContext) -> EvidenceSet:
        normalized = []
        for candidate in context.candidates:
            reference = EvidenceReference(
                source_id=candidate.source_id,
                location="test-location",
                acquired_at=datetime.now(),
            )
            normalized.append(
                Evidence(content=str(candidate.data), reference=reference)
            )
        return EvidenceSet(items=tuple(normalized))


class FixedRanker(EvidenceRanker):
    def rank(self, context: RetrievalContext) -> EvidenceSet:
        evidence = list(context.evidence)
        context.scores = {item.reference: 1.0 for item in evidence}
        return EvidenceSet(items=tuple(evidence))


class KeepAllFilter(EvidenceFilter):
    def filter(self, context: RetrievalContext) -> EvidenceSet:
        return context.evidence


def test_pipeline_executes_stages_in_order() -> None:
    events: list[str] = []
    pipeline = SequentialRetrievalPipeline(
        [
            RecordingStage("a", events),
            RecordingStage("b", events),
            RecordingStage("c", events),
        ]
    )

    pipeline.run(RetrievalRequest(query="q"))

    assert events == ["a", "b", "c"]


def test_context_flows_through_full_pipeline() -> None:
    pipeline = SequentialRetrievalPipeline(
        [
            FixedPlanner(),
            FixedSelector(),
            FixedRetriever(),
            FixedNormalizer(),
            FixedRanker(),
            KeepAllFilter(),
        ]
    )

    result = pipeline.run(RetrievalRequest(query="who built ERIE", limit=5))

    assert isinstance(result, RetrievalResult)
    assert result.query == "who built ERIE"
    assert len(result.evidence) == 1
    evidence = next(iter(result.evidence))
    assert evidence.reference.source_id == "test-source"
    assert evidence.content == "candidate-a"


def test_pipeline_satisfies_contract() -> None:
    pipeline = SequentialRetrievalPipeline([])

    assert isinstance(pipeline, RetrievalPipeline)
