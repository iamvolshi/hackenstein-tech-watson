"""Tests for messaging validation — invariants."""

from __future__ import annotations

import pytest

from erie.messaging import create_message
from erie.messaging.identity import (
    canonical_envelope_id,
    canonical_message_id,
    canonical_thread_id,
)
from erie.messaging.models import (
    Message,
    MessageEnvelope,
    MessageIdentity,
    MessageRecipient,
    MessageState,
    MessageSummary,
    MessageThread,
)
from erie.messaging.validation import (
    ValidationIssue,
    ValidationResult,
    validate_message,
    validate_message_envelope,
    validate_message_identity,
    validate_message_recipient,
    validate_message_summary,
    validate_message_thread,
)


def _root_thread(message_id: str) -> MessageThread:
    return MessageThread(
        thread_id=canonical_thread_id(message_id),
        root_message=message_id,
        parent_message=None,
        reply_chain=(message_id,),
    )


def _envelope(message_id: str) -> MessageEnvelope:
    return MessageEnvelope(
        envelope_id=canonical_envelope_id(message_id),
        sender_id="agent_1",
        thread_id=canonical_thread_id(message_id),
        reply_to=None,
    )


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = MessageIdentity(
            message_id=canonical_message_id("agent_1", "Reassessment"),
            sender_id="agent_1",
            subject="Reassessment",
        )
        assert validate_message_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_message_identity(None).valid

    def test_wrong_message_id(self) -> None:
        identity = MessageIdentity(
            message_id="message_wrong",
            sender_id="agent_1",
            subject="Reassessment",
        )
        result = validate_message_identity(identity)
        assert not result.valid
        assert any(i.code == "message_id_mismatch" for i in result.issues)

    def test_invalid_sender(self) -> None:
        identity = MessageIdentity(
            message_id=canonical_message_id("objective_1", "Reassessment"),
            sender_id="objective_1",
            subject="Reassessment",
        )
        result = validate_message_identity(identity)
        assert not result.valid
        assert any(i.code == "invalid_sender" for i in result.issues)


class TestValidateRecipient:
    def test_valid(self) -> None:
        assert validate_message_recipient(MessageRecipient("specialist_2")).valid

    def test_null(self) -> None:
        assert not validate_message_recipient(None).valid

    def test_invalid_recipient(self) -> None:
        result = validate_message_recipient(MessageRecipient("objective_1"))
        assert not result.valid
        assert any(i.code == "invalid_recipient" for i in result.issues)


class TestValidateEnvelope:
    def test_valid(self) -> None:
        assert validate_message_envelope(_envelope("message_1")).valid

    def test_null(self) -> None:
        assert not validate_message_envelope(None).valid

    def test_duplicate_recipients(self) -> None:
        envelope = MessageEnvelope(
            envelope_id="envelope_1",
            sender_id="agent_1",
            recipient_ids=("specialist_2", "specialist_2"),
        )
        result = validate_message_envelope(envelope)
        assert not result.valid
        assert any(i.code == "duplicate_recipient" for i in result.issues)

    def test_invalid_reply_to(self) -> None:
        envelope = MessageEnvelope(
            envelope_id="envelope_1",
            sender_id="agent_1",
            reply_to="objective_1",
        )
        result = validate_message_envelope(envelope)
        assert not result.valid
        assert any(i.code == "invalid_reply_to" for i in result.issues)


class TestValidateThread:
    def test_valid_root(self) -> None:
        assert validate_message_thread(_root_thread("message_1")).valid

    def test_valid_reply(self) -> None:
        thread = MessageThread(
            thread_id=canonical_thread_id("message_1"),
            root_message="message_1",
            parent_message="message_1",
            reply_chain=("message_1", "message_2"),
        )
        assert validate_message_thread(thread).valid

    def test_null(self) -> None:
        assert not validate_message_thread(None).valid

    def test_duplicate_message_in_chain(self) -> None:
        thread = MessageThread(
            thread_id=canonical_thread_id("message_1"),
            root_message="message_1",
            reply_chain=("message_1", "message_1"),
        )
        result = validate_message_thread(thread)
        assert not result.valid
        assert any(i.code == "duplicate_message_in_chain" for i in result.issues)

    def test_root_in_history(self) -> None:
        thread = MessageThread(
            thread_id=canonical_thread_id("message_1"),
            root_message="message_1",
            parent_message="message_1",
            reply_chain=("message_1", "message_2", "message_1"),
        )
        result = validate_message_thread(thread)
        assert not result.valid
        assert any(i.code == "root_in_history" for i in result.issues)

    def test_parent_not_resolved(self) -> None:
        thread = MessageThread(
            thread_id=canonical_thread_id("message_1"),
            root_message="message_1",
            parent_message="message_9",
            reply_chain=("message_1",),
        )
        result = validate_message_thread(thread)
        assert not result.valid
        assert any(i.code == "parent_not_resolved" for i in result.issues)

    def test_thread_id_mismatch(self) -> None:
        thread = MessageThread(
            thread_id="thread_wrong",
            root_message="message_1",
            reply_chain=("message_1",),
        )
        result = validate_message_thread(thread)
        assert not result.valid
        assert any(i.code == "thread_id_mismatch" for i in result.issues)


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = MessageSummary(
            message_id="message_1",
            recipient_count=2,
            acknowledgment_count=1,
            thread_depth=3,
            current_state=MessageState.SENT,
        )
        assert validate_message_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            MessageSummary(acknowledgment_count=-1)


