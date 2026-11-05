"""Derive — deterministic labelling, and nothing when nothing matches."""
from scribe.derive import derive, derive_kinds


def test_appointment_needs_time_and_meeting():
    assert derive_kinds("Meet Tuesday at 3 at the Harbour Café?") == ["appointment"]
    assert derive_kinds("Let's have a call on Friday at 10am") == ["appointment"]
    # Asking about an existing plan still names the appointment.
    assert derive_kinds("Hi Theo — are we still on for coffee tomorrow?") == ["appointment"]
    # A day with no meeting, or a meeting with no time, is not one.
    assert derive_kinds("Tuesday was lovely") == []
    assert derive_kinds("Let's meet soon") == []


def test_invitation():
    assert derive_kinds("Would you like to join us for the Saturday walk?") == ["invitation"]
    assert derive_kinds("You're invited to the reading group") == ["invitation"]


def test_commitment():
    assert derive_kinds("I'll bring the slides for the reading group.") == ["commitment"]
    assert derive_kinds("I will send it tonight") == ["commitment"]
    assert derive_kinds("I promise I'll call") == ["commitment"]


def test_plain_chat_gets_no_label():
    assert derive_kinds("Lovely, count me in. See you Tuesday.") == []
    assert derive_kinds("") == []


def test_derive_is_deterministic_and_labelled():
    reading = derive("Meet Tuesday at 3 — I'll bring the slides.")
    assert reading["kinds"] == ["appointment", "commitment"]
    assert reading["derived"] is True
    assert derive("Meet Tuesday at 3 — I'll bring the slides.") == reading
