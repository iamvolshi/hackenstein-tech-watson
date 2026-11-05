"""Messaging-domain contracts.

Defines runtime interfaces only — what the Messaging layer requires of any
registry/storage backend. No implementations.

Messages consume the Runtime. They model communication only — they never
deliver messages, never invoke agents, never perform networking, and never
orchestrate work.
"""

from __future__ import annotations

from abc import abstractmethod
from typing import Protocol, runtime_checkable

from erie.messaging.models import (
    Message,
    MessageEnvelope,
    MessageIdentity,
    MessageRecipient,
    MessageSummary,
)

__all__ = [
    "MessageRepository",
    "MessageRegistry",
    "MessageValidator",
    "MessageIdentityProvider",
    "create_message_between",
    "get_message",
    "upsert_message",
    "is_message_id",
    "canonical_message_id",
    "MessageIdentity",
]


def is_message_id(mid: str | None) -> bool:
    """True if ``mid`` looks like a message id (``message_`` prefix)."""
    return bool(mid) and isinstance(mid, str) and mid.startswith("message_")


def canonical_message_id(
    sender_id: str,
    subject: str,
    parent_message_id: str | None = None,
    *,
    schema_version: int = 1,
) -> str:
    from erie.messaging.identity import canonical_message_id as _cid

    return _cid(
        sender_id,
        subject,
        parent_message_id,
        schema_version=schema_version,
    )


def create_message_between(
    registry: "MessageRegistry",
    sender_id: str,
    recipient_ids: tuple[str, ...],
    subject: str,
    payload_reference: str,
) -> Message:
    """Create a deterministic message from a sender to the recipients."""
    recipients = tuple(
        MessageRecipient(recipient_id=rid) for rid in recipient_ids
    )
    return registry.create_message(sender_id, subject, payload_reference, recipients)


def get_message(
    repo: "MessageRepository", message_id: str
) -> Message | None:
    """Fetch a message by its deterministic ``message_`` id."""
    if not is_message_id(message_id):
        from erie.messaging.exceptions import MessagingIdentityError

        raise MessagingIdentityError(
            f"{message_id!r} is not a valid canonical message id."
        )
    return repo.get_message(message_id)


def upsert_message(
    repo: "MessageRepository", message: Message
) -> Message:
    """Upsert a message (idempotent by deterministic canonical id)."""
    return repo.upsert_message(message)


@runtime_checkable
class MessageRegistry(Protocol):
    """Registry contract for the ERIE messaging layer.

    Implementations must be deterministic: identical inputs must produce
    identical Messages (same message_id and derived summary).
    """

    @abstractmethod
    def create_message(
        self,
        sender_id: str,
        subject: str,
        payload_reference: str,
        recipients: tuple[MessageRecipient, ...],
    ) -> Message:
        """Create a deterministic message."""

    @abstractmethod
    def add_recipient(
        self, message: Message, recipient: MessageRecipient
    ) -> Message:
        """Return a new message with a recipient added."""

    @abstractmethod
    def acknowledge(self, message: Message, recipient_id: str) -> Message:
        """Return a new message with one recipient acknowledged."""

    @abstractmethod
    def reply(
        self,
        parent_message: Message,
        sender_id: str,
        payload_reference: str,
    ) -> Message:
        """Return a new message replying to ``parent_message``."""

    @abstractmethod
    def close(self, message: Message) -> Message:
        """Return a new message closed."""

    @abstractmethod
    def derive_summary(self, message: Message) -> MessageSummary:
        """Derive the immutable message summary."""


@runtime_checkable
class MessageRepository(Protocol):
    """Storage contract the Messaging layer requires of any backend.

    All reads are by deterministic message id.
    """

    @abstractmethod
    def get_message(self, message_id: str) -> Message | None:
        """Return the message with ``message_`` id, or None."""

    @abstractmethod
    def upsert_message(self, message: Message) -> Message:
        """Insert or replace ``message`` (idempotent by message id)."""

    @abstractmethod
    def list_messages(self) -> tuple[Message, ...]:
        """Return all registered messages."""


@runtime_checkable
class MessageValidator(Protocol):
    """Validation contract for messaging objects."""

    @abstractmethod
    def validate_message(self, message: Message) -> bool:
        """Return True if the message passes validation."""

    @abstractmethod
    def validate_envelope(self, envelope: MessageEnvelope) -> bool:
        """Return True if the envelope is valid."""


@runtime_checkable
class MessageIdentityProvider(Protocol):
    """Deterministic, storage-agnostic identity for messages."""

    @abstractmethod
    def canonical_message_id(
        self,
        sender_id: str,
        subject: str,
        parent_message_id: str | None = None,
        *,
        schema_version: int = 1,
    ) -> str:
        """Return the deterministic message id from sender + subject (+ parent)."""
