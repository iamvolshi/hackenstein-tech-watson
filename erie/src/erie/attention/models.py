"""Attention Engine models.

ERIE-001 — the deterministic allocation of cognitive effort. Reasoning is
expensive and attention is finite: ERIE spends cognitive effort deliberately
rather than uniformly. Every reasoning cycle begins with an Attention
Context, selects deterministic Attention Targets, and allocates a finite
Cognitive Budget across them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Nothing here guesses, hallucinates, or bypasses Chronos — the context is
derived from the canonical world and its ledgers, and every target references
real knowledge that exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from erie.chronos.models import NounRegistrySummary


class AttentionTargetKind(StrEnum):
    """The deterministic attention target vocabulary.

    Targets compete for attention; selection is deterministic. Each kind
    references real Chronos knowledge — never invented work.
    """

    UNRESOLVED_RELATIONSHIP = "unresolved_relationship"
    UNRESOLVED_EVENT = "unresolved_event"
    REQUESTED_NOUN = "requested_noun"
    EVOLVING_OBJECT = "evolving_object"
    EVOLVING_RELATIONSHIP = "evolving_relationship"
    EVOLVING_EVENT = "evolving_event"
    PENDING_EXPANSION = "pending_expansion"


@dataclass(frozen=True)
class InteractionState:
    """Deterministic observations describing the interaction.

    These describe the interaction — never the user. Each field is an
    observed, deterministic input that influences reasoning allocation.
    """

    response_latency_ms: int = 0
    interaction_cadence: int = 0
    evidence_arrival: bool = False
    conversation_continuity: int = 0
    knowledge_gained: int = 0
    investigation_depth: int = 0

    def __post_init__(self) -> None:
        for name in (
            "response_latency_ms",
            "interaction_cadence",
            "conversation_continuity",
            "knowledge_gained",
            "investigation_depth",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"InteractionState.{name} must be >= 0, got {val}."
                )

    def fingerprint(self) -> str:
        """The deterministic identity payload of the interaction state."""
        return "|".join(
            (
                str(self.response_latency_ms),
                str(self.interaction_cadence),
                "1" if self.evidence_arrival else "0",
                str(self.conversation_continuity),
                str(self.knowledge_gained),
                str(self.investigation_depth),
            )
        )


@dataclass(frozen=True)
class AttentionTarget:
    """A single deterministic attention target.

    ``target_id`` is canonical (context + kind + reference); ``priority`` is
    the deterministic knowledge-gain score; ``reason`` explains why the
    target received attention.
    """

    target_id: str
    kind: AttentionTargetKind
    reference: str
    priority: int = 0
    reason: str = ""

    def __post_init__(self) -> None:
        if not self.target_id or not str(self.target_id).strip():
            raise ValueError("AttentionTarget.target_id is required.")
        if not isinstance(self.kind, AttentionTargetKind):
            raise ValueError(f"AttentionTarget.kind is invalid: {self.kind!r}.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("AttentionTarget.reference is required.")
        if self.priority < 0:
            raise ValueError(
                f"AttentionTarget.priority must be >= 0, got {self.priority}."
            )


@dataclass(frozen=True)
class AttentionContext:
    """The deterministic input surface of one reasoning cycle.

    Derived from the canonical world — never guessed. Summary-first
    cognition is structural: the context embeds the noun ledger summary, and
    all derived counts come from Chronos ledgers.
    """

    context_id: str
    world_id: str
    interaction: InteractionState = field(default_factory=InteractionState)
    objective: str = ""
    active_investigation: str = ""
    requested_nouns: tuple[str, ...] = ()
    summary: NounRegistrySummary | None = None
    frontier_count: int = 0
    unresolved_relationships: int = 0
    unresolved_events: int = 0
    evolving_objects: int = 0
    evolving_relationships: int = 0
    evolving_events: int = 0
    pending_expansions: int = 0
    materialized_objects: int = 0
    total_objects: int = 0
    total_relationships: int = 0
    total_events: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.context_id or not str(self.context_id).strip():
            raise ValueError("AttentionContext.context_id is required.")
        if not self.world_id or not str(self.world_id).strip():
            raise ValueError("AttentionContext.world_id is required.")
        for name in (
            "frontier_count",
            "unresolved_relationships",
            "unresolved_events",
            "evolving_objects",
            "evolving_relationships",
            "evolving_events",
            "pending_expansions",
            "materialized_objects",
            "total_objects",
            "total_relationships",
            "total_events",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"AttentionContext.{name} must be >= 0, got {val}."
                )


@dataclass(frozen=True)
class CognitiveBudget:
    """A finite cognitive budget for one reasoning cycle.

    Attention determines how the budget is allocated. When no target merits
    attention, the budget is not spent — ERIE never performs unnecessary
    investigation.
    """

    total: int = 100
    allocation: tuple[tuple[str, int], ...] = ()

    def __post_init__(self) -> None:
        if self.total < 0:
            raise ValueError(
                f"CognitiveBudget.total must be >= 0, got {self.total}."
            )
        spent = sum(share for _target_id, share in self.allocation)
        if spent > self.total:
            raise ValueError(
                f"CognitiveBudget allocation {spent} exceeds total {self.total}."
            )

    @property
    def spent(self) -> int:
        return sum(share for _target_id, share in self.allocation)

    @property
    def remaining(self) -> int:
        return self.total - self.spent


@dataclass(frozen=True)
class AttentionDecision:
    """The deterministic output of an attention cycle.

    The selected targets in reasoning order, the finite budget allocation
    across them, and the deterministic total expected knowledge gain. The
    cycle is the executive function: reasoning follows this order.
    """

    context_id: str
    world_id: str
    targets: tuple[AttentionTarget, ...] = ()
    budget: CognitiveBudget = field(default_factory=CognitiveBudget)
    total_priority: int = 0

    def __post_init__(self) -> None:
        if not self.context_id or not str(self.context_id).strip():
            raise ValueError("AttentionDecision.context_id is required.")
        if not self.world_id or not str(self.world_id).strip():
            raise ValueError("AttentionDecision.world_id is required.")
        if self.total_priority < 0:
            raise ValueError(
                f"AttentionDecision.total_priority must be >= 0, got {self.total_priority}."
            )

    @property
    def selected_target_ids(self) -> tuple[str, ...]:
        return tuple(target.target_id for target in self.targets)


__all__ = [
    "AttentionContext",
    "AttentionDecision",
    "AttentionTarget",
    "AttentionTargetKind",
    "CognitiveBudget",
    "InteractionState",
]
