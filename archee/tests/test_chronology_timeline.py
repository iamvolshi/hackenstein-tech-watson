from backend.arche.chronology.event import ChronologyEvent
from backend.arche.chronology.event_chain import ChronologyEventChain
from backend.arche.chronology.timeline import TimelineEntry
from backend.arche.chronology.timeline import build_timeline
from backend.arche.chronology.timeline import timeline_as_prompt_lines
from backend.arche.chronology.timeline import timeline_entry_from_event


def make_event(event_id: str, title: str, occurred_at: str | None = None) -> ChronologyEvent:
    return ChronologyEvent(
        event_id=event_id,
        title=title,
        summary=f"{title} happened.",
        source="timeline_test",
        occurred_at=occurred_at,
        confidence=0.8,
        tags=("chronology",),
    )


def test_timeline_entry_from_event_is_read_only_rendering():
    event = make_event("event_001", "First event", "2026-06-17T00:00:00Z")

    entry = timeline_entry_from_event(position=1, event=event)

    assert isinstance(entry, TimelineEntry)
    assert entry.position == 1
    assert entry.event_id == "event_001"
    assert entry.title == "First event"
    assert entry.summary == "First event happened."
    assert entry.occurred_at == "2026-06-17T00:00:00Z"
    assert entry.source == "timeline_test"
    assert entry.metadata == {"tags": ["chronology"], "confidence": 0.8}


def test_build_timeline_preserves_chain_order_and_positions():
    first = make_event("event_001", "First event")
    second = make_event("event_002", "Second event")
    chain = ChronologyEventChain(
        chain_id="chain_001",
        events=(first, second),
        source="timeline_test",
    )

    timeline = build_timeline(chain)

    assert [entry.position for entry in timeline] == [1, 2]
    assert [entry.event_id for entry in timeline] == ["event_001", "event_002"]
    assert [entry.title for entry in timeline] == ["First event", "Second event"]


def test_timeline_exports_dicts_and_prompt_lines():
    first = make_event("event_001", "First event")
    second = make_event("event_002", "Second event", "2026-06-17T00:00:00Z")
    chain = ChronologyEventChain(
        chain_id="chain_002",
        events=(first, second),
        source="timeline_test",
    )

    timeline = build_timeline(chain)

    assert [entry.to_dict() for entry in timeline] == [
        {
            "position": 1,
            "event_id": "event_001",
            "title": "First event",
            "summary": "First event happened.",
            "occurred_at": None,
            "source": "timeline_test",
            "metadata": {"tags": ["chronology"], "confidence": 0.8},
        },
        {
            "position": 2,
            "event_id": "event_002",
            "title": "Second event",
            "summary": "Second event happened.",
            "occurred_at": "2026-06-17T00:00:00Z",
            "source": "timeline_test",
            "metadata": {"tags": ["chronology"], "confidence": 0.8},
        },
    ]
    assert timeline_as_prompt_lines(timeline) == [
        "timeline:1|event:event_001|when:unknown_time|title:First event|summary:First event happened.",
        "timeline:2|event:event_002|when:2026-06-17T00:00:00Z|title:Second event|summary:Second event happened.",
    ]
