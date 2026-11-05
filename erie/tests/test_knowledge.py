"""Tests for the knowledge construction pipeline.

These tests verify the execution model — stage ordering, context propagation,
immutability of updates, vocabulary preservation, and composition registration
— using trivial test stages. No extraction, no models, no persistence.
"""

import dataclasses
from datetime import datetime

import pytest

from erie.api.evidence import Evidence, EvidenceReference, EvidenceSet
from erie.core import Container
from erie.knowledge import (
    AnalyzedArtifact,
    ArtifactAnalyzer,
    CanonicalClaim,
    Claim,
    ClaimExtractor,
    ClaimProvenance,
    ClaimResolution,
    ClaimResolver,
    DecisionEntry,
    DecisionRecorder,
    KnowledgeContext,
    KnowledgePipeline,
    KnowledgeResult,
    KnowledgeStage,
    KnowledgeStore,
    KnowledgeUpdate,
    KnowledgeUpdateType,
    Provenance,
    ProvenanceBuilder,
    Relationship,
    RelationshipDiscoverer,
    RelationshipType,
    ResolutionKind,
    ResolutionOutcome,
    SequentialKnowledgePipeline,
)


class RecordingStage(KnowledgeStage):
    """A stage that records its execution into a shared list."""

    def __init__(self, name: str, events: list[str]) -> None:
        self._name = name
        self._events = events

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        self._events.append(self._name)
        return context


class FixedAnalyzer(ArtifactAnalyzer):
    def analyze(self, context: KnowledgeContext) -> tuple[AnalyzedArtifact, ...]:
        return tuple(
            AnalyzedArtifact(
                artifact_id=f"artifact-{index}",
                source=evidence.reference,
                content=evidence.content,
            )
            for index, evidence in enumerate(context.evidence)
        )


class FixedExtractor(ClaimExtractor):
    def extract(self, context: KnowledgeContext) -> tuple[Claim, ...]:
        return tuple(
            Claim(
                text=f"claim about {artifact.content}",
                artifact_id=artifact.artifact_id,
                source=artifact.source,
            )
            for artifact in context.artifacts
        )


class FixedResolver(ClaimResolver):
    def resolve(self, context: KnowledgeContext) -> ClaimResolution:
        canonical = tuple(
            CanonicalClaim(claim_id=f"claim-{index}", text=claim.text)
            for index, claim in enumerate(context.claims)
        )
        return ClaimResolution(canonical=canonical)


class FixedDiscoverer(RelationshipDiscoverer):
    def discover(self, context: KnowledgeContext) -> tuple[Relationship, ...]:
        resolution = context.resolution
        if resolution is None or len(resolution.canonical) < 2:
            return ()
        first, second = resolution.canonical[0], resolution.canonical[1]
        return (
            Relationship(
                source_id=first.claim_id,
                kind=RelationshipType.SUPPORTS,
                target_id=second.claim_id,
            ),
        )


class FixedProvenanceBuilder(ProvenanceBuilder):
    def build(self, context: KnowledgeContext) -> tuple[ClaimProvenance, ...]:
        resolution = context.resolution
        if resolution is None:
            return ()
        sources = tuple(evidence.reference for evidence in context.evidence)
        return tuple(
            ClaimProvenance(
                claim_id=claim.claim_id,
                provenance=Provenance(sources=sources),
            )
            for claim in resolution.canonical
        )


class MemoryKnowledgeStore(KnowledgeStore):
    def __init__(self) -> None:
        self._claims: dict[str, CanonicalClaim] = {}
        self._relationships: list[Relationship] = []
        self._provenance: dict[str, Provenance] = {}

    def add_claim(self, claim: CanonicalClaim) -> KnowledgeUpdate:
        self._claims[claim.claim_id] = claim
        return KnowledgeUpdate(kind=KnowledgeUpdateType.CLAIM_ADDED, claim=claim)

    def update_claim(self, claim: CanonicalClaim) -> KnowledgeUpdate:
        self._claims[claim.claim_id] = claim
        return KnowledgeUpdate(kind=KnowledgeUpdateType.CLAIM_UPDATED, claim=claim)

    def get_claim(self, claim_id: str) -> CanonicalClaim | None:
        return self._claims.get(claim_id)

    def add_relationship(self, relationship: Relationship) -> KnowledgeUpdate:
        self._relationships.append(relationship)
        return KnowledgeUpdate(
            kind=KnowledgeUpdateType.RELATIONSHIP_ADDED,
            relationship=relationship,
        )

    def set_provenance(
        self, claim_id: str, provenance: Provenance
    ) -> KnowledgeUpdate:
        self._provenance[claim_id] = provenance
        return KnowledgeUpdate(
            kind=KnowledgeUpdateType.PROVENANCE_UPDATED,
            provenance=ClaimProvenance(claim_id=claim_id, provenance=provenance),
        )


class CounterRecorder(DecisionRecorder):
    def __init__(self) -> None:
        self._count = 0

    def record(self, update: KnowledgeUpdate) -> DecisionEntry:
        self._count += 1
        return DecisionEntry(entry_id=f"decision-{self._count}", update=update)


def make_evidence(content: str) -> Evidence:
    reference = EvidenceReference(
        source_id="source-a",
        location="location",
        acquired_at=datetime.now(),
    )
    return Evidence(content=content, reference=reference)


def make_evidence_set() -> EvidenceSet:
    return EvidenceSet(
        items=(
            make_evidence("alpha"),
            make_evidence("beta"),
        )
    )


