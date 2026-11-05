from backend.arche.archive import ArchiveTrace
from backend.arche.archive_from_delivery import build_archive_snapshot_from_delivery
from backend.arche.delivery import create_delivery_trace
from backend.arche.reflection import ReflectionSource
from backend.arche.reflection_from_archive import (
    reflection_candidate_from_archive_snapshot,
    reflection_request_from_archive_trace,
    reflection_trace_from_archive_trace,
)


def test_archive_snapshot_can_become_reflection_candidate():
    delivery = create_delivery_trace(raw_text="Remember this answer.", packet_id="packet_reflect_1")
    snapshot = build_archive_snapshot_from_delivery(delivery, confidence=0.73)

    candidate = reflection_candidate_from_archive_snapshot(snapshot)

    assert candidate.source == ReflectionSource.LONG_TERM_STORE
    assert candidate.source_id == snapshot.snapshot_id
    assert candidate.content == "Remember this answer."
    assert candidate.weight == 0.73
    assert candidate.metadata["archive_source"] == "archive_snapshot"
    assert candidate.metadata["packet_id"] == "packet_reflect_1"


def test_archive_trace_can_build_reflection_request():
    trace = ArchiveTrace(packet_id="packet_reflect_2", metadata={"handoff": "archive"})

    request = reflection_request_from_archive_trace(trace)

    assert request.subject == "archive_trace:packet_reflect_2"
    assert request.sources == [ReflectionSource.LONG_TERM_STORE]
    assert request.metadata["archive_source"] == "archive_trace"
    assert request.metadata["handoff"] == "archive"


def test_archive_trace_can_build_reflection_trace():
    delivery = create_delivery_trace(raw_text="Reflection candidate text.", packet_id="packet_reflect_3")
    snapshot = build_archive_snapshot_from_delivery(delivery, confidence=0.64)
    trace = ArchiveTrace(packet_id="packet_reflect_3", snapshots=[snapshot])

    reflection_trace = reflection_trace_from_archive_trace(trace)

    assert reflection_trace.request is not None
    assert reflection_trace.request.subject == "archive_trace:packet_reflect_3"
    assert len(reflection_trace.candidates) == 1
    assert reflection_trace.candidates[0].content == "Reflection candidate text."
    assert reflection_trace.notes == ["archive_trace_reflection_candidates"]
    assert reflection_trace.metadata["archive_source"] == "archive_trace"
