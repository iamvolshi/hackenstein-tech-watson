"""Context-domain models.

The Context Domain answers one question:

  "What information is currently in scope for engine evaluation?"

Context is the engine's semantic working set. It is not chat history, prompt
context, retrieval context, browser context, or UI state. Context is transient;
Memory is persistent. A Context contains references only — never copies.

Context references the engine domains (investigation, memory, evidence, claims,
entities, relationships, reasoning, assessment, workflow, strategy, decision,
explanation) but owns none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
Scopes and windows are semantic — they never filter or retrieve data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ContextScope(StrEnum):
    """Semantic scope of a context.

    Scope is semantic only.
    """

    LOCAL = "local"
    INVESTIGATION = "investigation"
    PROJECT = "project"
    ORGANIZATION = "organization"
    ENGINE = "engine"


class ContextWindowKind(StrEnum):
    """Kind of active boundary defining what is intentionally in scope.

    A window never filters data itself — it defines what portion of the
    available knowledge is intentionally in scope.
    """

    COMPLETE = "complete"
    FOCUSED = "focused"
    FILTERED = "filtered"
    TEMPORAL = "temporal"
    DECISION = "decision"


class ContextItemKind(StrEnum):
    """Kind of engine object a context item references."""

    EVIDENCE = "evidence"
    CLAIM = "claim"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    INVESTIGATION = "investigation"
    REASONING = "reasoning"
    ASSESSMENT = "assessment"
    WORKFLOW = "workflow"
    STRATEGY = "strategy"
    DECISION = "decision"
    EXPLANATION = "explanation"


@dataclass(frozen=True)
class ContextItem:
    """A reference to a single engine object in the working set.

    ``priority`` and ``relevance`` are deterministic values in ``[0, 1]``.
    """

    item_id: str
    kind: ContextItemKind
    reference: str
    priority: float = 0.5
    relevance: float = 0.5
    rationale: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.item_id or not str(self.item_id).strip():
            raise ValueError("ContextItem.item_id is required.")
        if not isinstance(self.kind, ContextItemKind):
            raise ValueError(f"ContextItem.kind is invalid: {self.kind!r}.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("ContextItem.reference is required.")
        if self.priority < 0.0 or self.priority > 1.0:
            raise ValueError(
                f"ContextItem.priority must be in [0, 1], got {self.priority}."
            )
        if self.relevance < 0.0 or self.relevance > 1.0:
            raise ValueError(
                f"ContextItem.relevance must be in [0, 1], got {self.relevance}."
            )


@dataclass(frozen=True)
class ContextWindow:
    """The active boundary of a context.

    A window defines what portion of the available knowledge is intentionally
    in scope — it never filters data itself.
    """

    window_id: str
    kind: ContextWindowKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.window_id or not str(self.window_id).strip():
            raise ValueError("ContextWindow.window_id is required.")
        if not isinstance(self.kind, ContextWindowKind):
            raise ValueError(f"ContextWindow.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class ContextSummary:
    """Immutable, derived summary of a context.

    Contains only derived context information.
    """

    context_id: str = ""
    scope: ContextScope = ContextScope.LOCAL
    window_kind: ContextWindowKind = ContextWindowKind.COMPLETE
    item_count: int = 0
    evidence_count: int = 0
    claim_count: int = 0
    entity_count: int = 0
    relationship_count: int = 0
    investigation_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.scope, ContextScope):
            raise ValueError(f"ContextSummary.scope is invalid: {self.scope!r}.")
        if not isinstance(self.window_kind, ContextWindowKind):
            raise ValueError(
                f"ContextSummary.window_kind is invalid: {self.window_kind!r}."
            )
        for name in (
            "item_count",
            "evidence_count",
            "claim_count",
            "entity_count",
            "relationship_count",
            "investigation_count",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"ContextSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class ContextIdentity:
    """The deterministic identity bundle for a context.

    ``context_id`` is derived from the investigation id + window kind + schema
    version. Never a UUID, timestamp, runtime state, or storage id.
    """

    context_id: str
    investigation_id: str
    window_kind: ContextWindowKind
    schema_version: int = 1


@dataclass(frozen=True)
class Context:
    """A complete, immutable semantic working set.

    Composes references to engine objects (items) within an active window and
    scope. Context is transient and defines semantic scope only — it never
    retrieves, filters, or reasons.
    """

    context_id: str
    investigation_id: str
    scope: ContextScope
    window: ContextWindow
    items: tuple[ContextItem, ...] = ()
    summary: ContextSummary = field(default_factory=ContextSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.context_id


__all__ = [
    "Context",
    "ContextIdentity",
    "ContextItem",
    "ContextItemKind",
    "ContextScope",
    "ContextSummary",
    "ContextWindow",
    "ContextWindowKind",
]
