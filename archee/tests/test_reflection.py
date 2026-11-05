from backend.arche.reflection import (
    ReflectionSource,
    ReflectionTrigger,
    create_reflection_candidate,
    create_reflection_insight,
    create_reflection_request,
    create_reflection_session,
    create_reflection_trace,
)


def test_create_reflection_session_defaults_to_record_impression_and_myth():
    session = create_reflection_session()

    assert session.default_sources == [
        ReflectionSource.LONG_TERM_STORE,
        ReflectionSource.IMPRESSION,
        ReflectionSource.MYTH,
    ]


def test_session_creates_request_with_default_sources():
    session = create_reflection_session()

    request = session.request(
        "relationship pattern",
        trigger=ReflectionTrigger.GRAY_AREA,
        metadata={"reason": "compressed memory gap"},
    )

    assert request.subject == "relationship pattern"
    assert request.trigger == ReflectionTrigger.GRAY_AREA
    assert request.sources == session.default_sources
    assert request.metadata["reason"] == "compressed memory gap"


def test_create_reflection_request_preserves_trigger_and_sources():
    request = create_reflection_request(
        "launch review",
        trigger=ReflectionTrigger.MILESTONE,
        sources=[ReflectionSource.CONVERSATION],
    )

    assert request.subject == "launch review"
    assert request.trigger == ReflectionTrigger.MILESTONE
    assert request.sources == [ReflectionSource.CONVERSATION]


def test_session_creates_trace_for_request():
    session = create_reflection_session()
    request = session.request("drift check", trigger=ReflectionTrigger.DRIFT_CHECK)

    trace = session.trace(request, notes=["compare transcript against myth"])

    assert trace.request is request
    assert trace.notes == ["compare transcript against myth"]
    assert trace.candidates == []
    assert trace.insights == []


def test_trace_accumulates_candidates_and_insights():
    request = create_reflection_request("failure review")
    trace = create_reflection_trace(request=request)

    candidate = create_reflection_candidate(
        "The original transcript remains unchanged.",
        source=ReflectionSource.LONG_TERM_STORE,
        source_id="turn-1",
        weight=0.8,
    )
    insight = create_reflection_insight(
        "Meaning changed; record did not.",
        candidate_ids=[candidate.candidate_id],
        confidence=0.7,
    )

    assert trace.add_candidate(candidate) is candidate
    assert trace.add_insight(insight) is insight
    assert trace.candidates == [candidate]
    assert trace.insights == [insight]


def test_reflection_records_are_serializable():
    session = create_reflection_session(metadata={"mode": "reflection"})
    request = session.request("success review", trigger=ReflectionTrigger.SUCCESS)
    candidate = create_reflection_candidate("A remembered success.")
    insight = create_reflection_insight("Success created confidence.")
    trace = session.trace(request, candidates=[candidate], insights=[insight])

    assert session.as_dict()["metadata"] == {"mode": "reflection"}
    assert request.as_dict()["subject"] == "success review"
    assert candidate.as_dict()["content"] == "A remembered success."
    assert insight.as_dict()["content"] == "Success created confidence."
    assert trace.as_dict()["request"]["subject"] == "success review"
