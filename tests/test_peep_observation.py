"""PEEP sees without interpreting — now on the real PEEP engine.

What goes into PEEP comes back out byte-for-byte identical, with
nothing added — no derived kind, no score, no summary, no judgment.
And PEEP takes observations only: anything shaped like an
instruction is refused.

These tests run against ``scribe.peep_adapter``: the ChatEvent /
PeepStore / Bridge interface the pipeline uses, implemented on top
of the real vendored PEEP (``peep/``, CenturionOversight/peep
``6232ee4d``) — a chat observation mapped onto a real ``PeepEvent``
and persisted through real PEEP's ``EventStore``.
"""
import pytest

from scribe.peep_adapter import (
    CHAT_MESSAGE,
    CHAT_REPLY,
    Bridge,
    ChatEvent,
    EventStore,
    PeepStore,
    from_peep_event,
    to_peep_event,
)


def _event(**over):
    data = {
        "source": "demo",
        "endpoint": "Harbour Café — chat with Theo",
        "sender": "Mara",
        "text": "Meet Tuesday at 3 at the Harbour Café?",
        "when": "2026-11-05T14:03:00Z",
        "kind": "message",
        "observer": "extension",
    }
    data.update(over)
    return ChatEvent.from_dict(data)


def test_observation_is_stored_verbatim(tmp_path):
    store = PeepStore(tmp_path / "peep.sqlite3")
    event = _event()
    store.append(event)
    (back,) = store.read_all()
    assert back.text == "Meet Tuesday at 3 at the Harbour Café?"
    assert back.sender == "Mara"
    assert back.endpoint == "Harbour Café — chat with Theo"
    assert back.when == "2026-11-05T14:03:00Z"
    assert back.kind == "message"  # observed, not inferred
    # PEEP adds no interpretation: the stored record has exactly
    # the observer's fields, and no derived field exists anywhere.
    assert back.to_dict() == event.to_dict()
    store.close()


def test_observation_adds_no_derived_kind(tmp_path):
    """Even a text screaming 'appointment' is stored as a message.

    Appointment / invitation / commitment are derived downstream
    (scribe.derive) and labelled derived there. PEEP itself never
    writes them.
    """
    store = PeepStore(tmp_path / "peep.sqlite3")
    store.append(_event(text="I'll bring the slides and meet Tuesday at 3"))
    (back,) = store.read_all()
    assert back.kind == "message"
    assert "appointment" not in back.to_dict()
    assert "commitment" not in back.to_dict()
    store.close()


def test_repeat_delivery_is_stored_once(tmp_path):
    store = PeepStore(tmp_path / "peep.sqlite3")
    event = _event()
    store.append(event)
    store.append(event)
    assert store.count() == 1
    store.close()


def test_control_payload_is_refused():
    with pytest.raises(ValueError, match="control keys"):
        ChatEvent.from_dict({
            "source": "demo", "endpoint": "x", "sender": "y",
            "text": "hello", "action": "send",
        })
    with pytest.raises(ValueError, match="control keys"):
        ChatEvent.from_dict({
            "source": "demo", "endpoint": "x", "sender": "y",
            "text": "hello", "command": "click the button",
        })


def test_unknown_fields_are_refused():
    with pytest.raises(ValueError, match="unknown observation fields"):
        ChatEvent.from_dict({
            "source": "demo", "endpoint": "x", "sender": "y",
            "text": "hello", "score": 0.9,
        })


def test_bridge_fans_out_but_stores_nothing(tmp_path):
    seen = []
    bridge = Bridge(on_event=seen.append)
    event = bridge.receive({
        "source": "demo", "endpoint": "x", "sender": "y", "text": "hi",
    })
    assert seen == [event]
    assert event.text == "hi"
    with pytest.raises(ValueError):
        bridge.receive({"source": "demo", "endpoint": "x", "sender": "y",
                        "text": "hi", "run": "rm -rf /"})


def test_bridge_rejects_empty_text():
    bridge = Bridge()
    with pytest.raises(ValueError, match="must not be empty"):
        bridge.receive({"source": "demo", "endpoint": "x", "sender": "y", "text": ""})


# --- the real engine underneath --------------------------------------

