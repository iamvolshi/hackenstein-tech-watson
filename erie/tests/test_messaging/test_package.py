"""Tests for the messaging package — exports and integration."""

from __future__ import annotations

import erie.messaging as messaging_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(messaging_pkg, "MessageIdentity")
        assert hasattr(messaging_pkg, "canonical_message_id")
        assert hasattr(messaging_pkg, "message_identity")
        assert hasattr(messaging_pkg, "canonical_thread_id")
        assert hasattr(messaging_pkg, "canonical_envelope_id")
        assert hasattr(messaging_pkg, "is_message_id")
        assert hasattr(messaging_pkg, "is_participant_id")
        assert hasattr(messaging_pkg, "MESSAGE_PREFIX")
        assert hasattr(messaging_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(messaging_pkg, "Message")
        assert hasattr(messaging_pkg, "MessageEnvelope")
        assert hasattr(messaging_pkg, "MessageRecipient")
        assert hasattr(messaging_pkg, "MessageRecipientState")
        assert hasattr(messaging_pkg, "MessagePriority")
        assert hasattr(messaging_pkg, "MessageState")
        assert hasattr(messaging_pkg, "MessageSummary")
        assert hasattr(messaging_pkg, "MessageThread")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(messaging_pkg, "create_message")
        assert hasattr(messaging_pkg, "create_identity")
        assert hasattr(messaging_pkg, "add_recipient")
        assert hasattr(messaging_pkg, "acknowledge")
        assert hasattr(messaging_pkg, "reply")
        assert hasattr(messaging_pkg, "close")
        assert hasattr(messaging_pkg, "create_thread")
        assert hasattr(messaging_pkg, "derive_summary")
        assert hasattr(messaging_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(messaging_pkg, "ValidationIssue")
        assert hasattr(messaging_pkg, "ValidationResult")
        assert hasattr(messaging_pkg, "validate_message")
        assert hasattr(messaging_pkg, "validate_message_envelope")
        assert hasattr(messaging_pkg, "validate_message_thread")
        assert hasattr(messaging_pkg, "validate_message_recipient")

    def test_contract_exports(self) -> None:
        assert hasattr(messaging_pkg, "MessageRepository")
        assert hasattr(messaging_pkg, "MessageRegistry")
        assert hasattr(messaging_pkg, "MessageValidator")
        assert hasattr(messaging_pkg, "MessageIdentityProvider")
        assert hasattr(messaging_pkg, "create_message_between")
        assert hasattr(messaging_pkg, "get_message")
        assert hasattr(messaging_pkg, "upsert_message")

    def test_exception_exports(self) -> None:
        assert hasattr(messaging_pkg, "MessagingError")
        assert hasattr(messaging_pkg, "MessagingValidationError")
        assert hasattr(messaging_pkg, "MessagingIdentityError")
        assert hasattr(messaging_pkg, "MessagingCompositionError")
        assert hasattr(messaging_pkg, "MessagingNotFoundError")


class TestIntegration:
    def test_full_conversation(self) -> None:
        from erie.agent import AgentRole, create_agent
        from erie.messaging import (
            acknowledge,
            add_recipient,
            close,
            create_message,
            derive_summary,
            reply,
            validate,
        )
        from erie.messaging.models import (
            MessagePriority,
            MessageRecipient,
            MessageState,
        )
        from erie.specialist import SpecialistProfile, create_specialist

        # Runtime participants the message will reference.
        coordinator = create_agent("coordinator", AgentRole.COORDINATOR)
        analyst = create_specialist("analyst", SpecialistProfile.EVIDENCE_ANALYST)
        reviewer = create_specialist("reviewer", SpecialistProfile.REASONING_SPECIALIST)

        message = create_message(
            coordinator.agent_id,
            "Reassessment",
            "objective_1",
            priority=MessagePriority.HIGH,
        )
        message = add_recipient(message, MessageRecipient(analyst.specialist_id))
        message = add_recipient(message, MessageRecipient(reviewer.specialist_id))
        message = acknowledge(message, analyst.specialist_id)
        assert validate(message).valid
        assert message.summary.recipient_count == 2
        assert message.summary.acknowledgment_count == 1

        response = reply(
            message,
            analyst.specialist_id,
            "objective_1",
            priority=MessagePriority.URGENT,
        )
        assert response.envelope.reply_to == message.message_id
        assert response.summary.thread_depth == 2
        assert validate(response).valid

        closed = close(message)
        assert closed.state == MessageState.CLOSED
        assert validate(closed).valid

        summary = derive_summary(message)
        assert summary.current_state == MessageState.DRAFT
        assert summary.sender_id == coordinator.agent_id

        # Messaging models communication only — participants are untouched.
        assert coordinator.state.value == "created"
        assert analyst.agent_id == "analyst"
