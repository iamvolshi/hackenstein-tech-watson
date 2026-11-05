from backend.arche.meaning import (
    MeaningPressureKind,
    MeaningSource,
    create_impression_record,
    create_meaning_pressure,
    create_meaning_pressure_field,
    create_meaning_record,
    create_myth_record,
)


def test_create_impression_record_preserves_weak_association():
    impression = create_impression_record(
        "old workshop",
        valence=0.4,
        strength=0.7,
        confidence=0.5,
        source_ids=["turn-1"],
        tags=["craft", "memory"],
    )

    assert impression.subject == "old workshop"
    assert impression.valence == 0.4
    assert impression.strength == 0.7
    assert impression.confidence == 0.5
    assert impression.source_ids == ["turn-1"]
    assert impression.tags == ["craft", "memory"]


def test_create_myth_record_preserves_narrative_assumption():
    myth = create_myth_record(
        "Preparation prevents suffering.",
        confidence=0.8,
        evidence_ids=["lesson-1"],
        counter_evidence_ids=["failure-1"],
    )

    assert myth.statement == "Preparation prevents suffering."
    assert myth.confidence == 0.8
    assert myth.evidence_ids == ["lesson-1"]
    assert myth.counter_evidence_ids == ["failure-1"]


def test_create_meaning_record_preserves_candidate_significance():
    meaning = create_meaning_record(
        "craftsmanship",
        "Careful work mattered more than speed.",
        source=MeaningSource.REFLECTION,
        source_ids=["reflection-1"],
        strength=0.9,
        confidence=0.75,
    )

    assert meaning.theme == "craftsmanship"
    assert meaning.statement == "Careful work mattered more than speed."
    assert meaning.source == MeaningSource.REFLECTION
    assert meaning.source_ids == ["reflection-1"]
    assert meaning.strength == 0.9
    assert meaning.confidence == 0.75


def test_pressure_field_accumulates_pressure_without_applying_attention():
    meaning = create_meaning_record("duty", "This should be handled.")
    pressure = create_meaning_pressure(
        "duty",
        kind=MeaningPressureKind.URGENCY,
        weight=0.6,
        meaning_ids=[meaning.meaning_id],
        reason="unresolved obligation",
    )
    field = create_meaning_pressure_field(notes=["field only; no focus mutation"])

    assert field.add_pressure(pressure) is pressure
    assert field.pressures == [pressure]
    assert field.pressures[0].meaning_ids == [meaning.meaning_id]
    assert field.notes == ["field only; no focus mutation"]


def test_meaning_records_are_serializable():
    impression = create_impression_record("friendship", metadata={"layer": "impression"})
    myth = create_myth_record("People can return.")
    meaning = create_meaning_record("repair", source_ids=[myth.myth_id])
    pressure = create_meaning_pressure("repair", meaning_ids=[meaning.meaning_id])
    field = create_meaning_pressure_field(pressures=[pressure])

    assert impression.as_dict()["metadata"] == {"layer": "impression"}
    assert myth.as_dict()["statement"] == "People can return."
    assert meaning.as_dict()["theme"] == "repair"
    assert pressure.as_dict()["theme"] == "repair"
    assert field.as_dict()["pressures"][0]["meaning_ids"] == [meaning.meaning_id]
