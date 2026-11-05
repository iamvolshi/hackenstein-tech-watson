from backend.arche import (
    RecallCandidate,
    RecallHit,
    RecallRequest,
    RecallSource,
    RecallSurface,
    RecallTrace,
    create_recall_candidate,
    create_recall_hit,
    create_recall_request,
    create_recall_surface,
    create_recall_trace,
)


def test_create_recall_request():
    request = create_recall_request(
        "find prior answer",
        source_order=[RecallSource.CONVERSATION],
        max_candidates=3,
        metadata={"scope": "test"},
    )

    assert isinstance(request, RecallRequest)
    assert request.query == "find prior answer"
    assert request.source_order == [RecallSource.CONVERSATION]
    assert request.max_candidates == 3
    assert request.metadata == {"scope": "test"}
    assert request.request_id
    assert request.created_at


def test_create_recall_candidate():
    candidate = create_recall_candidate(
        "remembered text",
        source=RecallSource.WORKSPACE,
        source_id="paper-1",
        score=0.8,
        metadata={"kind": "paper"},
    )

    assert isinstance(candidate, RecallCandidate)
    assert candidate.source == RecallSource.WORKSPACE
    assert candidate.source_id == "paper-1"
    assert candidate.content == "remembered text"
    assert candidate.score == 0.8
    assert candidate.metadata == {"kind": "paper"}


def test_create_recall_hit():
    candidate = create_recall_candidate("memory", score=0.9)

    hit = create_recall_hit(
        candidate,
        used=True,
        reason="best match",
        confidence=0.7,
        metadata={"selected": True},
    )

    assert isinstance(hit, RecallHit)
    assert hit.candidate is candidate
    assert hit.used is True
    assert hit.reason == "best match"
    assert hit.confidence == 0.7
    assert hit.metadata == {"selected": True}


def test_create_recall_trace_and_append_items():
    request = create_recall_request("find it")
    candidate = create_recall_candidate("result")
    hit = create_recall_hit(candidate, used=True)
    trace = create_recall_trace(request=request, notes=["started"])

    added_candidate = trace.add_candidate(candidate)
    added_hit = trace.add_hit(hit)

    assert isinstance(trace, RecallTrace)
    assert trace.request is request
    assert added_candidate is candidate
    assert added_hit is hit
    assert trace.candidates == [candidate]
    assert trace.hits == [hit]
    assert trace.notes == ["started"]


def test_create_recall_surface_defaults_source_order():
    surface = create_recall_surface(metadata={"scope": "recall"})

    assert isinstance(surface, RecallSurface)
    assert surface.default_source_order == [
        RecallSource.EXPRESSION_CACHE,
        RecallSource.WORKSPACE,
        RecallSource.CONVERSATION,
        RecallSource.LONG_TERM,
        RecallSource.ARK,
        RecallSource.HIVE,
        RecallSource.CULTURE,
    ]
    assert surface.metadata == {"scope": "recall"}


def test_create_recall_surface_accepts_custom_source_order():
    surface = create_recall_surface(
        default_source_order=[RecallSource.CONVERSATION, RecallSource.ARK]
    )

    assert surface.default_source_order == [RecallSource.CONVERSATION, RecallSource.ARK]


def test_surface_request_uses_default_source_order():
    surface = create_recall_surface(
        default_source_order=[RecallSource.WORKSPACE, RecallSource.CONVERSATION]
    )

    request = surface.request("find workspace", max_candidates=2)

    assert request.query == "find workspace"
    assert request.source_order == [RecallSource.WORKSPACE, RecallSource.CONVERSATION]
    assert request.max_candidates == 2


def test_surface_request_accepts_override_source_order():
    surface = create_recall_surface(default_source_order=[RecallSource.WORKSPACE])

    request = surface.request("find ark", source_order=[RecallSource.ARK])

    assert request.source_order == [RecallSource.ARK]


def test_recall_surface_as_dict_serializes_source_order():
    surface = create_recall_surface(default_source_order=[RecallSource.CONVERSATION])

    snapshot = surface.as_dict()

    assert snapshot["surface_id"] == surface.surface_id
    assert snapshot["default_source_order"] == [RecallSource.CONVERSATION]


def test_recall_trace_as_dict_serializes_nested_items():
    request = create_recall_request("find")
    candidate = create_recall_candidate("result")
    hit = create_recall_hit(candidate, confidence=0.5)
    trace = create_recall_trace(request=request, candidates=[candidate], hits=[hit])

    snapshot = trace.as_dict()

    assert snapshot["request"]["request_id"] == request.request_id
    assert snapshot["candidates"][0]["candidate_id"] == candidate.candidate_id
    assert snapshot["hits"][0]["hit_id"] == hit.hit_id
    assert snapshot["hits"][0]["confidence"] == 0.5
