from backend.arche.archive import ArchiveSnapshot, ArchiveTrace
from backend.arche.archive_from_delivery import (
    build_archive_snapshot_from_delivery,
    build_archive_trace_from_delivery,
)
from backend.arche.delivery import create_delivery_trace
from backend.arche.meaning import MeaningRecord, MeaningSource
from backend.arche.meaning_from_archive import (
    build_meaning_record_from_archive_snapshot,
    build_meaning_records_from_archive_trace,
)


def test_delivery_trace_can_seed_archive_snapshot():
    delivery = create_delivery_trace(
        raw_text="Clear final answer.",
        packet_id="packet_archive_1",
        metadata={"handoff": "model_to_delivery"},
    )

    snapshot = build_archive_snapshot_from_delivery(
        delivery,
        expected={"tone": "clear"},
        observed={"tone": "clear"},
        confidence=0.92,
    )

    assert isinstance(snapshot, ArchiveSnapshot)
    assert snapshot.packet_id == "packet_archive_1"
    assert snapshot.expression is delivery.expression
    assert snapshot.outcome.expected["tone"] == "clear"
    assert snapshot.outcome.observed["tone"] == "clear"
    assert snapshot.outcome.confidence == 0.92
    assert snapshot.metadata["source"] == "delivery_trace"
    assert snapshot.metadata["handoff"] == "model_to_delivery"


def test_delivery_trace_can_seed_archive_trace():
    delivery = create_delivery_trace(raw_text="Archived answer.", packet_id="packet_archive_2")

    trace = build_archive_trace_from_delivery(delivery)

    assert isinstance(trace, ArchiveTrace)
    assert trace.packet_id == "packet_archive_2"
    assert len(trace.snapshots) == 1
    assert trace.snapshots[0].expression.content == "Archived answer."
    assert trace.metadata["source"] == "delivery_trace"
    assert trace.notes == ["Delivery expression captured as archive snapshot."]


def test_archive_snapshot_can_seed_meaning_record():
    delivery = create_delivery_trace(raw_text="This should become meaning.", packet_id="packet_meaning_1")
    snapshot = build_archive_snapshot_from_delivery(
        delivery,
        observed={"user_response": "accepted"},
        confidence=0.81,
    )

    meaning = build_meaning_record_from_archive_snapshot(snapshot)

    assert isinstance(meaning, MeaningRecord)
    assert meaning.theme == "delivered_expression"
    assert meaning.statement == "This should become meaning."
    assert meaning.source == MeaningSource.ARCHIVE
    assert meaning.source_ids == [snapshot.snapshot_id]
    assert meaning.strength == 0.81
    assert meaning.confidence == 0.81
    assert meaning.metadata["source"] == "delivery_trace"
    assert meaning.metadata["packet_id"] == "packet_meaning_1"
    assert meaning.metadata["observed"] == {"user_response": "accepted"}


def test_archive_trace_can_seed_meaning_records():
    delivery = create_delivery_trace(raw_text="Trace level meaning.", packet_id="packet_meaning_2")
    trace = build_archive_trace_from_delivery(delivery)

    meanings = build_meaning_records_from_archive_trace(trace)

    assert len(meanings) == 1
    assert meanings[0].statement == "Trace level meaning."
    assert meanings[0].source == MeaningSource.ARCHIVE
