"""
Retrieval fusion primitives for ARCHEngine.

Retrieval fusion supports RecallSurface by combining keyword, vector, and
recency evidence into ranked recall candidates.

It does not own memory, meaning, lessons, myths, archive policy, or behavior.
It answers what might matter, not what is true or what should be done.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from math import exp
from typing import Any
from uuid import uuid4


RETRIEVAL_FUSION_VERSION = "0.1.0"


class RetrievalLane(str, Enum):
    """Retrieval spaces that may contribute evidence."""

    FACTS = "facts"
    EPISODES = "episodes"
    RELATIONSHIPS = "relationships"
    MYTHS = "myths"
    LESSONS = "lessons"
    CULTURE = "culture"
    CUSTOM = "custom"


class RetrievalEvidenceKind(str, Enum):
    """Evidence source for a retrieval hit."""

    KEYWORD = "keyword"
    VECTOR = "vector"
    RECENCY = "recency"
    CUSTOM = "custom"


@dataclass(slots=True)
class RetrievalHit:
    """One retrieval hit from one evidence source."""

    hit_id: str = field(default_factory=lambda: str(uuid4()))
    item_id: str = ""
    lane: RetrievalLane = RetrievalLane.CUSTOM
    evidence_kind: RetrievalEvidenceKind = RetrievalEvidenceKind.CUSTOM
    score: float = 0.0
    rank: int | None = None
    observed_at: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable retrieval hit."""
        return asdict(self)


@dataclass(slots=True)
class FusionScore:
    """Combined retrieval score for one item."""

    score_id: str = field(default_factory=lambda: str(uuid4()))
    item_id: str = ""
    lane: RetrievalLane = RetrievalLane.CUSTOM
    fused_score: float = 0.0
    keyword_score: float = 0.0
    vector_score: float = 0.0
    recency_score: float = 0.0
    reciprocal_rank_score: float = 0.0
    evidence_count: int = 0
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable fusion score."""
        return asdict(self)


@dataclass(slots=True)
class RetrievalRecommendation:
    """Ranked retrieval recommendation for RecallSurface."""

    recommendation_id: str = field(default_factory=lambda: str(uuid4()))
    item_id: str = ""
    lane: RetrievalLane = RetrievalLane.CUSTOM
    rank: int = 0
    fusion: FusionScore | None = None
    reason: str = "retrieval evidence fused"
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable retrieval recommendation."""
        return asdict(self)


@dataclass(slots=True)
class RetrievalFusion:
    """Inert retrieval fusion surface."""

    fusion_id: str = field(default_factory=lambda: str(uuid4()))
    keyword_weight: float = 1.0
    vector_weight: float = 1.0
    recency_weight: float = 0.25
    rank_constant: int = 60
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable fusion surface snapshot."""
        return asdict(self)

    def recency_score(self, observed_at: str | None, *, now: datetime | None = None) -> float:
        """Return a bounded recency score from an ISO timestamp."""
        if not observed_at:
            return 0.0
        current = now or datetime.now(UTC)
        observed = datetime.fromisoformat(observed_at)
        age_days = max((current - observed).total_seconds() / 86400, 0.0)
        return exp(-age_days / 30.0)

    def fuse(self, hits: list[RetrievalHit], *, now: datetime | None = None) -> list[FusionScore]:
        """Fuse retrieval hits by item id."""
        grouped: dict[tuple[str, RetrievalLane], list[RetrievalHit]] = {}
        for hit in hits:
            grouped.setdefault((hit.item_id, hit.lane), []).append(hit)

        scores: list[FusionScore] = []
        for (item_id, lane), item_hits in grouped.items():
            keyword = max(
                (hit.score for hit in item_hits if hit.evidence_kind == RetrievalEvidenceKind.KEYWORD),
                default=0.0,
            )
            vector = max(
                (hit.score for hit in item_hits if hit.evidence_kind == RetrievalEvidenceKind.VECTOR),
                default=0.0,
            )
            recency = max(
                (
                    self.recency_score(hit.observed_at, now=now)
                    for hit in item_hits
                    if hit.evidence_kind == RetrievalEvidenceKind.RECENCY or hit.observed_at
                ),
                default=0.0,
            )
            rank_score = sum(
                1.0 / (self.rank_constant + hit.rank)
                for hit in item_hits
                if hit.rank is not None and hit.rank > 0
            )
            fused = (
                self.keyword_weight * keyword
                + self.vector_weight * vector
                + self.recency_weight * recency
                + rank_score
            )
            payload = next((hit.payload for hit in item_hits if hit.payload), {})
            scores.append(
                FusionScore(
                    item_id=item_id,
                    lane=lane,
                    fused_score=fused,
                    keyword_score=keyword,
                    vector_score=vector,
                    recency_score=recency,
                    reciprocal_rank_score=rank_score,
                    evidence_count=len(item_hits),
                    payload=dict(payload),
                )
            )

        scores.sort(key=lambda score: (-score.fused_score, score.item_id))
        return scores

    def recommend(
        self,
        hits: list[RetrievalHit],
        *,
        limit: int | None = None,
        now: datetime | None = None,
    ) -> list[RetrievalRecommendation]:
        """Return ranked retrieval recommendations."""
        scores = self.fuse(hits, now=now)
        if limit is not None:
            scores = scores[:limit]
        return [
            RetrievalRecommendation(
                item_id=score.item_id,
                lane=score.lane,
                rank=index + 1,
                fusion=score,
            )
            for index, score in enumerate(scores)
        ]


def create_retrieval_hit(
    item_id: str,
    *,
    lane: RetrievalLane = RetrievalLane.CUSTOM,
    evidence_kind: RetrievalEvidenceKind = RetrievalEvidenceKind.CUSTOM,
    score: float = 0.0,
    rank: int | None = None,
    observed_at: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> RetrievalHit:
    """Create a retrieval hit record."""
    return RetrievalHit(
        item_id=item_id,
        lane=lane,
        evidence_kind=evidence_kind,
        score=score,
        rank=rank,
        observed_at=observed_at,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_retrieval_fusion(
    *,
    keyword_weight: float = 1.0,
    vector_weight: float = 1.0,
    recency_weight: float = 0.25,
    rank_constant: int = 60,
    metadata: dict[str, Any] | None = None,
) -> RetrievalFusion:
    """Create an inert retrieval fusion surface."""
    return RetrievalFusion(
        keyword_weight=keyword_weight,
        vector_weight=vector_weight,
        recency_weight=recency_weight,
        rank_constant=rank_constant,
        metadata=dict(metadata or {}),
    )