def test_chat_event_round_trips_through_real_peep_event():
    """The adapter mapping: ChatEvent -> real PeepEvent -> ChatEvent."""
    event = _event()
    peep_event = to_peep_event(event, sequence=0)
    assert peep_event.event_type == CHAT_MESSAGE
    assert peep_event.source_type == "chat"
    assert peep_event.source_id == "Harbour Café — chat with Theo"
    assert peep_event.session_id == "Harbour Café — chat with Theo"
    assert peep_event.sequence == 0
    assert peep_event.schema_version == 1
    assert peep_event.event_id == event.event_id
    # The payload is the observation verbatim — including the
    # original `when` string, so the round-trip is byte-identical.
    assert peep_event.payload == {
        "source": "demo",
        "sender": "Mara",
        "text": "Meet Tuesday at 3 at the Harbour Café?",
        "kind": "message",
        "observer": "extension",
        "when_source": "observed",
        "capture": "dom",
        "when": "2026-11-05T14:03:00Z",
    }
    assert peep_event.occurred_at.isoformat() == "2026-11-05T14:03:00+00:00"
    assert from_peep_event(peep_event).to_dict() == event.to_dict()


def test_reply_maps_to_chat_reply_type():
    event = _event(kind="reply")
    assert to_peep_event(event, sequence=3).event_type == CHAT_REPLY
    assert from_peep_event(to_peep_event(event, sequence=3)).kind == "reply"


def test_store_is_real_peep_event_store(tmp_path):
    """The rows land in real PEEP's EventStore table, readable as such."""
    path = tmp_path / "peep.sqlite3"
    store = PeepStore(path)
    store.append(_event())
    store.append(_event(endpoint="Another chat", sender="Theo", text="ok"))
    store.close()

    real = EventStore(path)
    assert real.event_count() == 2
    (first, second) = real.read_all()
    assert first.event_type == CHAT_MESSAGE
    assert first.source_type == "chat"
    assert first.payload["text"] == "Meet Tuesday at 3 at the Harbour Café?"
    # A conversation is a session in the real model.
    assert [e.event_id for e in real.read_session("Another chat")] == [second.event_id]
    assert real.query_events(event_type=CHAT_MESSAGE)[0].event_id == first.event_id
    real.close()


def test_restart_survival(tmp_path):
    """Append, close, reopen: the events are still there, once each,
    and the per-conversation sequence resumes where it left off."""
    path = tmp_path / "peep.sqlite3"
    store = PeepStore(path)
    event = _event()
    second = _event(sender="Theo", text="See you then.")
    store.append(event)
    store.append(second)
    store.close()

    store2 = PeepStore(path)
    assert store2.count() == 2
    assert [e.to_dict() for e in store2.read_all()] == [
        event.to_dict(),
        second.to_dict(),
    ]
    # A repeat delivery after restart is still stored once.
    store2.append(event)
    assert store2.count() == 2
    # Sequence resumes: the third event in this conversation is 2.
    third = _event(sender="Mara", text="Bring the slides.")
    store2.append(third)
    store2.close()

    real = EventStore(path)
    seqs = [e.sequence for e in real.read_session("Harbour Café — chat with Theo")]
    assert seqs == [0, 1, 2]
    real.close()


def test_bridge_http_round_trip(tmp_path):
    """The adapter bridge serves /observe on loopback, like before."""
    import json
    import threading
    import urllib.request

    seen = []
    bridge = Bridge(on_event=seen.append)
    server = bridge.serve(port=18766)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:18766/observe",
            data=json.dumps({
                "source": "demo", "endpoint": "Harbour Café",
                "sender": "Theo", "text": "See you Tuesday.",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 202
            body = json.loads(resp.read())
        assert body["accepted"] is True
        assert len(seen) == 1
        assert seen[0].text == "See you Tuesday."
        # A control payload over HTTP is refused with a 400.
        bad = urllib.request.Request(
            "http://127.0.0.1:18766/observe",
            data=json.dumps({
                "source": "demo", "endpoint": "x", "sender": "y",
                "text": "hi", "run": "rm -rf /",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad, timeout=5)
        assert exc.value.code == 400
    finally:
        server.shutdown()
