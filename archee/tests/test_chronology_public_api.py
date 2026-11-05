from backend.arche import chronology


def test_chronology_public_api_exports_event_chain_and_timeline_helpers():
    event = chronology.ChronologyEvent(
        event_id="event_001",
        title="Chronos migrated",
        summary="Chronology moved into ARCHE-owned primitives.",
        source="B2E",
    )
    chain = chronology.ChronologyEventChain(
        chain_id="chain_001",
        events=(event,),
        source="B2E",
    )

    timeline = chronology.build_timeline(chain)

    assert isinstance(event, chronology.ChronologyEvent)
    assert isinstance(chain, chronology.ChronologyEventChain)
    assert isinstance(timeline[0], chronology.TimelineEntry)
    assert chronology.timeline_as_prompt_lines(timeline) == [
        "timeline:1|event:event_001|when:unknown_time|title:Chronos migrated|summary:Chronology moved into ARCHE-owned primitives."
    ]


def test_chronology_public_api_exports_timeline_entry_builder():
    event = chronology.ChronologyEvent(
        event_id="event_002",
        title="Entry built",
        summary="A single event became a timeline entry.",
        source="B2E",
    )

    entry = chronology.timeline_entry_from_event(position=3, event=event)

    assert entry.position == 3
    assert entry.event_id == "event_002"
    assert entry.title == "Entry built"
