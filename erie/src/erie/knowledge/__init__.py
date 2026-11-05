"""Knowledge construction subsystem — execution model.

Retrieval gathers evidence; this package transforms evidence into structured,
durable knowledge:

    evidence set -> artifact analysis -> claim extraction -> claim resolution
                  -> relationship discovery -> provenance -> knowledge store
                  -> decision ledger

Knowledge is the durable layer ERIE reasons over. Later, when a consumer asks
for context, ERIE retrieves knowledge, not documents.
"""

from erie.knowledge.context import KnowledgeContext
from erie.knowledge.models import (
    AnalyzedArtifact,
    CanonicalClaim,
    Claim,
    ClaimProvenance,
    ClaimResolution,
    Provenance,
    Relationship,
    RelationshipType,
    ResolutionKind,
    ResolutionOutcome,
)
from erie.knowledge.pipeline import (
    KnowledgePipeline,
    KnowledgeResult,
    SequentialKnowledgePipeline,
)
from erie.knowledge.provenance import ProvenanceBuilder
from erie.knowledge.recorder import DecisionRecorder
from erie.knowledge.resolver import ClaimResolver
from erie.knowledge.stages import (
    ArtifactAnalyzer,
    ClaimExtractor,
    KnowledgeStage,
    RelationshipDiscoverer,
)
from erie.knowledge.store import KnowledgeStore
from erie.knowledge.updates import DecisionEntry, KnowledgeUpdate, KnowledgeUpdateType

__all__ = [
    "AnalyzedArtifact",
    "ArtifactAnalyzer",
    "CanonicalClaim",
    "Claim",
    "ClaimExtractor",
    "ClaimProvenance",
    "ClaimResolution",
    "ClaimResolver",
    "DecisionEntry",
    "DecisionRecorder",
    "KnowledgeContext",
    "KnowledgePipeline",
    "KnowledgeResult",
    "KnowledgeStage",
    "KnowledgeStore",
    "KnowledgeUpdate",
    "KnowledgeUpdateType",
    "Provenance",
    "ProvenanceBuilder",
    "Relationship",
    "RelationshipDiscoverer",
    "RelationshipType",
    "ResolutionKind",
    "ResolutionOutcome",
    "SequentialKnowledgePipeline",
]
