"""ERIE Attention Engine.

ERIE-001 — the deterministic allocation of cognitive effort within ERIE.

> Reasoning is expensive. Attention is finite.

ERIE does not treat all knowledge equally. The Attention Engine is the
executive function governing cognition: before reasoning begins, it derives a
deterministic Attention Context from the canonical Chronos world (summary
first), selects deterministic Attention Targets, and allocates a finite
Cognitive Budget proportional to knowledge gain. It never guesses,
hallucinates, bypasses Chronos, ignores summaries, or wastes cognitive
effort.

Every completed reasoning cycle improves Chronos, and every Chronos
improvement influences the next cycle — ERIE and Chronos continuously
co-evolve.

Architecture:
  - ``erie.attention`` (this package) — the executive function: attention
    context derivation, deterministic target selection, and cognitive budget
    allocation. Consumes ``erie.chronos``; never mutates it.
"""

from __future__ import annotations

from erie.attention.attention import (
    GAIN_WEIGHTS,
    allocate_budget,
    attention_targets,
    build_attention_context,
    run_attention_cycle,
    world_state_fingerprint,
)
from erie.attention.exceptions import (
    AttentionCompositionError,
    AttentionError,
    AttentionIdentityError,
)
from erie.attention.identity import (
    ATTENTION_PREFIX,
    IDENTITY_HASH_LENGTH,
    SCHEMA_VERSION,
    SEPARATOR,
    TARGET_PREFIX,
    canonical_attention_context_id,
    canonical_attention_target_id,
    is_attention_context_id,
    is_attention_target_id,
)
from erie.attention.models import (
    AttentionContext,
    AttentionDecision,
    AttentionTarget,
    AttentionTargetKind,
    CognitiveBudget,
    InteractionState,
)

__all__ = [
    # Identity
    "ATTENTION_PREFIX",
    "TARGET_PREFIX",
    "IDENTITY_HASH_LENGTH",
    "SCHEMA_VERSION",
    "SEPARATOR",
    "canonical_attention_context_id",
    "canonical_attention_target_id",
    "is_attention_context_id",
    "is_attention_target_id",
    # Models
    "InteractionState",
    "AttentionContext",
    "AttentionTarget",
    "AttentionTargetKind",
    "CognitiveBudget",
    "AttentionDecision",
    # Engine
    "GAIN_WEIGHTS",
    "world_state_fingerprint",
    "build_attention_context",
    "attention_targets",
    "allocate_budget",
    "run_attention_cycle",
    # Exceptions
    "AttentionError",
    "AttentionIdentityError",
    "AttentionCompositionError",
]
