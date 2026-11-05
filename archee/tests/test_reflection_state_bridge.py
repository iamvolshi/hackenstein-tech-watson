from backend.arche.reflection import (
    create_reflection_candidate,
    create_reflection_insight,
    create_reflection_request,
    create_reflection_trace,
)
from backend.arche.state_from_reflection import (
    build_state_authorities_from_reflections,
    build_state_authority_from_reflection,
)
from backend.arche.state_mode import StateModeAuthority


def test_reflection_trace_can_build_state_authority():
    request = create_reflection_request("revisit delivered answer")
    candidate = create_reflection_candidate("Need slower posture.", weight=0.42)
    insight = create_reflection_insight("Reflective posture is appropriate.", confidence=0.77)
    trace = create_reflection_trace(
        request=request,
        candidates=[candidate],
        insights=[insight],
        metadata={"state_id": "St4", "mode_id": "111", "handoff": "archive_to_reflection"},
    )

    authority = build_state_authority_from_reflection(trace)

    assert isinstance(authority, StateModeAuthority)
    assert authority.state is not None
    assert authority.mode is not None
    assert authority.state.state_id == "St4"
    assert authority.mode.mode_id == "111"
    assert authority.authorized is False
    assert authority.source == "reflection_trace"
    assert authority.confidence == 0.77
    assert authority.metadata["trace_id"] == trace.trace_id
    assert authority.metadata["candidate_count"] == 1
    assert authority.metadata["insight_count"] == 1
    assert authority.metadata["handoff"] == "archive_to_reflection"


def test_reflection_trace_defaults_to_reflective_companion_authority():
    trace = create_reflection_trace(
        candidates=[create_reflection_candidate("Candidate only.", weight=0.51)],
    )

    authority = build_state_authority_from_reflection(trace)

    assert authority.state is not None
    assert authority.mode is not None
    assert authority.state.state_id == "St4"
    assert authority.mode.mode_id == "111"
    assert authority.confidence == 0.51


def test_reflection_traces_can_build_state_authorities():
    traces = [
        create_reflection_trace(
            insights=[create_reflection_insight("One.", confidence=0.25)],
        ),
        create_reflection_trace(
            insights=[create_reflection_insight("Two.", confidence=0.75)],
        ),
    ]

    authorities = build_state_authorities_from_reflections(traces)

    assert len(authorities) == 2
    assert [authority.confidence for authority in authorities] == [0.25, 0.75]
