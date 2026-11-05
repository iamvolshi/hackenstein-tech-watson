from backend.arche.meaning import MythRecord
from backend.arche.seed_from_myth import build_seed_from_myth, build_seed_trace_from_myths
from backend.arche.seeds import AsyncSeed, SeedEvent, SeedTrace


def test_myth_record_builds_async_seed():
    myth = MythRecord(
        statement="Stable record.",
        confidence=0.79,
        evidence_ids=["meaning_1"],
        metadata={"packet_id": "packet_seed_1", "theme": "delivered_expression", "strength": 0.81},
    )

    seed = build_seed_from_myth(myth)

    assert isinstance(seed, AsyncSeed)
    assert seed.seed_type == "myth"
    assert seed.label == "delivered_expression"
    assert seed.weight == 0.81
    assert seed.confidence == 0.79
    assert seed.status == "dormant"
    assert seed.metadata["source"] == "myth_record"
    assert seed.metadata["myth_id"] == myth.myth_id
    assert seed.evidence[0].seed_id == seed.seed_id
    assert seed.evidence[0].source == "myth_record"
    assert seed.evidence[0].summary == "Stable record."
    assert seed.evidence[0].metadata["evidence_ids"] == ["meaning_1"]


def test_myth_records_build_seed_trace():
    myths = [
        MythRecord(statement="First.", confidence=0.8, metadata={"theme": "a", "strength": 0.7}),
        MythRecord(statement="Second.", confidence=0.6, metadata={"theme": "b", "strength": 0.5}),
    ]

    trace = build_seed_trace_from_myths(myths)

    assert isinstance(trace, SeedTrace)
    assert len(trace.seeds) == 2
    assert len(trace.events) == 2
    assert trace.notes == ["myth_to_seed_handoff"]
    assert trace.metadata["source"] == "myth_records"
    assert trace.metadata["count"] == 2
    assert isinstance(trace.events[0], SeedEvent)
    assert trace.events[0].event_type == "SEED_CREATE"
    assert trace.events[0].seed_id == trace.seeds[0].seed_id
    assert trace.events[0].evidence is trace.seeds[0].evidence[0]
