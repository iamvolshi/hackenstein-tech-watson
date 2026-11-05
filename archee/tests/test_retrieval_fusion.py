from datetime import UTC, datetime, timedelta

from backend.arche.retrieval_fusion import (
    RetrievalEvidenceKind,
    RetrievalLane,
    create_retrieval_fusion,
    create_retrieval_hit,
)


def test_retrieval_fusion_combines_keyword_vector_and_recency():
    now = datetime(2026, 1, 31, tzinfo=UTC)
    fusion = create_retrieval_fusion()
    hits = [
        create_retrieval_hit(
            "memory-1",
            lane=RetrievalLane.EPISODES,
            evidence_kind=RetrievalEvidenceKind.KEYWORD,
            score=0.6,
            rank=2,
        ),
        create_retrieval_hit(
            "memory-1",
            lane=RetrievalLane.EPISODES,
            evidence_kind=RetrievalEvidenceKind.VECTOR,
            score=0.8,
            rank=1,
        ),
        create_retrieval_hit(
            "memory-1",
            lane=RetrievalLane.EPISODES,
            evidence_kind=RetrievalEvidenceKind.RECENCY,
            observed_at=(now - timedelta(days=1)).isoformat(),
        ),
    ]

    scores = fusion.fuse(hits, now=now)

    assert len(scores) == 1
    assert scores[0].item_id == "memory-1"
    assert scores[0].lane == RetrievalLane.EPISODES
    assert scores[0].keyword_score == 0.6
    assert scores[0].vector_score == 0.8
    assert scores[0].recency_score > 0.9
    assert scores[0].reciprocal_rank_score > 0
    assert scores[0].evidence_count == 3


def test_retrieval_fusion_ranks_stronger_evidence_first():
    fusion = create_retrieval_fusion()
    hits = [
        create_retrieval_hit(
            "weak",
            lane=RetrievalLane.FACTS,
            evidence_kind=RetrievalEvidenceKind.KEYWORD,
            score=0.2,
        ),
        create_retrieval_hit(
            "strong",
            lane=RetrievalLane.FACTS,
            evidence_kind=RetrievalEvidenceKind.VECTOR,
            score=0.9,
        ),
    ]

    recommendations = fusion.recommend(hits)

    assert [item.item_id for item in recommendations] == ["strong", "weak"]
    assert recommendations[0].rank == 1
    assert recommendations[0].fusion is not None


def test_retrieval_fusion_respects_limit():
    fusion = create_retrieval_fusion()
    hits = [
        create_retrieval_hit("a", score=0.3),
        create_retrieval_hit("b", score=0.2),
    ]

    recommendations = fusion.recommend(hits, limit=1)

    assert len(recommendations) == 1


def test_retrieval_fusion_preserves_payload_and_metadata():
    fusion = create_retrieval_fusion(metadata={"owner": "recall_surface"})
    hit = create_retrieval_hit(
        "lesson-1",
        lane=RetrievalLane.LESSONS,
        evidence_kind=RetrievalEvidenceKind.KEYWORD,
        score=0.7,
        payload={"summary": "verification beat trust"},
        metadata={"source": "archive"},
    )

    scores = fusion.fuse([hit])

    assert fusion.as_dict()["metadata"] == {"owner": "recall_surface"}
    assert hit.as_dict()["metadata"] == {"source": "archive"}
    assert scores[0].payload == {"summary": "verification beat trust"}


def test_recency_score_decays_with_age():
    now = datetime(2026, 1, 31, tzinfo=UTC)
    fusion = create_retrieval_fusion()
    recent = fusion.recency_score((now - timedelta(days=1)).isoformat(), now=now)
    old = fusion.recency_score((now - timedelta(days=90)).isoformat(), now=now)

    assert recent > old
    assert 0 <= old <= 1
    assert 0 <= recent <= 1
