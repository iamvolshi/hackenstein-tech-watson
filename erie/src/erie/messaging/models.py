"""Messaging-domain models.

The Messaging Domain models semantic communication between runtime
participants. A Message answers one question:

  How do runtime participants exchange semantic information?

Messaging represents communication. It never performs communication, never
transports data, and never invokes agents — it models messages only. Messages
own references only and never copy engine objects.

Messages reference the runtime and engine domains (runtime, agent, specialist,
delegation, session, context) but own none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
States are descriptive only — they never perform work. Terminal states are
never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class MessageState(StrEnum):
    """Descriptive semantic lifecycle of a message.

    State is descriptive only — no transport ever occurs. Terminal states are
    never regressed.
    """

    DRAFT = "draft"
    QUEUED = "queued"
    SENT = "sent"
    RECEIVED = "received"
    ACKNOWLEDGED = "acknowledged"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class MessageRecipientState(StrEnum):
    """Independent delivery state of one recipient.

    Each recipient has its own delivery state, separate from the message state.
    """

    PENDING = "pending"
    SENT = "sent"
    RECEIVED = "received"
    ACKNOWLEDGED = "acknowledged"


class MessagePriority(StrEnum):
    """Semantic delivery priority of a message.

    Priority is metadata only — it never schedules or transports anything.
    """

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


@dataclass(frozen=True)
class MessageRecipient:
    """One intended recipient of a message.

    Recipients reference an Agent or Specialist. Each recipient carries an
    independent delivery state.
    """

    recipient_id: str
    delivery_state: MessageRecipientState = MessageRecipientState.PENDING
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.recipient_id or not str(self.recipient_id).strip():
            raise ValueError("MessageRecipient.recipient_id is required.")
        if not isinstance(self.delivery_state, MessageRecipientState):
            raise ValueError(
                f"MessageRecipient.delivery_state is invalid: {self.delivery_state!r}."
            )


@dataclass(frozen=True)
class MessageEnvelope:
    """Delivery metadata for one message.

    Metadata is semantic only — no transport information and no network
    information ever appear here.
    """

    envelope_id: str
    sender_id: str
    recipient_ids: tuple[str, ...] = ()
    thread_id: str = ""
    priority: MessagePriority = MessagePriority.NORMAL
    reply_to: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.envelope_id or not str(self.envelope_id).strip():
            raise ValueError("MessageEnvelope.envelope_id is required.")
        if not self.sender_id or not str(self.sender_id).strip():
            raise ValueError("MessageEnvelope.sender_id is required.")
        if not isinstance(self.priority, MessagePriority):
            raise ValueError(
                f"MessageEnvelope.priority is invalid: {self.priority!r}."
            )
        if any(not str(rid).strip() for rid in self.recipient_ids):
            raise ValueError(
                "MessageEnvelope.recipient_ids must contain only non-empty ids."
            )
        if self.reply_to is not None and not str(self.reply_to).strip():
            raise ValueError(
                "MessageEnvelope.reply_to must be non-empty when provided."
            )


@dataclass(frozen=True)
class MessageThread:
    """Immutable semantic conversation lineage.

    Records the root message, the immediate parent message, and the ordered
    reply chain. A thread never reorders history — it only appends.
    """

    thread_id: str
    root_message: str
    parent_message: str | None = None
    reply_chain: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.thread_id or not str(self.thread_id).strip():
            raise ValueError("MessageThread.thread_id is required.")
        if not self.root_message or not str(self.root_message).strip():
            raise ValueError("MessageThread.root_message is required.")
        if self.parent_message is not None and not str(self.parent_message).strip():
            raise ValueError(
                "MessageThread.parent_message must be non-empty when provided."
            )
        if not self.reply_chain:
            raise ValueError("MessageThread.reply_chain must not be empty.")
        if self.root_message != self.reply_chain[0]:
            raise ValueError(
                "MessageThread.root_message must be the first entry in reply_chain."
            )


@dataclass(frozen=True)
class MessageSummary:
    """Immutable, derived summary of a message.

    Contains only derived message information.
    """

    message_id: str = ""
    sender_id: str = ""
    recipient_count: int = 0
    acknowledgment_count: int = 0
    thread_depth: int = 1
    current_state: MessageState = MessageState.DRAFT
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.current_state, MessageState):
            raise ValueError(
                f"MessageSummary.current_state is invalid: {self.current_state!r}."
            )
        for name in ("recipient_count", "acknowledgment_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"MessageSummary.{name} must be non-negative, got {val}."
                )
        if self.thread_depth < 1:
            raise ValueError(
                f"MessageSummary.thread_depth must be positive, got {self.thread_depth}."
            )


@dataclass(frozen=True)
class MessageIdentity:
    """The deterministic identity bundle for a message.

    ``message_id`` is derived from the sender id + subject + schema version
    (and, for replies, the parent message id). Never a UUID, timestamp, runtime
    state, or randomness.
    """

    message_id: str
    sender_id: str
    subject: str
    parent_message_id: str | None = None
    schema_version: int = 1


@dataclass(frozen=True)
class Message:
    """A complete, immutable representation of one semantic communication.

    Contains the sender reference, recipients, subject, semantic payload
    reference, state, and delivery envelope. A Message owns references only —
    it never copies engine objects and never performs communication.
    """

    message_id: str
    sender_id: str
    recipients: tuple[MessageRecipient, ...] = ()
    subject: str = ""
    payload_reference: str = ""
    state: MessageState = MessageState.DRAFT
    envelope: MessageEnvelope | None = None
    thread: MessageThread | None = None
    summary: MessageSummary = field(default_factory=MessageSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.message_id


__all__ = [
    "Message",
    "MessageEnvelope",
    "MessageIdentity",
    "MessagePriority",
    "MessageRecipient",
    "MessageRecipientState",
    "MessageState",
    "MessageSummary",
    "MessageThread",
]
