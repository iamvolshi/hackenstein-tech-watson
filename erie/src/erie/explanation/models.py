"""Explanation-domain models.

The Explanation Domain answers one question:

  "Why does the engine believe this?"

Explanation organizes deterministic engine facts into an explainable graph
structure. It does not perform reasoning and does not generate prose. Nodes
represent engine objects, edges represent explainable relationships, and
chains are deterministic explanation paths from a root object.

Explanation references the engine domains (evidence, claims, entities,
relationships, canon, investigation, reasoning, assessment, planning,
execution, workflow, strategy, decision) but owns no copies — only references.
No rendering, no visualization, no layout: presentation belongs to
applications.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or storage ids.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ExplanationNodeKind(StrEnum):
    """Kind of engine object an explanation node references."""

    EVIDENCE = "evidence"
    CLAIM = "claim"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    CANON = "canon"
    INVESTIGATION = "investigation"
    REASONING = "reasoning"
    ASSESSMENT = "assessment"
    PLANNING = "planning"
    EXECUTION = "execution"
    WORKFLOW = "workflow"
    STRATEGY = "strategy"
    DECISION = "decision"


class ExplanationEdgeKind(StrEnum):
    """Kind of explainable relationship between two nodes.

    Edges are semantic only — they never render or execute anything.
    """

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DERIVES_FROM = "derives_from"
    SELECTED_BY = "selected_by"
    GOVERNED_BY = "governed_by"
    JUSTIFIED_BY = "justified_by"
    PRODUCED_BY = "produced_by"
    REFERENCES = "references"


@dataclass(frozen=True)
class ExplanationNode:
    """A node in the explanation graph.

    References an engine object (by id) — nodes own no copies.
    """

    node_id: str
    kind: ExplanationNodeKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.node_id or not str(self.node_id).strip():
            raise ValueError("ExplanationNode.node_id is required.")
        if not isinstance(self.kind, ExplanationNodeKind):
            raise ValueError(f"ExplanationNode.kind is invalid: {self.kind!r}.")
        if not self.reference or not str(self.reference).strip():
            raise ValueError("ExplanationNode.reference is required.")


@dataclass(frozen=True)
class ExplanationEdge:
    """A directed, explainable relationship between two nodes.

    Reads "source [kind] target" — e.g., evidence SUPPORTS claim.
    """

    edge_id: str
    source_node_id: str
    target_node_id: str
    kind: ExplanationEdgeKind
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.edge_id or not str(self.edge_id).strip():
            raise ValueError("ExplanationEdge.edge_id is required.")
        if not self.source_node_id or not str(self.source_node_id).strip():
            raise ValueError("ExplanationEdge.source_node_id is required.")
        if not self.target_node_id or not str(self.target_node_id).strip():
            raise ValueError("ExplanationEdge.target_node_id is required.")
        if not isinstance(self.kind, ExplanationEdgeKind):
            raise ValueError(f"ExplanationEdge.kind is invalid: {self.kind!r}.")


@dataclass(frozen=True)
class ExplanationReference:
    """A traceable engine reference supporting an explanation.

    Every explanation allows consumers to trace every conclusion back to
    supporting engine objects — no opaque reasoning.
    """

    reference_id: str
    kind: ExplanationNodeKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.reference_id or not str(self.reference_id).strip():
            raise ValueError("ExplanationReference.reference_id is required.")
        if not isinstance(self.kind, ExplanationNodeKind):
            raise ValueError(
                f"ExplanationReference.kind is invalid: {self.kind!r}."
            )
        if not self.reference or not str(self.reference).strip():
            raise ValueError("ExplanationReference.reference is required.")


@dataclass(frozen=True)
class ExplanationChain:
    """A deterministic explanation path from the root node.

    ``node_ids`` is an ordered, acyclic path. ``depth`` is the number of edges
    in the path (``len(node_ids) - 1``). Chains are immutable.
    """

    chain_id: str
    node_ids: tuple[str, ...]
    depth: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.chain_id or not str(self.chain_id).strip():
            raise ValueError("ExplanationChain.chain_id is required.")
        if not self.node_ids:
            raise ValueError("ExplanationChain.node_ids must not be empty.")
        if self.depth < 0:
            raise ValueError(
                f"ExplanationChain.depth must be non-negative, got {self.depth}."
            )


@dataclass(frozen=True)
class ExplanationSummary:
    """Immutable, derived summary of an explanation.

    Contains only derived explanation information.
    """

    explanation_id: str = ""
    root_reference: str = ""
    node_count: int = 0
    edge_count: int = 0
    chain_count: int = 0
    reference_count: int = 0
    maximum_depth: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in (
            "node_count",
            "edge_count",
            "chain_count",
            "reference_count",
            "maximum_depth",
        ):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"ExplanationSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class ExplanationIdentity:
    """The deterministic identity bundle for an explanation.

    ``explanation_id`` is derived from the root reference + schema version.
    Never a UUID, timestamp, runtime state, or storage id.
    """

    explanation_id: str
    root_reference: str
    schema_version: int = 1


@dataclass(frozen=True)
class Explanation:
    """A complete, immutable explanation graph.

    Composes nodes, edges, traceable references, and derived chains. The root
    node is the object being explained. Explanation is engine structure only.
    """

    explanation_id: str
    root_reference: str
    root_node_id: str = ""
    nodes: tuple[ExplanationNode, ...] = ()
    edges: tuple[ExplanationEdge, ...] = ()
    references: tuple[ExplanationReference, ...] = ()
    chains: tuple[ExplanationChain, ...] = ()
    summary: ExplanationSummary = field(default_factory=ExplanationSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.explanation_id


__all__ = [
    "Explanation",
    "ExplanationChain",
    "ExplanationEdge",
    "ExplanationEdgeKind",
    "ExplanationIdentity",
    "ExplanationNode",
    "ExplanationNodeKind",
    "ExplanationReference",
    "ExplanationSummary",
]
