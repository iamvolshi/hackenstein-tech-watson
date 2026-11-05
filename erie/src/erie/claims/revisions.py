"""Claim revision history (append-only, immutable).

Preserved from SHERLOCK (claimEngine.js:15-17 claim revision types,
90-101 rev_1 record, 119-123 revision-type rules, 142-156 history record).

Invariants (KNOWLEDGE_INVARIANTS.md §4):
  - History is immutable: never overwrite a revision.
  - revision_count increments by exactly 1 per revision.
  - revision_type follows the classification rules.
  - previous_confidence / previous_status are preserved when confidence changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime

from erie.claims.models import (
    Claim,
    ClaimRevision,
    ClaimStatus,
    RevisionType,
    confidence_to_status,
)


@dataclass(frozen=True)
class RevisionRule:
    """Documents a revision-type classification rule (claimEngine.js:119-123)."""

    name: str
    predicate: str


REVISION_RULES: tuple[RevisionRule, ...] = (
    RevisionRule("retired", "updates.retired is True"),
    RevisionRule("merged", "updates.merge_into is set"),
    RevisionRule("corrected", "confidence decreased"),
    RevisionRule("updated", "default"),
)


def classify_revision_type(
    *,
    retired: bool = False,
    merge_into: str | None = None,
    confidence_changed: bool = False,
    confidence_decreased: bool = False,
) -> RevisionType:
    """Determine the revision type for an update (claimEngine.js:120-123)."""
    if retired:
        return RevisionType.RETIRED
    if merge_into is not None:
        return RevisionType.MERGED
    if confidence_changed and confidence_decreased:
        return RevisionType.CORRECTED
    return RevisionType.UPDATED


@dataclass(frozen=True)
class ClaimRevisionHistory:
    """Append-only, immutable history of a claim's revisions.

    The base revision (created) is revision 1. Each subsequent revision appends
    a new :class:`ClaimRevision` and never mutates prior entries.
    """

    claim_id: str
    revisions: tuple[ClaimRevision, ...] = field(default_factory=tuple)

    def __len__(self) -> int:
        return len(self.revisions)

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(self.revisions)

    @property
    def latest(self) -> ClaimRevision | None:
        return self.revisions[-1] if self.revisions else None

    @property
    def revision_count(self) -> int:
        return len(self.revisions)

    def append(self, revision: ClaimRevision) -> "ClaimRevisionHistory":
        """Return a new history with ``revision`` appended (immutable)."""
        return ClaimRevisionHistory(
            claim_id=self.claim_id,
            revisions=(*self.revisions, revision),
        )

    def at(self, revision_number: int) -> ClaimRevision | None:
        """Return the revision at ``revision_number`` (1-based), if present."""
        if revision_number < 1 or revision_number > len(self.revisions):
            return None
        return self.revisions[revision_number - 1]


def create_base_revision(claim: Claim) -> ClaimRevision:
    """Build the initial ``created`` revision from a Claim (rev_1, claimEngine.js:90-101)."""
    return ClaimRevision(
        revision=1,
        revision_type=RevisionType.CREATED,
        statement=claim.statement,
        confidence=claim.confidence,
        status=claim.status,
        evidence_ids=claim.evidence_ids,
        finding_ids=claim.finding_ids,
        questions=claim.questions,
    )


def create_revision(
    prior: ClaimRevision,
    *,
    statement: str | None = None,
    confidence: float | None = None,
    status: ClaimStatus | None = None,
    evidence_ids: tuple[str, ...] | None = None,
    finding_ids: tuple[str, ...] | None = None,
    questions: tuple[str, ...] | None = None,
    revision_type: RevisionType | None = None,
    retired: bool = False,
    merge_into: str | None = None,
    created_at: datetime | None = None,
) -> tuple[ClaimRevision, ClaimRevision]:
    """Return ``(new_revision, prior_snapshot)`` for an update.

    The prior state is captured in ``new_revision.previous_confidence`` /
    ``previous_status`` so history always carries the diff context
    (claimEngine.js:151-152). ``revision_type`` is computed per the rules when
    not supplied explicitly (claimEngine.js:120-123).
    """
    new_rev = prior.revision + 1
    new_confidence = prior.confidence if confidence is None else confidence
    if status is not None:
        new_status = status
    elif confidence is not None:
        new_status = confidence_to_status(new_confidence)
    else:
        new_status = prior.status
    new_type = revision_type or classify_revision_type(
        retired=retired,
        merge_into=merge_into,
        confidence_changed=confidence is not None,
        confidence_decreased=(
            confidence is not None and confidence < prior.confidence
        ),
    )

    snapshot = replace(
        prior,
        confidence=new_confidence,
        status=new_status,
    )
    revision = ClaimRevision(
        revision=new_rev,
        revision_type=new_type,
        statement=statement if statement is not None else prior.statement,
        confidence=new_confidence,
        status=new_status,
        evidence_ids=prior.evidence_ids if evidence_ids is None else evidence_ids,
        finding_ids=prior.finding_ids if finding_ids is None else finding_ids,
        questions=prior.questions if questions is None else questions,
        previous_confidence=prior.confidence,
        previous_status=prior.status,
        created_at=created_at or datetime.now(),
    )
    return revision, snapshot
