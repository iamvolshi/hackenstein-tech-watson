"""Deterministic messaging identity.

ERIE-authoritative identity strategy — the message_id is derived from the
sender + subject + schema version, not from execution state:

  message_id = "message_" + sha256(sender_id + "|" + subject + "|" + schema_version)[:16]

For replies the parent message id joins the payload so every message in a
thread is distinct:

  reply_message_id = "message_" + sha256(sender_id + "|" + subject + "|" + parent_message_id + "|" + schema_version)[:16]

Threads and envelopes also derive deterministic ids from the root message and
the message id respectively. No UUIDs, no execution timestamps, no runtime
state, no randomness participate in identity. Results are reproducible from
identical inputs.
"""

from __future__ import annotations

from erie.messaging.exceptions import MessagingIdentityError
from erie.messaging.models import MessageIdentity
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "MESSAGE_PREFIX",
    "ENVELOPE_PREFIX",
    "THREAD_PREFIX",
    "AGENT_PREFIX",
    "SPECIALIST_PREFIX",
    "SEPARATOR",
    "SCHEMA_VERSION",
    "canonical_message_id",
    "message_identity",
    "canonical_thread_id",
    "canonical_envelope_id",
    "is_message_id",
    "is_thread_id",
    "is_participant_id",
    "normalize_participant_id",
    "MessageIdentity",
]

IDENTITY_HASH_LENGTH = 16
MESSAGE_PREFIX = "message_"
ENVELOPE_PREFIX = "envelope_"
THREAD_PREFIX = "thread_"
AGENT_PREFIX = "agent_"
SPECIALIST_PREFIX = "specialist_"
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_message_id(mid: str | None) -> bool:
    """True if ``mid`` looks like a message id (``message_`` prefix)."""
    return bool(mid) and isinstance(mid, str) and mid.startswith(MESSAGE_PREFIX)


def is_thread_id(tid: str | None) -> bool:
    """True if ``tid`` looks like a thread id (``thread_`` prefix)."""
    return bool(tid) and isinstance(tid, str) and tid.startswith(THREAD_PREFIX)


def is_participant_id(pid: str | None) -> bool:
    """True if ``pid`` references a runtime participant (Agent or Specialist)."""
    return bool(pid) and isinstance(pid, str) and (
        pid.startswith(AGENT_PREFIX) or pid.startswith(SPECIALIST_PREFIX)
    )


def normalize_participant_id(pid: str | None) -> str:
    """Normalize a participant id for identity derivation."""
    if not pid:
        return ""
    return str(pid).lower().strip()


def canonical_message_id(
    sender_id: str,
    subject: str,
    parent_message_id: str | None = None,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic message id from sender + subject (+ parent)."""
    normalized_sender = normalize_participant_id(sender_id)
    normalized_subject = str(subject).strip()

    if not normalized_sender:
        raise MessagingIdentityError(
            "Sender id is required for message_id derivation."
        )
    if not normalized_subject:
        raise MessagingIdentityError(
            "Subject is required for message_id derivation."
        )
    if parent_message_id is not None and not str(parent_message_id).strip():
        raise MessagingIdentityError(
            "Parent message id must be non-empty when provided."
        )

    payload = f"{normalized_sender}{SEPARATOR}{normalized_subject}"
    if parent_message_id is not None:
        payload = f"{payload}{SEPARATOR}{str(parent_message_id).strip()}"
    payload = f"{payload}{SEPARATOR}{schema_version}"
    return f"{MESSAGE_PREFIX}{_truncate(_sha256_hex(payload))}"


def message_identity(
    sender_id: str,
    subject: str,
    parent_message_id: str | None = None,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> MessageIdentity:
    """Compute the deterministic identity bundle for a message."""
    return MessageIdentity(
        message_id=canonical_message_id(
            sender_id,
            subject,
            parent_message_id,
            schema_version=schema_version,
        ),
        sender_id=normalize_participant_id(sender_id),
        subject=str(subject).strip(),
        parent_message_id=parent_message_id,
    )


def canonical_thread_id(
    root_message_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic thread id from the root message id."""
    normalized_root = str(root_message_id).strip()
    if not normalized_root:
        raise MessagingIdentityError(
            "Root message id is required for thread_id derivation."
        )
    payload = f"{normalized_root}{SEPARATOR}{schema_version}"
    return f"{THREAD_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_envelope_id(
    message_id: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic envelope id from the message id."""
    normalized = str(message_id).strip()
    if not normalized:
        raise MessagingIdentityError(
            "Message id is required for envelope_id derivation."
        )
    payload = f"{normalized}{SEPARATOR}{schema_version}"
    return f"{ENVELOPE_PREFIX}{_truncate(_sha256_hex(payload))}"
