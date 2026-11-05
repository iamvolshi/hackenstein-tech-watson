"""Knowledge store contract.

The canonical engine interface for structured knowledge. It is an in-memory
abstraction over the engine's knowledge — not a database and not persistence.
As a pipeline stage it commits resolved knowledge and records the resulting
``KnowledgeUpdate`` records on the context.

Resolution outcomes are honored: independent claims are added, while claims
classified as duplicates, refinements, supersessions, or contradictions are
committed as updates to the existing knowledge they reference.
"""

from __future__ import annotations

from abc import abstractmethod

from erie.knowledge.context import KnowledgeContext
from erie.knowledge.models import (
    CanonicalClaim,
    Provenance,
    Relationship,
    ResolutionKind,
)
from erie.knowledge.stages import KnowledgeStage
from erie.knowledge.updates import KnowledgeUpdate


class KnowledgeStore(KnowledgeStage):
    """The canonical engine interface for structured knowledge.

    Every mutation returns the ``KnowledgeUpdate`` describing the change, which
    the decision recorder consumes.
    """

    @abstractmethod
    def add_claim(self, claim: CanonicalClaim) -> KnowledgeUpdate:
        """Add a canonical claim and return the resulting update."""

    @abstractmethod
    def update_claim(self, claim: CanonicalClaim) -> KnowledgeUpdate:
        """Update a canonical claim and return the resulting update."""

    @abstractmethod
    def get_claim(self, claim_id: str) -> CanonicalClaim | None:
        """Return a canonical claim by id."""

    @abstractmethod
    def add_relationship(self, relationship: Relationship) -> KnowledgeUpdate:
        """Add a relationship and return the resulting update."""

    @abstractmethod
    def set_provenance(
        self, claim_id: str, provenance: Provenance
    ) -> KnowledgeUpdate:
        """Associate provenance with a claim and return the resulting update."""

    def execute(self, context: KnowledgeContext) -> KnowledgeContext:
        """Commit resolved knowledge and record updates on the context.

        Claims classified as independent (or carrying no outcome) are added.
        Claims classified as duplicate, refined, superseded, or contradictory
        update the existing knowledge they reference.
        """
        updates: list[KnowledgeUpdate] = []
        resolution = context.resolution
        if resolution is not None:
            canonical_by_id = {
                claim.claim_id: claim for claim in resolution.canonical
            }
            updated_ids: set[str] = set()
            for outcome in resolution.outcomes:
                if outcome.kind == ResolutionKind.INDEPENDENT:
                    continue
                target_id = outcome.canonical_id or outcome.candidate_id
                if target_id is None:
                    continue
                target = canonical_by_id.get(target_id) or self.get_claim(target_id)
                if target is None:
                    continue
                updated_ids.add(target.claim_id)
                updates.append(self.update_claim(target))
            for claim in resolution.canonical:
                if claim.claim_id in updated_ids:
                    continue
                updates.append(self.add_claim(claim))
        for relationship in context.relationships:
            updates.append(self.add_relationship(relationship))
        for claim_provenance in context.provenance:
            updates.append(
                self.set_provenance(
                    claim_provenance.claim_id, claim_provenance.provenance
                )
            )
        context.updates = tuple(updates)
        return context
