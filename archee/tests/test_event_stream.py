from backend.arche.event_stream import (
    StreamEventKind,
    create_event_stream,
    create_stream_event,
)


def test_event_stream_appends_ordered_events():
    stream = create_event_stream(metadata={"owner": "archive"})

    first = stream.append(
        StreamEventKind.OUTCOME,
        "tool call completed",
        source="execution",
        payload={"ok": True},
    )
    second = stream.append(
        StreamEventKind.LESSON,
        "verification beat trust",
        source="reflection",
    )

    assert stream.metadata == {"owner": "archive"}
    assert first.sequence == 1
    assert second.sequence == 2
    assert stream.events == [first, second]


def test_event_stream_cursor_replays_after_position():
    stream = create_event_stream()
    stream.append(StreamEventKind.OUTCOME, "first")
    cursor = stream.cursor()
    second = stream.append(StreamEventKind.OBSERVATION, "second")

    replayed = stream.replay(cursor=cursor)

    assert replayed == [second]


def test_event_stream_replay_filters_by_kind_source_and_limit():
    stream = create_event_stream()
    stream.append(StreamEventKind.OUTCOME, "outcome", source="execution")
    reflection = stream.append(StreamEventKind.REFLECTION, "reflection", source="reflection")
    lesson = stream.append(StreamEventKind.LESSON, "lesson", source="reflection")

    replayed = stream.replay(source="reflection", limit=1)
    reflected = stream.replay(kind=StreamEventKind.REFLECTION)

    assert replayed == [reflection]
    assert reflected == [reflection]
    assert lesson.sequence == 3


def test_event_stream_records_are_serializable():
    stream = create_event_stream()
    event = stream.append(
        StreamEventKind.MEANING_UPDATE,
        "meaning pressure changed",
        payload={"pressure": 0.4},
        metadata={"lane": "myths"},
    )
    cursor = stream.cursor(metadata={"consumer": "trainer"})

    assert stream.as_dict()["event_count"] == 1
    assert event.as_dict()["payload"] == {"pressure": 0.4}
    assert cursor.as_dict()["metadata"] == {"consumer": "trainer"}
    assert stream.get_events()[0]["metadata"] == {"lane": "myths"}


def test_create_stream_event_does_not_append_to_stream():
    stream = create_event_stream()
    event = create_stream_event(StreamEventKind.CUSTOM, "external", sequence=99)

    assert event.sequence == 99
    assert stream.events == []
