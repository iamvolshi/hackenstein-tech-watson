"""Tests for messaging identity — determinism, reproducibility, invariants."""

from __future__ import annotations

import pytest

from erie.messaging.exceptions import MessagingIdentityError
from erie.messaging.identity import (
    MESSAGE_PREFIX,
    canonical_envelope_id,
    canonical_message_id,
    canonical_thread_id,
    is_message_id,
    is_participant_id,
    is_thread_id,
    message_identity,
    normalize_participant_id,
)
from erie.messaging.models import MessageIdentity
from erie.messaging.validation import validate_message_identity


class TestIsMessageId:
    def test_valid_prefix(self) -> None:
        assert is_message_id("message_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_message_id("agent_abc")
        assert not is_message_id("thread_abc")
        assert not is_message_id("envelope_abc")
        assert not is_message_id("")
        assert not is_message_id(None)


class TestIsThreadId:
    def test_valid_prefix(self) -> None:
        assert is_thread_id("thread_abc123")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_thread_id("message_abc")
        assert not is_thread_id("")
        assert not is_thread_id(None)


class TestIsParticipantId:
    def test_agent(self) -> None:
        assert is_participant_id("agent_1")

    def test_specialist(self) -> None:
        assert is_participant_id("specialist_2")

    def test_rejects_other_prefixes(self) -> None:
        assert not is_participant_id("message_1")
        assert not is_participant_id("objective_1")
        assert not is_participant_id("")
        assert not is_participant_id(None)


class TestNormalize:
    def test_lowercases_and_strips(self) -> None:
        assert normalize_participant_id("  AGENT_ABC  ") == "agent_abc"

    def test_empty(self) -> None:
        assert normalize_participant_id(None) == ""
        assert normalize_participant_id("") == ""


class TestCanonicalMessageId:
    def test_deterministic(self) -> None:
        assert canonical_message_id(
            "agent_1", "Reassessment"
        ) == canonical_message_id("agent_1", "Reassessment")

    def test_different_senders_differ(self) -> None:
        assert canonical_message_id(
            "agent_aaa", "Reassessment"
        ) != canonical_message_id("agent_bbb", "Reassessment")

    def test_different_subjects_differ(self) -> None:
        assert canonical_message_id(
            "agent_1", "Reassessment"
        ) != canonical_message_id("agent_1", "Replanning")

    def test_root_and_reply_differ(self) -> None:
        root = canonical_message_id("agent_1", "Reassessment")
        reply = canonical_message_id(
            "agent_1", "Reassessment", parent_message_id=root
        )
        assert reply != root

    def test_different_parents_differ(self) -> None:
        root = canonical_message_id("agent_1", "Reassessment")
        other = canonical_message_id("agent_2", "Reassessment")
        assert canonical_message_id(
            "agent_3", "Reassessment", parent_message_id=root
        ) != canonical_message_id("agent_3", "Reassessment", parent_message_id=other)

    def test_prefix(self) -> None:
        assert canonical_message_id("agent_1", "Reassessment").startswith(
            MESSAGE_PREFIX
        )

    def test_rejects_empty_sender(self) -> None:
        with pytest.raises(MessagingIdentityError, match="required"):
            canonical_message_id("", "Reassessment")

    def test_rejects_empty_subject(self) -> None:
        with pytest.raises(MessagingIdentityError, match="required"):
            canonical_message_id("agent_1", "")


class TestMessageIdentity:
    def test_bundle_fields(self) -> None:
        identity = message_identity("agent_1", "Reassessment")
        assert isinstance(identity, MessageIdentity)
        assert identity.sender_id == "agent_1"
        assert identity.subject == "Reassessment"
        assert identity.message_id == canonical_message_id("agent_1", "Reassessment")

    def test_reproducible(self) -> None:
        assert message_identity(
            "agent_1", "Reassessment"
        ) == message_identity("agent_1", "Reassessment")

    def test_reply_identity_bundle_validates(self) -> None:
        # A reply bundle must carry its parent so validation recomputes the
        # same id — the bundle of a legal reply is never a mismatch.
        root = canonical_message_id("agent_1", "Reassessment")
        identity = message_identity("agent_1", "Reassessment", root)
        assert identity.parent_message_id == root
        assert validate_message_identity(identity).valid


class TestCanonicalThreadAndEnvelope:
    def test_thread_deterministic(self) -> None:
        assert canonical_thread_id("message_1") == canonical_thread_id("message_1")

    def test_thread_prefix(self) -> None:
        assert canonical_thread_id("message_1").startswith("thread_")

    def test_thread_distinct_per_root(self) -> None:
        assert canonical_thread_id("message_1") != canonical_thread_id("message_2")

    def test_thread_rejects_empty_root(self) -> None:
        with pytest.raises(MessagingIdentityError, match="required"):
            canonical_thread_id("")

    def test_envelope_deterministic(self) -> None:
        assert canonical_envelope_id("message_1") == canonical_envelope_id("message_1")

    def test_envelope_prefix(self) -> None:
        assert canonical_envelope_id("message_1").startswith("envelope_")

    def test_envelope_rejects_empty_message(self) -> None:
        with pytest.raises(MessagingIdentityError, match="required"):
            canonical_envelope_id("")