class TestValidateMessage:
    def test_valid_created(self) -> None:
        message = create_message("agent_1", "Reassessment", "objective_1")
        assert validate_message(message).valid

    def test_null(self) -> None:
        assert not validate_message(None).valid

    def test_mismatched_message_id(self) -> None:
        message = Message(
            message_id="message_wrong",
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            envelope=_envelope("message_wrong"),
            thread=_root_thread("message_wrong"),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "message_id_mismatch" for i in result.issues)

    def test_sender_is_recipient(self) -> None:
        message = Message(
            message_id=canonical_message_id("agent_1", "Reassessment"),
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            recipients=(MessageRecipient("agent_1"),),
            envelope=_envelope(
                canonical_message_id("agent_1", "Reassessment")
            ),
            thread=_root_thread(canonical_message_id("agent_1", "Reassessment")),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "sender_is_recipient" for i in result.issues)

    def test_duplicate_recipients(self) -> None:
        message_id = canonical_message_id("agent_1", "Reassessment")
        envelope = MessageEnvelope(
            envelope_id=canonical_envelope_id(message_id),
            sender_id="agent_1",
            recipient_ids=("specialist_2", "specialist_2"),
            thread_id=canonical_thread_id(message_id),
            reply_to=None,
        )
        message = Message(
            message_id=message_id,
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            recipients=(
                MessageRecipient("specialist_2"),
                MessageRecipient("specialist_2"),
            ),
            envelope=envelope,
            thread=_root_thread(message_id),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "duplicate_recipient" for i in result.issues)

    def test_envelope_sender_mismatch(self) -> None:
        message_id = canonical_message_id("agent_1", "Reassessment")
        message = Message(
            message_id=message_id,
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            envelope=MessageEnvelope(
                envelope_id=canonical_envelope_id(message_id),
                sender_id="agent_9",
                thread_id=canonical_thread_id(message_id),
                reply_to=None,
            ),
            thread=_root_thread(message_id),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "envelope_sender_mismatch" for i in result.issues)

    def test_missing_thread(self) -> None:
        message = Message(
            message_id=canonical_message_id("agent_1", "Reassessment"),
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            envelope=_envelope(
                canonical_message_id("agent_1", "Reassessment")
            ),
            thread=None,
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "missing_thread" for i in result.issues)

    def test_root_chain_consistency(self) -> None:
        message_id = canonical_message_id("agent_1", "Reassessment")
        message = Message(
            message_id=message_id,
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            envelope=_envelope(message_id),
            thread=MessageThread(
                thread_id=canonical_thread_id(message_id),
                root_message=message_id,
                reply_chain=(message_id, "message_2"),
            ),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "root_chain_consistency" for i in result.issues)

    def test_self_reply(self) -> None:
        message_id = canonical_message_id("agent_1", "Reassessment")
        message = Message(
            message_id=message_id,
            sender_id="agent_1",
            subject="Reassessment",
            payload_reference="objective_1",
            envelope=MessageEnvelope(
                envelope_id=canonical_envelope_id(message_id),
                sender_id="agent_1",
                thread_id=canonical_thread_id(message_id),
                reply_to=message_id,
            ),
            thread=MessageThread(
                thread_id=canonical_thread_id(message_id),
                root_message=message_id,
                parent_message=message_id,
                reply_chain=(message_id, message_id),
            ),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "self_reply" for i in result.issues)

    def test_summary_consistency(self) -> None:
        message = create_message("agent_1", "Reassessment", "objective_1")
        message = Message(
            message_id=message.message_id,
            sender_id=message.sender_id,
            subject=message.subject,
            payload_reference=message.payload_reference,
            state=message.state,
            envelope=message.envelope,
            thread=message.thread,
            summary=MessageSummary(),
        )
        result = validate_message(message)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
