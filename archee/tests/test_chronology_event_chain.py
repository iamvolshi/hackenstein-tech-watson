import pytest

from backend.arche.chronology.event import ChronologyEvent
from backend.arche.chronology.event_chain import ChronologyEventChain


def make_event(event_id: str, title: str) -> ChronologyEvent:
    return ChronologyEvent(
        event_id=event_id,
        title=title,
        summary=f"{title} happened.",
        source="test",
    )


def test_chronology_event_chain_preserves_event_order():
    first = make_event("event_001", "First event")
    second = make_event("event_002", "Second event")

    chain = ChronologyEventChain(
        chain_id="chain_001",
        events=(first, second),
        source="chronology_test",
        metadata={"origin": "B2C"},
    )

    assert chain.event_ids() == ["event_001", "event_002"]
    assert chain.as_prompt_lines() == [
        "event:event_001|when:unknown_time|title:First event|summary:First event happened.",
        "event:event_002|when:unknown_time|title:Second event|summary:Second event happened.",
    ]


def test_chronology_event_chain_exports_plain_dict():
    event = make_event("event_003", "Timeline seed")
    chain = ChronologyEventChain(
        chain_id="chain_002",
        events=(event,),
        source="chronology_test",
    )

    assert chain.to_dict() == {
        "chain_id": "chain_002",
        "event_ids": ["event_003"],
        "events": [
            {
                "event_id": "event_003",
                "title": "Timeline seed",
                "summary": "Timeline seed happened.",
                "source": "test",
                "occurred_at": None,
                "confidence": 1.0,
                "tags": [],
                "metadata": {},
            }
        ],
        "source": "chronology_test",
        "metadata": {},
    }


def test_chronology_event_chain_requires_identity_source_and_events():
    event = make_event("event_004", "Guarded event")

    with pytest.raises(ValueError, match="chain_id is required"):
        ChronologyEventChain(chain_id="", events=(event,), source="test")

    with pytest.raises(ValueError, match="source is required"):
        ChronologyEventChain(chain_id="chain", events=(event,), source="")

    with pytest.raises(ValueError, match="events are required"):
        ChronologyEventChain(chain_id="chain", events=(), source="test")
