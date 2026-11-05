"""Knowledge change records.

``KnowledgeUpdate`` is an immutable description of a change to the knowledge
store. ``DecisionEntry`` is a decision ledger record produced from an update.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from erie.knowledge.models import CanonicalClaim, ClaimProvenance, Relationship


class KnowledgeUpdateType(StrEnum):
    """The kinds of change that can occur to the knowledge store."""

    CLAIM_ADDED = "claim_added"
    CLAIM_UPDATED = "claim_updated"
    RELATIONSHIP_ADDED = "relationship_added"
    PROVENANCE_UPDATED = "provenance_updated"


@dataclass(frozen=True)
class KnowledgeUpdate:
    """An immutable description of a change to the knowledge store.

    Exactly one of ``claim``, ``relationship``, or ``provenance`` is populated
    according to ``kind``.
    """

    kind: KnowledgeUpdateType
    claim: CanonicalClaim | None = None
    relationship: Relationship | None = None
    provenance: ClaimProvenance | None = None
    at: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class DecisionEntry:
    """A decision ledger entry recording a knowledge update."""

    entry_id: str
    update: KnowledgeUpdate
    at: datetime = field(default_factory=datetime.now)
