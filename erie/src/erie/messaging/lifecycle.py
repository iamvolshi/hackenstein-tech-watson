"""Messaging-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no orchestration,
no transport, no networking, no agent invocation.

Messages consume the Runtime. They model communication only — they never
deliver messages, never invoke agents, never perform networking, and never
orchestrate work.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.messaging.exceptions import (
    MessagingCompositionError,
    MessagingValidationError,
)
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
from erie.messaging.validation import (
    compute_summary,
    validate_message,
    validate_message_envelope,
    validate_message_identity,
    validate_message_recipient,
    validate_message_summary,
    validate_message_thread,
)

__all__ = [
    "create_message",
    "create_identity",
    "add_recipient",
    "acknowledge",
    "reply",
    "close",
    "create_thread",
    "derive_summary",
    "validate",
]

TERMINAL_STATES = frozenset({MessageState.CLOSED, MessageState.CANCELLED})


def create_identity(
    sender_id: str,
    subject: str,
    parent_message_id: str | None = None,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic message_id.

    Raises :class:`MessagingIdentityError` if the inputs are not stable.
    """
    return _canonical_message_id(
        sender_id,
        subject,
        parent_message_id,
        schema_version=schema_version,
    )


def _rebuild_message(message: Message, **overrides: Any) -> Message:
    """Return a new Message with selected fields overridden (immutable)."""
    return Message(
        message_id=overrides.get("message_id", message.message_id),
        sender_id=overrides.get("sender_id", message.sender_id),
        recipients=overrides.get("recipients", message.recipients),
        subject=overrides.get("subject", message.subject),
        payload_reference=overrides.get(
            "payload_reference", message.payload_reference
        ),
        state=overrides.get("state", message.state),
        envelope=overrides.get("envelope", message.envelope),
        thread=overrides.get("thread", message.thread),
        summary=overrides.get("summary", message.summary),
        metadata=deepcopy(overrides.get("metadata", message.metadata)),
        schema_version=overrides.get("schema_version", message.schema_version),
    )


def _finalize(message: Message) -> Message:
    """Rebuild a message with its derived summary and validate it."""
    rebuilt = _rebuild_message(message, summary=compute_summary(message))

    result = validate_message(rebuilt)
    if not result.valid:
        raise MessagingValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def _build_root_thread(
    message_id: str,
    *,
    schema_version: int = 1,
) -> MessageThread:
    """Build the root thread lineage for a fresh message."""
    return MessageThread(
        thread_id=_canonical_thread_id(message_id, schema_version=schema_version),
        root_message=message_id,
        parent_message=None,
        reply_chain=(message_id,),
        schema_version=schema_version,
    )


def _validate_recipients(
    recipients: tuple[MessageRecipient, ...],
    sender_id: str,
) -> None:
    """Validate a recipient tuple: participant references, uniqueness."""
    seen: set[str] = set()
    for recipient in recipients:
        recipient_result = validate_message_recipient(recipient)
        if not recipient_result.valid:
            raise MessagingCompositionError(
                "; ".join(i.message for i in recipient_result.issues)
            )
        if recipient.recipient_id == sender_id:
            raise MessagingCompositionError(
                "A message sender must not be its own recipient."
            )
        if recipient.recipient_id in seen:
            raise MessagingCompositionError(
                f"Duplicate recipient {recipient.recipient_id!r}."
            )
        seen.add(recipient.recipient_id)


