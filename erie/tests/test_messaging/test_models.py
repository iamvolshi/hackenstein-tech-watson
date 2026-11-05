"""Tests for messaging models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.messaging.models import (
    Message,
    MessageEnvelope,
    MessagePriority,
    MessageRecipient,
    MessageRecipientState,
    MessageState,
    MessageSummary,
    MessageThread,
)


class TestMessageState:
    def test_members(self) -> None:
        assert MessageState.DRAFT.value == "draft"
        assert MessageState.QUEUED.value == "queued"
        assert MessageState.SENT.value == "sent"
        assert MessageState.RECEIVED.value == "received"
        assert MessageState.ACKNOWLEDGED.value == "acknowledged"
        assert MessageState.CLOSED.value == "closed"
        assert MessageState.CANCELLED.value == "cancelled"
        assert len(MessageState) >= 7


class TestMessageRecipientState:
    def test_members(self) -> None:
        assert MessageRecipientState.PENDING.value == "pending"
        assert MessageRecipientState.SENT.value == "sent"
        assert MessageRecipientState.RECEIVED.value == "received"
        assert MessageRecipientState.ACKNOWLEDGED.value == "acknowledged"
        assert len(MessageRecipientState) >= 4


class TestMessagePriority:
    def test_members(self) -> None:
        assert MessagePriority.LOW.value == "low"
        assert MessagePriority.NORMAL.value == "normal"
        assert MessagePriority.HIGH.value == "high"
        assert MessagePriority.URGENT.value == "urgent"
        assert len(MessagePriority) >= 4


class TestMessageRecipient:
    def test_construct(self) -> None:
        recipient = MessageRecipient("specialist_2")
        assert recipient.delivery_state == MessageRecipientState.PENDING

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="recipient_id is required"):
            MessageRecipient("")

    def test_rejects_invalid_delivery_state(self) -> None:
        with pytest.raises(ValueError, match="delivery_state"):
            MessageRecipient("specialist_2", delivery_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        recipient = MessageRecipient("specialist_2")
        with pytest.raises(AttributeError):
            recipient.delivery_state = MessageRecipientState.SENT  # type: ignore[misc]


class TestMessageEnvelope:
    def test_construct(self) -> None:
        envelope = MessageEnvelope(
            envelope_id="envelope_abc",
            sender_id="agent_1",
            recipient_ids=("specialist_2",),
            thread_id="thread_abc",
            priority=MessagePriority.HIGH,
            reply_to=None,
        )
        assert envelope.priority == MessagePriority.HIGH

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(ValueError, match="envelope_id is required"):
            MessageEnvelope(envelope_id="", sender_id="agent_1")

    def test_rejects_empty_sender(self) -> None:
        with pytest.raises(ValueError, match="sender_id is required"):
            MessageEnvelope(envelope_id="env_1", sender_id="")

    def test_rejects_invalid_priority(self) -> None:
        with pytest.raises(ValueError, match="priority"):
            MessageEnvelope(
                envelope_id="env_1",
                sender_id="agent_1",
                priority="bogus",  # type: ignore[arg-type]
            )

    def test_rejects_empty_reply_to(self) -> None:
        with pytest.raises(ValueError, match="reply_to"):
            MessageEnvelope(
                envelope_id="env_1",
                sender_id="agent_1",
                reply_to="",
            )

    def test_frozen(self) -> None:
        envelope = MessageEnvelope(envelope_id="env_1", sender_id="agent_1")
        with pytest.raises(AttributeError):
            envelope.priority = MessagePriority.URGENT  # type: ignore[misc]


class TestMessageThread:
    def test_construct_root(self) -> None:
        thread = MessageThread(
            thread_id="thread_abc",
            root_message="message_1",
            reply_chain=("message_1",),
        )
        assert thread.parent_message is None
        assert thread.reply_chain == ("message_1",)

    def test_construct_reply(self) -> None:
        thread = MessageThread(
            thread_id="thread_abc",
            root_message="message_1",
            parent_message="message_1",
            reply_chain=("message_1", "message_2"),
        )
        assert thread.parent_message == "message_1"

    def test_rejects_empty_thread_id(self) -> None:
        with pytest.raises(ValueError, match="thread_id is required"):
            MessageThread(thread_id="", root_message="message_1", reply_chain=("message_1",))

    def test_rejects_empty_root(self) -> None:
        with pytest.raises(ValueError, match="root_message is required"):
            MessageThread(thread_id="thread_1", root_message="", reply_chain=("message_1",))

    def test_rejects_empty_reply_chain(self) -> None:
        with pytest.raises(ValueError, match="must not be empty"):
            MessageThread(thread_id="thread_1", root_message="message_1", reply_chain=())

    def test_rejects_root_not_first(self) -> None:
        with pytest.raises(ValueError, match="first entry"):
            MessageThread(
                thread_id="thread_1",
                root_message="message_1",
                reply_chain=("message_2", "message_1"),
            )

    def test_frozen(self) -> None:
        thread = MessageThread(
            thread_id="thread_1",
            root_message="message_1",
            reply_chain=("message_1",),
        )
        with pytest.raises(AttributeError):
            thread.reply_chain = ("message_1", "message_2")  # type: ignore[misc]


class TestMessageSummary:
    def test_defaults(self) -> None:
        summary = MessageSummary()
        assert summary.recipient_count == 0
        assert summary.thread_depth == 1
        assert summary.current_state == MessageState.DRAFT

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            MessageSummary(recipient_count=-1)

    def test_rejects_non_positive_depth(self) -> None:
        with pytest.raises(ValueError, match="must be positive"):
            MessageSummary(thread_depth=0)

    def test_rejects_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="current_state"):
            MessageSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_frozen(self) -> None:
        summary = MessageSummary()
        with pytest.raises(AttributeError):
            summary.recipient_count = 2  # type: ignore[misc]


class TestMessage:
    def test_construct(self) -> None:
        message = Message(
            message_id="message_abc",
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
        )
        assert message.state == MessageState.DRAFT
        assert message.recipients == ()

    def test_str(self) -> None:
        message = Message(
            message_id="message_abc",
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
        )
        assert str(message) == "message_abc"

    def test_frozen(self) -> None:
        message = Message(
            message_id="message_abc",
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
        )
        with pytest.raises(AttributeError):
            message.state = MessageState.CLOSED  # type: ignore[misc]
