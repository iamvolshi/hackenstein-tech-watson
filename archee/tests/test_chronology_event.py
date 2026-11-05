from backend.arche.chronology.event import ChronologyEvent


def test_chronology_event_is_inert_record():
    event = ChronologyEvent(
        event_id="event_001",
        title="Chronos emerged",
        summary="Chronology moved from memory toward events.",
        source="brunel_migration",
        occurred_at="2026-06-17T00:00:00Z",
        confidence=0.9,
        tags=("chronos", "migration"),
        metadata={"origin": "B2B"},
    )

    assert event.event_id == "event_001"
    assert event.title == "Chronos emerged"
    assert event.summary == "Chronology moved from memory toward events."
    assert event.source == "brunel_migration"
    assert event.occurred_at == "2026-06-17T00:00:00Z"
    assert event.confidence == 0.9
    assert event.tags == ("chronos", "migration")
    assert event.metadata == {"origin": "B2B"}


def test_chronology_event_exports_plain_dict_and_prompt_line():
    event = ChronologyEvent(
        event_id="event_002",
        title="Continuity externalized",
        summary="The model owns wording while ARCHE owns continuity.",
        source="brunel_handoff",
    )

    assert event.to_dict() == {
        "event_id": "event_002",
        "title": "Continuity externalized",
        "summary": "The model owns wording while ARCHE owns continuity.",
        "source": "brunel_handoff",
        "occurred_at": None,
        "confidence": 1.0,
        "tags": [],
        "metadata": {},
    }
    assert event.as_prompt_line() == (
        "event:event_002|when:unknown_time|title:Continuity externalized|"
        "summary:The model owns wording while ARCHE owns continuity."
    )
