"""Tests for messaging lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.messaging import (
    acknowledge,
    add_recipient,
    close,
    create_identity,
    create_message,
    create_thread,
    derive_summary,
    reply,
    validate,
)
from erie.messaging.exceptions import (
    MessagingCompositionError,
    MessagingIdentityError,
)
from erie.messaging.models import (
    Message,
    MessageIdentity,
    MessageRecipient,
    MessageRecipientState,
    MessageState,
    MessageSummary,
)
from erie.messaging.validation import compute_summary


def _message(
    sender: str = "agent_1",
    subject: str = "Reassessment",
) -> Message:
    return create_message(sender, subject, "objective_1")


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("agent_1", "Reassessment") == create_identity(
            "agent_1", "Reassessment"
        )

    def test_prefix(self) -> None:
        assert create_identity("agent_1", "Reassessment").startswith("message_")

    def test_rejects_empty_sender(self) -> None:
        with pytest.raises(MessagingIdentityError, match="required"):
            create_identity("", "Reassessment")


class TestCreateMessage:
    def test_creates_message(self) -> None:
        message = _message()
        assert isinstance(message, Message)
        assert message.state == MessageState.DRAFT
        assert message.subject == "Reassessment"
        assert message.payload_reference == "objective_1"
        assert message.thread is not None
        assert message.thread.reply_chain == (message.message_id,)
        assert message.thread.root_message == message.message_id
        assert message.envelope is not None
        assert message.envelope.reply_to is None
        assert message.envelope.thread_id == message.thread.thread_id

    def test_deterministic(self) -> None:
        m1 = _message()
        m2 = _message()
        assert m1.message_id == m2.message_id
        assert m1.summary == m2.summary

    def test_same_sender_subject_same_id(self) -> None:
        assert _message("agent_1", "Reassessment").message_id == _message(
            "agent_1", "Reassessment"
        ).message_id

    def test_different_subjects_differ(self) -> None:
        assert _message("agent_1", "Reassessment").message_id != _message(
            "agent_1", "Replanning"
        ).message_id

    def test_rejects_invalid_sender(self) -> None:
        with pytest.raises(MessagingCompositionError, match="Agent or Specialist"):
            create_message("objective_1", "Reassessment", "objective_1")

    def test_rejects_empty_subject(self) -> None:
        with pytest.raises(MessagingCompositionError, match="subject"):
            create_message("agent_1", "", "objective_1")

    def test_rejects_empty_payload(self) -> None:
        with pytest.raises(MessagingCompositionError, match="payload"):
            create_message("agent_1", "Reassessment", "")

    def test_rejects_sender_as_recipient(self) -> None:
        with pytest.raises(MessagingCompositionError, match="own recipient"):
            create_message(
                "agent_1",
                "Reassessment",
                "objective_1",
                recipients=(MessageRecipient("agent_1"),),
            )


class TestAddRecipient:
    def test_adds_recipient(self) -> None:
        message = _message()
        updated = add_recipient(message, MessageRecipient("specialist_2"))
        assert len(updated.recipients) == 1
        assert updated.summary.recipient_count == 1
        assert updated.envelope is not None
        assert updated.envelope.recipient_ids == ("specialist_2",)
        assert validate(updated).valid

    def test_replaces_existing(self) -> None:
        message = add_recipient(_message(), MessageRecipient("specialist_2"))
        updated = add_recipient(
            message,
            MessageRecipient("specialist_2", MessageRecipientState.RECEIVED),
        )
        assert len(updated.recipients) == 1
        assert updated.recipients[0].delivery_state == MessageRecipientState.RECEIVED

    def test_immutable(self) -> None:
        message = _message()
        add_recipient(message, MessageRecipient("specialist_2"))
        assert len(message.recipients) == 0


class TestAcknowledge:
    def test_acknowledges_recipient(self) -> None:
        message = add_recipient(_message(), MessageRecipient("specialist_2"))
        updated = acknowledge(message, "specialist_2")
        assert updated.recipients[0].delivery_state == MessageRecipientState.ACKNOWLEDGED
        assert updated.summary.acknowledgment_count == 1

    def test_recipient_states_independent(self) -> None:
        message = add_recipient(_message(), MessageRecipient("specialist_2"))
        message = add_recipient(message, MessageRecipient("specialist_3"))
        updated = acknowledge(message, "specialist_2")
        assert updated.recipients[0].delivery_state == MessageRecipientState.ACKNOWLEDGED
        assert updated.recipients[1].delivery_state == MessageRecipientState.PENDING
        assert updated.summary.acknowledgment_count == 1

    def test_rejects_unknown_recipient(self) -> None:
        with pytest.raises(MessagingCompositionError, match="not a recipient"):
            acknowledge(_message(), "specialist_2")

    def test_rejects_terminal(self) -> None:
        message = close(_message())
        with pytest.raises(MessagingCompositionError, match="terminal"):
            acknowledge(message, "specialist_2")


class TestAddRecipientTerminal:
    def test_rejects_closed(self) -> None:
        message = add_recipient(_message(), MessageRecipient("specialist_2"))
        with pytest.raises(MessagingCompositionError, match="terminal"):
            add_recipient(close(message), MessageRecipient("specialist_3"))

    def test_rejects_cancelled(self) -> None:
        from dataclasses import replace

        message = _message()
        cancelled = replace(message, state=MessageState.CANCELLED)
        cancelled = replace(cancelled, summary=compute_summary(cancelled))
        assert validate(cancelled).valid
        with pytest.raises(MessagingCompositionError, match="terminal"):
            add_recipient(cancelled, MessageRecipient("specialist_3"))

    def test_stores_canonical_recipient_id(self) -> None:
        # The stored reference must be the canonical id: a padded id would
        # otherwise create a recipient that can never be acknowledged by its
        # real id.
        updated = add_recipient(_message(), MessageRecipient("specialist_2 "))
        assert updated.recipients[0].recipient_id == "specialist_2"
        acknowledged = acknowledge(updated, "specialist_2")
        assert acknowledged.summary.acknowledgment_count == 1


class TestCanonicalReferences:
    def test_stores_canonical_sender(self) -> None:
        # Identity is derived from the normalized sender; storing a padded
        # sender would produce one message_id with two sender truths.
        message = create_message("agent_1 ", "Reassessment", "objective_1")
        assert message.sender_id == "agent_1"
        assert validate(message).valid

    def test_stores_canonical_recipients_at_creation(self) -> None:
        message = create_message(
            "agent_1",
            "Reassessment",
            "objective_1",
            recipients=(MessageRecipient("specialist_2 "),),
        )
        assert message.recipients[0].recipient_id == "specialist_2"
        assert acknowledge(message, "specialist_2").summary.acknowledgment_count == 1

    def test_create_thread_matches_message_thread_at_any_schema_version(self) -> None:
        message = create_message(
            "agent_1", "Reassessment", "objective_1", schema_version=2
        )
        assert message.thread is not None
        standalone = create_thread(message.message_id, schema_version=2)
        assert standalone.thread_id == message.thread.thread_id


class TestReply:
    def test_creates_reply(self) -> None:
        message = _message()
        response = reply(message, "specialist_2", "objective_1")
        assert response.envelope is not None
        assert response.envelope.reply_to == message.message_id
        assert response.thread is not None
        assert response.thread.root_message == message.message_id
        assert response.thread.parent_message == message.message_id
        assert response.thread.reply_chain == (message.message_id, response.message_id)
        assert response.summary.thread_depth == 2

    def test_reply_id_is_distinct(self) -> None:
        message = _message()
        response = reply(message, "specialist_2", "objective_1")
        assert response.message_id != message.message_id

    def test_same_sender_reply_is_distinct(self) -> None:
        message = _message("agent_1", "Reassessment")
        response = reply(message, "agent_1", "objective_1")
        assert response.message_id != message.message_id

    def test_defaults_subject_to_parent(self) -> None:
        message = _message()
        response = reply(message, "specialist_2", "objective_1")
        assert response.subject == message.subject

    def test_immutable(self) -> None:
        message = _message()
        reply(message, "specialist_2", "objective_1")
        assert message.thread is not None
        assert message.thread.reply_chain == (message.message_id,)

    def test_rejects_reply_to_terminal(self) -> None:
        message = close(_message())
        with pytest.raises(MessagingCompositionError, match="terminal"):
            reply(message, "specialist_2", "objective_1")


class TestClose:
    def test_closes(self) -> None:
        message = _message()
        closed = close(message)
        assert closed.state == MessageState.CLOSED
        assert closed.summary.current_state == MessageState.CLOSED

    def test_immutable(self) -> None:
        message = _message()
        close(message)
        assert message.state == MessageState.DRAFT

    def test_closed_is_terminal(self) -> None:
        message = close(_message())
        with pytest.raises(MessagingCompositionError, match="terminal"):
            close(message)


class TestCreateThread:
    def test_creates_root_thread(self) -> None:
        thread = create_thread("message_1")
        assert thread.root_message == "message_1"
        assert thread.reply_chain == ("message_1",)
        assert thread.parent_message is None

    def test_rejects_non_message_id(self) -> None:
        with pytest.raises(MessagingCompositionError, match="message_"):
            create_thread("objective_1")


class TestDeriveSummary:
    def test_derives_summary(self) -> None:
        message = add_recipient(_message(), MessageRecipient("specialist_2"))
        message = acknowledge(message, "specialist_2")
        summary = derive_summary(message)
        assert isinstance(summary, MessageSummary)
        assert summary.recipient_count == 1
        assert summary.acknowledgment_count == 1
        assert summary.thread_depth == 1
        assert summary.current_state == MessageState.DRAFT

    def test_rejects_none(self) -> None:
        with pytest.raises(MessagingCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_message(self) -> None:
        assert validate(_message()).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = MessageIdentity(
            message_id=create_identity("agent_1", "Reassessment"),
            sender_id="agent_1",
            subject="Reassessment",
        )
        assert validate(identity).valid

    def test_envelope(self) -> None:
        envelope = _message().envelope
        assert validate(envelope).valid  # type: ignore[arg-type]

    def test_thread(self) -> None:
        thread = create_thread("message_1")
        assert validate(thread).valid


class TestSchemaVersionRegression:
    def _v2_message(self) -> Message:
        return create_message(
            "agent_1", "Reassessment", "objective_1", schema_version=2
        )

    def test_message_schema_version_two_validates(self) -> None:
        message = self._v2_message()
        assert message.schema_version == 2
        assert message.thread is not None
        assert message.envelope is not None
        assert message.thread.schema_version == 2
        assert message.envelope.schema_version == 2
        assert validate(message).valid
        assert validate(message.thread).valid
        assert validate(message.envelope).valid

    def test_schema_version_changes_identity(self) -> None:
        v1 = create_message("agent_1", "Reassessment", "objective_1")
        v2 = self._v2_message()
        assert v1.message_id != v2.message_id
        assert v2.message_id == create_identity(
            "agent_1", "Reassessment", schema_version=2
        )

    def test_reply_schema_version_two_validates(self) -> None:
        response = reply(self._v2_message(), "specialist_2", "objective_1")
        assert response.schema_version == 2
        assert response.thread is not None
        assert response.envelope is not None
        assert response.thread.schema_version == 2
        assert response.envelope.schema_version == 2
        assert validate(response).valid
        assert validate(response.thread).valid
        assert validate(response.envelope).valid

    def test_standalone_thread_still_validates(self) -> None:
        message = self._v2_message()
        thread = create_thread(message.message_id)
        assert thread.schema_version == 1
        assert validate(thread).valid
