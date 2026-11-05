"""PEEP sees without interpreting.

The test that matters: what goes into PEEP comes back out
byte-for-byte identical, with nothing added — no derived kind, no
score, no summary, no judgment. And PEEP takes observations only:
anything shaped like an instruction is refused.
"""
import pytest

from peep import ChatEvent, PeepStore
from peep.bridge import Bridge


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
