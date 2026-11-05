"""Messaging-domain validation.

Runtime invariants only. No infrastructure validation, no transport or network
checks. Validation recomputes deterministic identity and checks structural
invariants: valid sender, unique recipients, sender not a recipient, thread
integrity, envelope consistency, parent references resolving, and summary
consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.messaging.identity import (
    canonical_envelope_id as _canonical_envelope_id,
)
from erie.messaging.identity import (
    canonical_message_id as _canonical_message_id,
)
from erie.messaging.identity import (
    canonical_thread_id as _canonical_thread_id,
)
from erie.messaging.identity import (
    is_participant_id,
    normalize_participant_id,
)
from erie.messaging.models import (
    Message,
    MessageEnvelope,
    MessageIdentity,
    MessagePriority,
    MessageRecipient,
    MessageRecipientState,
    MessageState,
    MessageSummary,
    MessageThread,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_message",
    "validate_message_identity",
    "validate_message_recipient",
    "validate_message_envelope",
    "validate_message_thread",
    "validate_message_summary",
    "validate_message_state",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a messaging object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def compute_summary(message: Message) -> MessageSummary:
    """Derive the message summary deterministically from a message."""
    acknowledgment_count = sum(
        1
        for recipient in message.recipients
        if recipient.delivery_state == MessageRecipientState.ACKNOWLEDGED
    )
    return MessageSummary(
        message_id=message.message_id,
        sender_id=message.sender_id,
        recipient_count=len(message.recipients),
        acknowledgment_count=acknowledgment_count,
        thread_depth=len(message.thread.reply_chain)
        if message.thread is not None
        else 1,
        current_state=message.state,
    )


def validate_message_identity(
    identity: MessageIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`MessageIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "MessageIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.message_id or not identity.message_id.startswith("message_"):
        issues.append(
            _issue("invalid_message_id", "message_id must be a 'message_' id.")
        )

    if not is_participant_id(identity.sender_id):
        issues.append(
            _issue(
                "invalid_sender",
                "sender_id must reference an Agent or Specialist.",
            )
        )

    if not identity.subject or not str(identity.subject).strip():
        issues.append(_issue("missing_subject", "subject must be non-empty."))

    if normalize_participant_id(identity.sender_id) and str(identity.subject).strip():
        expected = _canonical_message_id(
            identity.sender_id,
            identity.subject,
            identity.parent_message_id,
            schema_version=identity.schema_version,
        )
        if identity.message_id != expected:
            issues.append(
                _issue(
                    "message_id_mismatch",
                    f"message_id {identity.message_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_message_recipient(
    recipient: MessageRecipient | None,
) -> ValidationResult:
    """Validate a :class:`MessageRecipient`: id and delivery state."""
    if recipient is None:
        return ValidationResult.fail(
            _issue("missing_recipient", "MessageRecipient must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not is_participant_id(recipient.recipient_id):
        issues.append(
            _issue(
                "invalid_recipient",
                "recipient_id must reference an Agent or Specialist.",
            )
        )

    if not isinstance(recipient.delivery_state, MessageRecipientState):
        issues.append(
            _issue(
                "invalid_delivery_state",
                f"Unknown delivery state {recipient.delivery_state!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_message_envelope(
    envelope: MessageEnvelope | None,
) -> ValidationResult:
    """Validate a :class:`MessageEnvelope`: metadata invariants."""
    if envelope is None:
        return ValidationResult.fail(
            _issue("missing_envelope", "MessageEnvelope must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not envelope.envelope_id or not envelope.envelope_id.startswith("envelope_"):
        issues.append(
            _issue("invalid_envelope_id", "envelope_id must be an 'envelope_' id.")
        )

    if not is_participant_id(envelope.sender_id):
        issues.append(
            _issue(
                "invalid_sender",
                "sender_id must reference an Agent or Specialist.",
            )
        )

    if any(not is_participant_id(rid) for rid in envelope.recipient_ids):
        issues.append(
            _issue(
                "invalid_recipient",
                "Every recipient must reference an Agent or Specialist.",
            )
        )

    if len(envelope.recipient_ids) != len(set(envelope.recipient_ids)):
        issues.append(
            _issue("duplicate_recipient", "recipient_ids must be unique.")
        )

    if not isinstance(envelope.priority, MessagePriority):
        issues.append(
            _issue("invalid_priority", f"Unknown priority {envelope.priority!r}.")
        )

    if envelope.reply_to is not None and not envelope.reply_to.startswith("message_"):
        issues.append(
            _issue(
                "invalid_reply_to",
                "reply_to must be a 'message_' id.",
            )
        )

    if envelope.thread_id and not envelope.thread_id.startswith("thread_"):
        issues.append(
            _issue("invalid_thread_id", "thread_id must be a 'thread_' id.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_message_thread(
    thread: MessageThread | None,
) -> ValidationResult:
    """Validate a :class:`MessageThread`: lineage integrity."""
    if thread is None:
        return ValidationResult.fail(
            _issue("missing_thread", "MessageThread must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not thread.thread_id or not thread.thread_id.startswith("thread_"):
        issues.append(
            _issue("invalid_thread_id", "thread_id must be a 'thread_' id.")
        )

    if not thread.root_message or not thread.root_message.startswith("message_"):
        issues.append(
            _issue(
                "invalid_root_message",
                "root_message must be a 'message_' id.",
            )
        )

    if thread.parent_message is not None and not thread.parent_message.startswith(
        "message_"
    ):
        issues.append(
            _issue(
                "invalid_parent_message",
                "parent_message must be a 'message_' id.",
            )
        )

    if not thread.reply_chain:
        issues.append(_issue("empty_reply_chain", "reply_chain must not be empty."))

    if any(not mid.startswith("message_") for mid in thread.reply_chain):
        issues.append(
            _issue(
                "invalid_reply_chain",
                "Every reply_chain entry must be a 'message_' id.",
            )
        )

    if len(thread.reply_chain) != len(set(thread.reply_chain)):
        issues.append(
            _issue(
                "duplicate_message_in_chain",
                "A message may appear at most once in reply_chain.",
            )
        )

    if thread.reply_chain and thread.reply_chain[0] != thread.root_message:
        issues.append(
            _issue(
                "root_mismatch",
                "reply_chain[0] must equal root_message.",
            )
        )

    if thread.reply_chain and thread.root_message in thread.reply_chain[1:]:
        issues.append(
            _issue(
                "root_in_history",
                "root_message must not appear again in reply_chain.",
            )
        )

    if (
        thread.parent_message is not None
        and thread.parent_message not in thread.reply_chain
    ):
        issues.append(
            _issue(
                "parent_not_resolved",
                "parent_message must resolve to an entry in reply_chain.",
            )
        )

    if thread.reply_chain and thread.thread_id:
        expected = _canonical_thread_id(
            thread.root_message, schema_version=thread.schema_version
        )
        if thread.thread_id != expected:
            issues.append(
                _issue(
                    "thread_id_mismatch",
                    f"thread_id {thread.thread_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_message_summary(
    summary: MessageSummary | None,
) -> ValidationResult:
    """Validate a :class:`MessageSummary`: state and derived counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.current_state, MessageState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.current_state!r}.")
        )

    for name in ("recipient_count", "acknowledgment_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"MessageSummary.{name} must be non-negative.")
            )

    if summary.thread_depth < 1:
        issues.append(
            _issue("non_positive_depth", "MessageSummary.thread_depth must be positive.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_message_state(
    state: MessageState | None,
) -> ValidationResult:
    """Validate a :class:`MessageState` value."""
    if state is None:
        return ValidationResult.fail(
            _issue("missing_state", "MessageState must not be null.")
        )
    if not isinstance(state, MessageState):
        return ValidationResult.fail(
            _issue("invalid_state", f"Unknown state {state!r}.")
        )
    return ValidationResult.ok()


def _summary_fields_match(stored: MessageSummary, computed: MessageSummary) -> bool:
    return (
        stored.message_id == computed.message_id
        and stored.sender_id == computed.sender_id
        and stored.recipient_count == computed.recipient_count
        and stored.acknowledgment_count == computed.acknowledgment_count
        and stored.thread_depth == computed.thread_depth
        and stored.current_state == computed.current_state
    )


def validate_message(message: Message | None) -> ValidationResult:
    """Validate a :class:`Message`: identity, sender, recipients, envelope,
    thread, state, and summary."""
    if message is None:
        return ValidationResult.fail(
            _issue("missing_message", "Message must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not message.message_id or not message.message_id.startswith("message_"):
        issues.append(
            _issue("invalid_message_id", "message_id must be a 'message_' id.")
        )

    if not is_participant_id(message.sender_id):
        issues.append(
            _issue(
                "invalid_sender",
                "sender_id must reference an Agent or Specialist.",
            )
        )

    if not message.subject or not str(message.subject).strip():
        issues.append(_issue("missing_subject", "subject must be non-empty."))

    if not message.payload_reference or not str(message.payload_reference).strip():
        issues.append(
            _issue("missing_payload", "payload_reference must be non-empty.")
        )

    state_result = validate_message_state(message.state)
    for issue in state_result.issues:
        issues.append(issue)

    envelope_result = validate_message_envelope(message.envelope)
    for issue in envelope_result.issues:
        issues.append(issue)

    thread_result = validate_message_thread(message.thread)
    for issue in thread_result.issues:
        issues.append(issue)

    # Recipient integrity: unique recipients, sender not a recipient.
    recipient_ids: set[str] = set()
    for i, recipient in enumerate(message.recipients):
        recipient_result = validate_message_recipient(recipient)
        for issue in recipient_result.issues:
            issues.append(_issue(issue.code, f"Recipient {i}: {issue.message}"))
        if recipient.recipient_id == message.sender_id:
            issues.append(
                _issue(
                    "sender_is_recipient",
                    "A message sender must not be its own recipient.",
                )
            )
        if recipient.recipient_id in recipient_ids:
            issues.append(
                _issue(
                    "duplicate_recipient",
                    f"Duplicate recipient {recipient.recipient_id!r}.",
                )
            )
        recipient_ids.add(recipient.recipient_id)

    # Deterministic identity (including parent for replies).
    if message.envelope is not None:
        expected = _canonical_message_id(
            message.sender_id,
            message.subject,
            message.envelope.reply_to,
            schema_version=message.schema_version,
        )
        if message.message_id != expected:
            issues.append(
                _issue(
                    "message_id_mismatch",
                    f"message_id {message.message_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )
    else:
        issues.append(_issue("missing_envelope", "A message requires an envelope."))

    if message.envelope is not None and message.thread is not None:
        # Envelope consistency.
        if message.envelope.sender_id != message.sender_id:
            issues.append(
                _issue(
                    "envelope_sender_mismatch",
                    "Envelope sender must match the message sender.",
                )
            )
        expected_ids = tuple(r.recipient_id for r in message.recipients)
        if message.envelope.recipient_ids != expected_ids:
            issues.append(
                _issue(
                    "envelope_recipients_mismatch",
                    "Envelope recipient list must match the message recipients.",
                )
            )
        if message.envelope.thread_id != message.thread.thread_id:
            issues.append(
                _issue(
                    "envelope_thread_mismatch",
                    "Envelope thread must match the message thread.",
                )
            )
        if message.envelope.envelope_id != _canonical_envelope_id(
            message.message_id, schema_version=message.envelope.schema_version
        ):
            issues.append(
                _issue(
                    "envelope_id_mismatch",
                    "Envelope id must match the deterministic message envelope id.",
                )
            )

        # Reply/root consistency with the thread lineage.
        reply_to = message.envelope.reply_to
        if reply_to is None:
            if message.thread.root_message != message.message_id:
                issues.append(
                    _issue(
                        "root_must_be_message",
                        "A root message must be the root of its thread.",
                    )
                )
            if message.thread.parent_message is not None:
                issues.append(
                    _issue(
                        "root_must_have_no_parent",
                        "A root message must not have a parent.",
                    )
                )
            if message.thread.reply_chain != (message.message_id,):
                issues.append(
                    _issue(
                        "root_chain_consistency",
                        "A root message's thread reply_chain must contain only it.",
                    )
                )
        else:
            if reply_to == message.message_id:
                issues.append(
                    _issue(
                        "self_reply",
                        "A message must not reply to itself.",
                    )
                )
            if message.thread.reply_chain[-1] != message.message_id:
                issues.append(
                    _issue(
                        "reply_must_be_last",
                        "A reply message must be last in its thread reply_chain.",
                    )
                )
            if message.thread.parent_message != reply_to:
                issues.append(
                    _issue(
                        "parent_mismatch",
                        "Thread parent must match the reply_to reference.",
                    )
                )

    # Summary consistency.
    computed_summary = compute_summary(message)
    if not _summary_fields_match(message.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Message.summary must match the derived summary.",
            )
        )
    summary_result = validate_message_summary(message.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
