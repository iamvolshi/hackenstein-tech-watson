"""Derive — deterministic labelling of chat events. Labelled DERIVED.

Scribe watches for the event layer Darren named: a chat message
arriving, a reply, an appointment mentioned, an invitation, a
commitment. PEEP only ever observes ``message`` / ``reply``. This
module reads the observed text and labels what kind of event it
looks like — by fixed word patterns, no model, no guessing, no
scoring:

- ``appointment`` — a time and a meeting are named together
  ("meet Tuesday at 3", "call on Friday at 10am").
- ``invitation`` — someone is asked to come / join / attend.
- ``commitment`` — someone says they will do something
  ("I'll send it", "I will bring the slides").

A label from here is a DERIVED reading, never a fact. The pipeline
files it as a Curator ``judgment`` entry that points at the fact
entry it read — so no reader can mistake it for something observed.
If the patterns find nothing, the answer is no label at all, not a
guess. Deterministic: same text, same labels, every run.
"""
from __future__ import annotations

import re

# A time, written the way people write it in chat.
_TIME = r"(?:\d{1,2}:\d{2}\s*(?:am|pm)?|\d{1,2}\s*(?:am|pm))"
_DAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|next week)"

_APPOINTMENT = re.compile(
    rf"\b(?:meet|meeting|call|chat|catch up|catch-up|appointment|session|"
    rf"coffee|lunch|dinner|standup|stand-up|sync|review|demo|interview)\b"
    rf".{{0,40}}?\b(?:{_DAY}|{_TIME})\b"
    rf"|\b(?:{_DAY})\b.{0,40}?\b(?:{_TIME})\b",
    re.IGNORECASE,
)

_INVITATION = re.compile(
    r"\b(?:join us|come along|come to|you(?:'re| are) invited|invit\w+ you|"
    r"would you like to (?:come|join)|want to (?:come|join)|"
    r"feel free to (?:come|join|drop (?:in|by)))\b",
    re.IGNORECASE,
)

_COMMITMENT = re.compile(
    r"\b(?:i(?:'ll| will)|we(?:'ll| will))\s+"
    r"(?:send|bring|share|finish|do|call|write|deliver|check|book|"
    r"look into|follow up|get (?:it|that|those|this) done|handle|sort (?:it|that|this) out)\b"
    r"|\bi promise\b",
    re.IGNORECASE,
)

_PATTERNS = {
    "appointment": _APPOINTMENT,
    "invitation": _INVITATION,
    "commitment": _COMMITMENT,
}

# The derived kinds, in fixed order — the day close counts these.
DERIVED_KINDS = tuple(_PATTERNS)


def derive_kinds(text: str) -> list[str]:
    """Derived event kinds for one observed message, in fixed order.

    Returns [] when nothing matches. Never invents a kind.
    """
    if not text:
        return []
    return [kind for kind, pattern in _PATTERNS.items() if pattern.search(text)]


def derive(text: str) -> dict:
    """Full derived reading: kinds + the matched phrase for each."""
    found: dict[str, str] = {}
    for kind, pattern in _PATTERNS.items():
        match = pattern.search(text or "")
        if match:
            found[kind] = match.group(0).strip()
    return {"kinds": list(found), "matches": found, "derived": True}