def test_pipeline_executes_stages_in_order() -> None:
    events: list[str] = []
    pipeline = SequentialKnowledgePipeline(
        [
            RecordingStage("a", events),
            RecordingStage("b", events),
            RecordingStage("c", events),
        ]
    )

    pipeline.run(make_evidence_set())

    assert events == ["a", "b", "c"]


def test_context_propagates_through_full_pipeline() -> None:
    store = MemoryKnowledgeStore()
    recorder = CounterRecorder()
    pipeline = SequentialKnowledgePipeline(
        [
            FixedAnalyzer(),
            FixedExtractor(),
            FixedResolver(),
            FixedDiscoverer(),
            FixedProvenanceBuilder(),
            store,
            recorder,
        ]
    )

    result = pipeline.run(make_evidence_set())

    assert isinstance(result, KnowledgeResult)
    assert len(result.claims) == 2
    assert store.get_claim("claim-0") is not None
    assert len(result.relationships) == 1
    assert len(result.decisions) == 5
    assert result.decisions[0].update.kind == KnowledgeUpdateType.CLAIM_ADDED
    assert result.decisions[-1].update.kind == KnowledgeUpdateType.PROVENANCE_UPDATED


def test_knowledge_update_is_immutable() -> None:
    update = KnowledgeUpdate(kind=KnowledgeUpdateType.CLAIM_ADDED)

    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(update, "kind", KnowledgeUpdateType.CLAIM_UPDATED)


def test_store_honors_resolution_outcomes() -> None:
    """Issue 9: independent claims are added; refined/superseded/duplicate/
    contradictory claims update existing knowledge."""
    store = MemoryKnowledgeStore()
    context = KnowledgeContext(evidence=make_evidence_set())

    fresh = CanonicalClaim(claim_id="claim-fresh", text="an independent claim")
    refined = CanonicalClaim(claim_id="claim-existing", text="a refined claim")
    context.resolution = ClaimResolution(
        canonical=(fresh, refined),
        outcomes=(
            ResolutionOutcome(
                kind=ResolutionKind.INDEPENDENT,
                candidate_id="candidate-1",
                canonical_id="claim-fresh",
            ),
            ResolutionOutcome(
                kind=ResolutionKind.REFINED,
                candidate_id="candidate-2",
                canonical_id="claim-existing",
            ),
        ),
    )

    result = store.execute(context)

    kinds = [u.kind for u in result.updates]
    assert KnowledgeUpdateType.CLAIM_UPDATED in kinds
    assert KnowledgeUpdateType.CLAIM_ADDED in kinds
    assert store.get_claim("claim-fresh") is not None
    assert store.get_claim("claim-existing") is not None


def test_store_superseded_and_contradictory_are_updates() -> None:
    """Issue 9: superseded and contradictory outcomes update the referenced
    claim instead of re-adding it."""
    store = MemoryKnowledgeStore()
    context = KnowledgeContext(evidence=make_evidence_set())

    existing = CanonicalClaim(claim_id="claim-known", text="existing claim")
    candidate = CanonicalClaim(claim_id="claim-candidate", text="candidate claim")
    context.resolution = ClaimResolution(
        canonical=(existing, candidate),
        outcomes=(
            ResolutionOutcome(
                kind=ResolutionKind.SUPERSEDED,
                candidate_id="candidate-1",
                canonical_id="claim-known",
            ),
            ResolutionOutcome(
                kind=ResolutionKind.CONTRADICTORY,
                candidate_id="candidate-2",
                canonical_id="claim-known",
            ),
        ),
    )

    result = store.execute(context)

    assert [u.kind for u in result.updates] == [
        KnowledgeUpdateType.CLAIM_UPDATED,
        KnowledgeUpdateType.CLAIM_UPDATED,
        KnowledgeUpdateType.CLAIM_ADDED,
    ]


def test_relationship_vocabulary() -> None:
    assert {kind.value for kind in RelationshipType} == {
        "supports",
        "contradicts",
        "depends_on",
        "derived_from",
        "duplicates",
        "refines",
        "supersedes",
    }


def test_resolution_kinds() -> None:
    assert {kind.value for kind in ResolutionKind} == {
        "duplicate",
        "refined",
        "superseded",
        "contradictory",
        "independent",
    }


def test_knowledge_contracts_register_in_container() -> None:
    container = Container()
    container.register(KnowledgePipeline, SequentialKnowledgePipeline([]))
    container.register(ArtifactAnalyzer, FixedAnalyzer())
    container.register(ClaimExtractor, FixedExtractor())
    container.register(ClaimResolver, FixedResolver())
    container.register(RelationshipDiscoverer, FixedDiscoverer())
    container.register(ProvenanceBuilder, FixedProvenanceBuilder())
    container.register(KnowledgeStore, MemoryKnowledgeStore())
    container.register(DecisionRecorder, CounterRecorder())

    assert container.resolve(KnowledgePipeline) is not None
    assert container.resolve(ArtifactAnalyzer) is not None
    assert container.resolve(ClaimExtractor) is not None
    assert container.resolve(ClaimResolver) is not None
    assert container.resolve(RelationshipDiscoverer) is not None
    assert container.resolve(ProvenanceBuilder) is not None
    assert container.resolve(KnowledgeStore) is not None
    assert container.resolve(DecisionRecorder) is not None


def test_no_circular_dependencies() -> None:
    import erie.api
    import erie.core
    import erie.knowledge
    import erie.retrieval

    assert erie.api is not None
    assert erie.core is not None
    assert erie.knowledge is not None
    assert erie.retrieval is not None
