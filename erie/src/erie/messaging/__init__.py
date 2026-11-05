"""ERIE Messaging Domain.

The Messaging Domain models semantic communication between runtime
participants. A Message answers one question:

  How do runtime participants exchange semantic information?

Messaging represents communication. It never performs communication, never
transports data, and never invokes agents — it models messages only. A Message
references one sending Agent or Specialist, its recipients, a subject, a
semantic payload reference, and a descriptive state. Messaging owns references
only.

Messages reference the runtime and engine domains (runtime, agent, specialist,
delegation, session, context) but own none of them.

Identity is deterministic: message_id = "message_" + sha256(sender_id + "|" +
subject + "|" + schema_version)[:16], extended with the parent message id for
replies. Threads and envelopes derive deterministic ids from the root message
and the message id respectively. No UUIDs, no timestamps, no runtime state, no
randomness.

Messages consume the Runtime. They do not redefine it. The Messaging layer
introduces no sockets, HTTP, WebSockets, queues, brokers, transport,
networking, serialization, notifications, or storage.

Architecture:
  - ``erie.messaging`` (this package) — Messaging Domain implementation:
    immutable message models, deterministic identity, validation, lifecycle
    operations, and abstract ports.
"""

from __future__ import annotations

from erie.messaging.contracts import (
    MessageIdentityProvider,
    MessageRegistry,
    MessageRepository,
    MessageValidator,
    canonical_message_id,
    create_message_between,
    get_message,
    is_message_id,
    upsert_message,
)
from erie.messaging.exceptions import (
    MessagingCompositionError,
    MessagingError,
    MessagingIdentityError,
    MessagingNotFoundError,
    MessagingValidationError,
)
from erie.messaging.identity import (
    AGENT_PREFIX,
    ENVELOPE_PREFIX,
    IDENTITY_HASH_LENGTH,
    MESSAGE_PREFIX,
    SCHEMA_VERSION,
    SEPARATOR,
    SPECIALIST_PREFIX,
    THREAD_PREFIX,
    MessageIdentity,
    canonical_envelope_id,
    canonical_thread_id,
    is_participant_id,
    is_thread_id,
    message_identity,
    normalize_participant_id,
)
from erie.messaging.lifecycle import (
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
from erie.messaging.validation import (
    ValidationIssue,
    ValidationResult,
    compute_summary,
    validate_message,
    validate_message_envelope,
    validate_message_identity,
    validate_message_recipient,
    validate_message_state,
    validate_message_summary,
    validate_message_thread,
)

__all__ = [
    # Identity
    "MESSAGE_PREFIX",
    "ENVELOPE_PREFIX",
    "THREAD_PREFIX",
    "AGENT_PREFIX",
    "SPECIALIST_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "MessageIdentity",
    "canonical_message_id",
    "message_identity",
    "canonical_thread_id",
    "canonical_envelope_id",
    "normalize_participant_id",
    "is_participant_id",
    "is_message_id",
    "is_thread_id",
    # Models
    "Message",
    "MessageEnvelope",
    "MessageRecipient",
    "MessageRecipientState",
    "MessagePriority",
    "MessageState",
    "MessageSummary",
    "MessageThread",
    # Lifecycle
    "create_message",
    "create_identity",
    "add_recipient",
    "acknowledge",
    "reply",
    "close",
    "create_thread",
    "derive_summary",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_message",
    "validate_message_identity",
    "validate_message_recipient",
    "validate_message_envelope",
    "validate_message_thread",
    "validate_message_state",
    "validate_message_summary",
    "compute_summary",
    # Contracts
    "MessageRepository",
    "MessageRegistry",
    "MessageValidator",
    "MessageIdentityProvider",
    "create_message_between",
    "get_message",
    "upsert_message",
    # Exceptions
    "MessagingError",
    "MessagingValidationError",
    "MessagingIdentityError",
    "MessagingCompositionError",
    "MessagingNotFoundError",
]
