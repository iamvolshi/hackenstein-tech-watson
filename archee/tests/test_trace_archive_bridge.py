from backend.arche.archive import ArchiveSnapshot, ArchiveTrace
from backend.arche.seeds import SeedEvent, SeedTrace
from backend.arche.trace_archive_bridge import archive_trace_from_seed_trace, snapshot_from_seed_trace


def test_trace_snapshot_bridge():
    trace = SeedTrace(
        packet_id="packet_trace_1",
        events=[SeedEvent(event_type="SEED_CREATE", seed_id="seed_1")],
        notes=["handoff"],
        metadata={"count": 1},
    )

    snapshot = snapshot_from_seed_trace(trace)

    assert isinstance(snapshot, ArchiveSnapshot)
    assert snapshot.packet_id == "packet_trace_1"
    assert snapshot.seed_events == trace.events
    assert snapshot.metadata["source"] == "seed_trace"
    assert snapshot.metadata["seed_count"] == 0
    assert snapshot.metadata["event_count"] == 1
    assert snapshot.metadata["notes"] == ["handoff"]


def test_trace_archive_bridge():
    trace = SeedTrace(
        packet_id="packet_trace_2",
        events=[SeedEvent(event_type="SEED_CREATE", seed_id="seed_2")],
        metadata={"count": 1},
    )

    archive_trace = archive_trace_from_seed_trace(trace)

    assert isinstance(archive_trace, ArchiveTrace)
    assert archive_trace.packet_id == "packet_trace_2"
    assert len(archive_trace.snapshots) == 1
    assert archive_trace.snapshots[0].seed_events == trace.events
    assert archive_trace.notes == ["seed_trace_archive"]
    assert archive_trace.metadata["source"] == "seed_trace"
    assert archive_trace.metadata["seed_count"] == 0
    assert archive_trace.metadata["event_count"] == 1
