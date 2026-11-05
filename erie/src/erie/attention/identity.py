"""Deterministic attention identity.

Every reasoning cycle has a canonical context id derived from the world's
knowledge-state fingerprint, the interaction state, and the objective — never
from runtime state:

  context_id = "attention_" + sha256(world_fingerprint + "|" + interaction_fingerprint + "|" + objective + "|" + schema_version)[:16]
  target_id  = "attention_target_" + sha256(context_id + "|" + kind + "|" + reference + "|" + schema_version)[:16]

Every Chronos improvement changes the world fingerprint and therefore future
attention — co-evolution is structural. No UUIDs, no execution timestamps, no
runtime state. Results are reproducible from identical inputs.
"""

from __future__ import annotations

from erie.attention.exceptions import AttentionIdentityError
from erie.attention.models import AttentionTargetKind
from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)

__all__ = [
    "ATTENTION_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "TARGET_PREFIX",
    "canonical_attention_context_id",
    "canonical_attention_target_id",
    "is_attention_context_id",
    "is_attention_target_id",
]

ATTENTION_PREFIX = "attention_"
TARGET_PREFIX = "attention_target_"
IDENTITY_HASH_LENGTH = 16
SCHEMA_VERSION = 1
SEPARATOR = "|"


def is_attention_context_id(cid: str | None) -> bool:
    """True if ``cid`` looks like an attention context id."""
    return bool(cid) and isinstance(cid, str) and cid.startswith(ATTENTION_PREFIX)


def is_attention_target_id(tid: str | None) -> bool:
    """True if ``tid`` looks like an attention target id.

    Attention targets are ephemeral per-cycle items, distinct from the
    persistent cognitive ``target_`` ids of the Target-Centered Cognition
    subsystem.
    """
    return bool(tid) and isinstance(tid, str) and tid.startswith(TARGET_PREFIX)


def canonical_attention_context_id(
    world_id: str,
    interaction_fingerprint: str,
    objective: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic context id from world + interaction + objective."""
    if not world_id or not str(world_id).strip():
        raise AttentionIdentityError(
            "World id is required for attention context id derivation."
        )
    if not interaction_fingerprint:
        raise AttentionIdentityError(
            "Interaction fingerprint is required for attention context id derivation."
        )
    payload = (
        f"{world_id}{SEPARATOR}{interaction_fingerprint}{SEPARATOR}"
        f"{objective}{SEPARATOR}{schema_version}"
    )
    return f"{ATTENTION_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_attention_target_id(
    context_id: str,
    kind: AttentionTargetKind,
    reference: str,
    *,
    schema_version: int = SCHEMA_VERSION,
) -> str:
    """Deterministic target id from context + kind + reference."""
    if not context_id or not str(context_id).strip():
        raise AttentionIdentityError(
            "Context id is required for attention target id derivation."
        )
    if not isinstance(kind, AttentionTargetKind):
        raise AttentionIdentityError(
            f"Attention target kind is invalid for target id derivation: {kind!r}."
        )
    if not reference or not str(reference).strip():
        raise AttentionIdentityError(
            "Reference is required for attention target id derivation."
        )
    payload = (
        f"{context_id}{SEPARATOR}{kind.value}{SEPARATOR}"
        f"{reference}{SEPARATOR}{schema_version}"
    )
    return f"{TARGET_PREFIX}{_truncate(_sha256_hex(payload))}"
