"""ChatEvent — one observed chat event, exactly as it arrived.

A ChatEvent is a fact about the outside world: a message arrived, or
a reply arrived. It carries no interpretation. The ``kind`` field is
``message`` or ``reply`` only — both are observed, not inferred:
``reply`` means the observer saw it in reply to another message
(the platform showed it as a reply), never that PEEP decided it was
one.

Fields PEEP will NOT add: no sentiment, no summary, no
appointment/invitation/commitment flag, no judgment. Those are
derived downstream (``scribe.derive``) and labelled derived there.

``when`` is an ISO-8601 timestamp. When the observer does not know
the platform's own timestamp, it stamps the moment of observation
and says so via ``when_source``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal
import uuid

ChatKind = Literal["message", "reply"]
ChatSource = Literal["whatsapp", "linkedin", "demo", "other"]

# Who observed it. "extension" = the browser observer watching a chat
# the user has open. "snitch" = the user pressed SNITCH to capture
# what they are looking at. "snapshot" = a file the user handed in
# (an official export). "demo" = the bundled demo chat page.
OBSERVERS = ("extension", "snitch", "snapshot", "demo")

# Keys a payload must never contain. PEEP takes observations, never
# instructions: anything shaped like a command is refused at the
# bridge, and re-checked here.
_CONTROL_KEYS = frozenset(
    {"action", "command", "do", "run", "execute", "send", "reply_to", "click", "type"}
)


def utcnow_iso() -> str:
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class ChatEvent:
    """One chat event, exactly as observed."""

    source: ChatSource
    endpoint: str  # the chat / conversation, e.g. a chat title or thread id
    sender: str
    text: str
    when: str = field(default_factory=utcnow_iso)
    kind: ChatKind = "message"
    observer: str = "extension"
    when_source: str = "observed"  # "observed" | "platform" | "export"
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        if self.kind not in ("message", "reply"):
            raise ValueError(f"kind must be message|reply, got {self.kind!r}")
        if self.observer not in OBSERVERS:
            raise ValueError(f"observer must be one of {OBSERVERS}, got {self.observer!r}")
        if not self.text:
            raise ValueError("text must not be empty: PEEP records what was said")
        if not self.endpoint or not self.sender:
            raise ValueError("endpoint and sender are required provenance")
        try:
            datetime.fromisoformat(self.when.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"when must be ISO-8601, got {self.when!r}") from exc

    def to_dict(self) -> dict:
        """Plain dict, exactly these fields — nothing added, nothing lost."""
        return {
            "event_id": self.event_id,
            "source": self.source,
            "endpoint": self.endpoint,
            "sender": self.sender,
            "text": self.text,
            "when": self.when,
            "kind": self.kind,
            "observer": self.observer,
            "when_source": self.when_source,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChatEvent":
        """Build from an observer payload, refusing control keys."""
        if not isinstance(data, dict):
            raise ValueError("observation must be an object")
        extra = _CONTROL_KEYS & set(data)
        if extra:
            raise ValueError(
                f"refusing observation carrying control keys: {sorted(extra)} — "
                "PEEP takes observations, never instructions"
            )
        allowed = {
            "event_id",
            "source",
            "endpoint",
            "sender",
            "text",
            "when",
            "kind",
            "observer",
            "when_source",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown observation fields: {sorted(unknown)}")
        return cls(
            event_id=data.get("event_id") or str(uuid.uuid4()),
            source=data.get("source", "other"),
            endpoint=data["endpoint"],
            sender=data["sender"],
            text=data["text"],
            when=data.get("when") or utcnow_iso(),
            kind=data.get("kind", "message"),
            observer=data.get("observer", "extension"),
            when_source=data.get("when_source", "observed"),
        )
