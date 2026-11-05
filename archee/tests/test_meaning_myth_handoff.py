from backend.arche.meaning import MeaningRecord, MeaningSource, MythRecord
from backend.arche.myth_from_meaning import (
    build_myth_record_from_meaning,
    build_myth_records_from_meanings,
)


def test_meaning_record_can_seed_myth_record():
    meaning = MeaningRecord(
        theme="delivered_expression",
        statement="The user accepted the answer.",
        source=MeaningSource.ARCHIVE,
        source_ids=["snapshot_1"],
        strength=0.81,
        confidence=0.81,
        metadata={"source": "delivery_trace", "packet_id": "packet_myth_1"},
    )

    myth = build_myth_record_from_meaning(meaning)

    assert isinstance(myth, MythRecord)
    assert myth.statement == "The user accepted the answer."
    assert myth.confidence == 0.81
    assert myth.evidence_ids == [meaning.meaning_id]
    assert myth.metadata["source"] == "delivery_trace"
    assert myth.metadata["myth_source"] == "meaning_record"
    assert myth.metadata["meaning_id"] == meaning.meaning_id
    assert myth.metadata["theme"] == "delivered_expression"
    assert myth.metadata["strength"] == 0.81


def test_meaning_records_can_seed_myth_records():
    meanings = [
        MeaningRecord(statement="First meaning.", confidence=0.6),
        MeaningRecord(statement="Second meaning.", confidence=0.7),
    ]

    myths = build_myth_records_from_meanings(meanings)

    assert len(myths) == 2
    assert myths[0].statement == "First meaning."
    assert myths[1].statement == "Second meaning."
    assert myths[0].evidence_ids == [meanings[0].meaning_id]
    assert myths[1].evidence_ids == [meanings[1].meaning_id]