def create_message(
    sender_id: str,
    subject: str,
    payload_reference: str,
    *,
    recipients: tuple[MessageRecipient, ...] | None = None,
    priority: MessagePriority = MessagePriority.NORMAL,
    state: MessageState = MessageState.DRAFT,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Message:
    """Create a deterministic :class:`Message`.

    A message models one semantic communication; it is never delivered.
    """
    if not is_participant_id(sender_id):
        raise MessagingCompositionError(
            "A message requires a sending Agent or Specialist."
        )
    if not subject or not str(subject).strip():
        raise MessagingCompositionError("A message requires a subject.")
    if not payload_reference or not str(payload_reference).strip():
        raise MessagingCompositionError(
            "A message requires a semantic payload reference."
        )
    if not isinstance(priority, MessagePriority):
        raise MessagingCompositionError(f"Invalid priority {priority!r}.")
    if not isinstance(state, MessageState):
        raise MessagingCompositionError(f"Invalid state {state!r}.")

    # Store the canonical participant reference: the id whose form the
    # prefix checks and identity derivation actually validated.
    resolved_sender_id = str(sender_id).strip()
    resolved_recipients = tuple(
        MessageRecipient(
            recipient_id=str(r.recipient_id).strip(),
            delivery_state=r.delivery_state,
            metadata=deepcopy(r.metadata),
        )
        for r in (recipients if recipients is not None else ())
    )
    _validate_recipients(resolved_recipients, resolved_sender_id)

    message_id = _canonical_message_id(
        resolved_sender_id,
        subject,
        None,
        schema_version=schema_version,
    )
    thread = _build_root_thread(message_id, schema_version=schema_version)
    envelope = MessageEnvelope(
        envelope_id=_canonical_envelope_id(message_id, schema_version=schema_version),
        sender_id=resolved_sender_id,
        recipient_ids=tuple(r.recipient_id for r in resolved_recipients),
        thread_id=thread.thread_id,
        priority=priority,
        reply_to=None,
        schema_version=schema_version,
    )

    message = Message(
        message_id=message_id,
        sender_id=resolved_sender_id,
        recipients=resolved_recipients,
        subject=str(subject).strip(),
        payload_reference=str(payload_reference).strip(),
        state=state,
        envelope=envelope,
        thread=thread,
        summary=MessageSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(message)


def add_recipient(message: Message, recipient: MessageRecipient) -> Message:
    """Return a new :class:`Message` with a recipient added.

    If a recipient with the same ``recipient_id`` exists, the existing one is
    replaced. Recipients are never delivered to.
    """
    if message is None:
        raise MessagingCompositionError("Cannot add a recipient to None.")
    if recipient is None:
        raise MessagingCompositionError("Cannot add a None recipient.")
    if message.state in TERMINAL_STATES:
        raise MessagingCompositionError(
            f"Cannot add a recipient to a message in terminal state "
            f"{message.state.value!r}."
        )

    # Store the canonical participant reference (see create_message).
    resolved_recipient = MessageRecipient(
        recipient_id=str(recipient.recipient_id).strip(),
        delivery_state=recipient.delivery_state,
        metadata=deepcopy(recipient.metadata),
    )
    _validate_recipients((resolved_recipient,), message.sender_id)

    new_recipients: list[MessageRecipient] = []
    seen = False
    for existing in message.recipients:
        if existing.recipient_id == resolved_recipient.recipient_id:
            new_recipients.append(resolved_recipient)
            seen = True
        else:
            new_recipients.append(existing)
    if not seen:
        new_recipients.append(resolved_recipient)

    updated = _rebuild_message(
        message,
        recipients=tuple(new_recipients),
        envelope=_rebuild_envelope_recipients(message, tuple(new_recipients)),
    )
    return _finalize(updated)


def _rebuild_envelope_recipients(
    message: Message,
    recipients: tuple[MessageRecipient, ...],
) -> MessageEnvelope:
    """Return a new envelope whose recipient list matches the recipients."""
    if message.envelope is None:
        raise MessagingCompositionError("Cannot rebuild a None envelope.")
    return MessageEnvelope(
        envelope_id=message.envelope.envelope_id,
        sender_id=message.envelope.sender_id,
        recipient_ids=tuple(r.recipient_id for r in recipients),
        thread_id=message.envelope.thread_id,
        priority=message.envelope.priority,
        reply_to=message.envelope.reply_to,
        metadata=deepcopy(message.envelope.metadata),
        schema_version=message.envelope.schema_version,
    )


def acknowledge(message: Message, recipient_id: str) -> Message:
    """Return a new :class:`Message` with one recipient acknowledged.

    Only the recipient's independent delivery state changes — the message is
    never transported.
    """
    if message is None:
        raise MessagingCompositionError("Cannot acknowledge a None message.")
    if not is_participant_id(recipient_id):
        raise MessagingCompositionError(
            "An acknowledged recipient must be an Agent or Specialist."
        )
    if message.state in TERMINAL_STATES:
        raise MessagingCompositionError(
            f"Cannot acknowledge a message in terminal state {message.state.value!r}."
        )
    if not any(r.recipient_id == recipient_id for r in message.recipients):
        raise MessagingCompositionError(
            f"Recipient {recipient_id!r} is not a recipient of this message."
        )

    new_recipients: list[MessageRecipient] = []
    for existing in message.recipients:
        if existing.recipient_id == recipient_id:
            new_recipients.append(
                MessageRecipient(
                    recipient_id=existing.recipient_id,
                    delivery_state=MessageRecipientState.ACKNOWLEDGED,
                    metadata=deepcopy(existing.metadata),
                )
            )
        else:
            new_recipients.append(existing)

    return _finalize(_rebuild_message(message, recipients=tuple(new_recipients)))


def reply(
    parent_message: Message,
    sender_id: str,
    payload_reference: str,
    *,
    subject: str | None = None,
    recipients: tuple[MessageRecipient, ...] | None = None,
    priority: MessagePriority = MessagePriority.NORMAL,
    metadata: dict[str, Any] | None = None,
) -> Message:
    """Return a new :class:`Message` replying to ``parent_message``.

    The reply joins the parent's thread lineage immutably — history is never
    reordered. Because the parent id participates in identity, every reply is a
    distinct message.
    """
    if parent_message is None:
        raise MessagingCompositionError("Cannot reply to a None message.")
    if parent_message.state in TERMINAL_STATES:
        raise MessagingCompositionError(
            "Cannot reply to a message in a terminal state."
        )
    if not is_participant_id(sender_id):
        raise MessagingCompositionError(
            "A reply requires a sending Agent or Specialist."
        )
    if not payload_reference or not str(payload_reference).strip():
        raise MessagingCompositionError(
            "A reply requires a semantic payload reference."
        )
    if not isinstance(priority, MessagePriority):
        raise MessagingCompositionError(f"Invalid priority {priority!r}.")
    if parent_message.thread is None:
        raise MessagingCompositionError("Cannot reply to a message without a thread.")
    if parent_message.envelope is None:
        raise MessagingCompositionError("Cannot reply to a message without an envelope.")

    reply_subject = subject if subject is not None else parent_message.subject
    if not reply_subject or not str(reply_subject).strip():
        raise MessagingCompositionError("A reply requires a subject.")

    # Store the canonical participant reference (see create_message).
    resolved_sender_id = str(sender_id).strip()
    resolved_recipients = tuple(
        MessageRecipient(
            recipient_id=str(r.recipient_id).strip(),
            delivery_state=r.delivery_state,
            metadata=deepcopy(r.metadata),
        )
        for r in (recipients if recipients is not None else ())
    )
    _validate_recipients(resolved_recipients, resolved_sender_id)

    reply_id = _canonical_message_id(
        resolved_sender_id,
        reply_subject,
        parent_message.message_id,
        schema_version=parent_message.schema_version,
    )
    thread = MessageThread(
        thread_id=parent_message.thread.thread_id,
        root_message=parent_message.thread.root_message,
        parent_message=parent_message.message_id,
        reply_chain=parent_message.thread.reply_chain + (reply_id,),
        schema_version=parent_message.schema_version,
    )
    envelope = MessageEnvelope(
        envelope_id=_canonical_envelope_id(
            reply_id, schema_version=parent_message.schema_version
        ),
        sender_id=resolved_sender_id,
        recipient_ids=tuple(r.recipient_id for r in resolved_recipients),
        thread_id=thread.thread_id,
        priority=priority,
        reply_to=parent_message.message_id,
        schema_version=parent_message.schema_version,
    )

    message = Message(
        message_id=reply_id,
        sender_id=resolved_sender_id,
        recipients=resolved_recipients,
        subject=str(reply_subject).strip(),
        payload_reference=str(payload_reference).strip(),
        state=MessageState.DRAFT,
        envelope=envelope,
        thread=thread,
        summary=MessageSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=parent_message.schema_version,
    )

    return _finalize(message)


def close(message: Message) -> Message:
    """Return a new :class:`Message` closed.

    ``closed`` is a terminal state and is never regressed.
    """
    if message is None:
        raise MessagingCompositionError("Cannot close a None message.")
    if message.state in TERMINAL_STATES:
        raise MessagingCompositionError(
            f"Cannot close a message in terminal state {message.state.value!r}."
        )
    return _finalize(_rebuild_message(message, state=MessageState.CLOSED))


def create_thread(root_message_id: str, *, schema_version: int = 1) -> MessageThread:
    """Create the immutable root thread lineage for a message id.

    The id matches :func:`canonical_thread_id`: a thread built for a message
    is the same thread the message itself carries, at any schema version.
    """
    if not root_message_id or not root_message_id.startswith("message_"):
        raise MessagingCompositionError(
            "A thread requires a 'message_' root message id."
        )
    thread = _build_root_thread(root_message_id, schema_version=schema_version)
    result = validate_message_thread(thread)
    if not result.valid:
        raise MessagingCompositionError(
            "; ".join(i.message for i in result.issues)
        )
    return thread


def derive_summary(message: Message) -> MessageSummary:
    """Derive the immutable :class:`MessageSummary` for a message.

    Summary is derived only.
    """
    if message is None:
        raise MessagingCompositionError("Cannot derive a summary for None.")
    return compute_summary(message)


def validate(
    obj: (
        Message
        | MessageEnvelope
        | MessageRecipient
        | MessageThread
        | MessageSummary
        | MessageIdentity
        | None
    ),
) -> Any:
    """Validate a messaging object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.messaging.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Message):
        return validate_message(obj)
    if isinstance(obj, MessageEnvelope):
        return validate_message_envelope(obj)
    if isinstance(obj, MessageRecipient):
        return validate_message_recipient(obj)
    if isinstance(obj, MessageThread):
        return validate_message_thread(obj)
    if isinstance(obj, MessageSummary):
        return validate_message_summary(obj)
    if isinstance(obj, MessageIdentity):
        return validate_message_identity(obj)
    return ValidationResult.ok()
