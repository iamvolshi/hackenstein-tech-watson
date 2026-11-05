"""PEEP — PEEP sees. The observation engine.

PEEP is observation ONLY. It records exactly what arrived — the exact
text, sender, channel, and time — and adds no interpretation, no
judgment, no reply, and no control. Anything that looks like an
interpretation (an appointment mentioned, a commitment made) is NOT
decided here; it is derived downstream by ``scribe.derive`` and
labelled derived when it is filed. If PEEP ever adds a field, that
field came from the observer, not from PEEP thinking.

There is no original PEEP codebase to copy: ``iamvolshi/PEEP`` and
``ArchePersona/peep`` are both empty / do not exist (checked
2026-11-05). This is the first real implementation, built in Scribe,
in the shape the project always described: a local SQLite append-only
EventStore, a localhost bridge the browser extension talks to, and
nothing else.
"""

from .events import OBSERVERS, ChatEvent, ChatKind, ChatSource
from .store import PeepStore

__all__ = [
    "OBSERVERS",
    "ChatEvent",
    "ChatKind",
    "ChatSource",
    "PeepStore",
]
