"""Knowledge construction context.

Mutable state threaded through the knowledge pipeline. Stages read and write
the context; the context contains no engine state and no vendor types.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from erie.api.evidence import EvidenceSet
from erie.knowledge.models import (
    AnalyzedArtifact,
    Claim,
    ClaimProvenance,
    ClaimResolution,
    Relationship,
)
from erie.knowledge.updates import DecisionEntry, KnowledgeUpdate


@dataclass
class KnowledgeContext:
    """Mutable execution state shared between knowledge pipeline stages.

    ``updates`` is set by the knowledge store stage when it commits resolved
    knowledge; ``decisions`` is set by the decision recorder stage.
    """

    evidence: EvidenceSet
    artifacts: tuple[AnalyzedArtifact, ...] = ()
    claims: tuple[Claim, ...] = ()
    resolution: ClaimResolution | None = None
    relationships: tuple[Relationship, ...] = ()
    provenance: tuple[ClaimProvenance, ...] = ()
    updates: tuple[KnowledgeUpdate, ...] = ()
    decisions: tuple[DecisionEntry, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    diagnostics: dict[str, Any] = field(default_factory=dict)
