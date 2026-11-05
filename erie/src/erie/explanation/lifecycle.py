"""Explanation-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no reasoning, no text
generation, no rendering.

The Explanation engine organizes deterministic engine facts into an
explainable graph. It never performs reasoning and never generates prose.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.explanation.exceptions import (
    ExplanationCompositionError,
    ExplanationValidationError,
)
from erie.explanation.identity import (
    canonical_explanation_id as _canonical_explanation_id,
)
from erie.explanation.identity import explanation_identity
from erie.explanation.models import (
    Explanation,
    ExplanationChain,
    ExplanationEdge,
    ExplanationIdentity,
    ExplanationNode,
    ExplanationNodeKind,
    ExplanationReference,
    ExplanationSummary,
)
from erie.explanation.validation import (
    compute_chains,
    compute_summary,
    validate_explanation,
    validate_explanation_edge,
    validate_explanation_identity,
    validate_explanation_node,
    validate_explanation_reference,
    validate_explanation_summary,
)

__all__ = [
    "create_explanation",
    "create_identity",
    "add_node",
    "add_reference",
    "add_edge",
    "derive_chains",
    "derive_summary",
    "validate",
]


def create_identity(
    root_reference: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic explanation_id for a root reference.

    Raises :class:`ExplanationIdentityError` if the root reference is missing.
    """
    return _canonical_explanation_id(root_reference, schema_version=schema_version)


def _rebuild_explanation(
    explanation: Explanation, **overrides: Any
) -> Explanation:
    """Return a new Explanation with selected fields overridden (immutable)."""
    return Explanation(
        explanation_id=overrides.get("explanation_id", explanation.explanation_id),
        root_reference=overrides.get("root_reference", explanation.root_reference),
        root_node_id=overrides.get("root_node_id", explanation.root_node_id),
        nodes=overrides.get("nodes", explanation.nodes),
        edges=overrides.get("edges", explanation.edges),
        references=overrides.get("references", explanation.references),
        chains=overrides.get("chains", explanation.chains),
        summary=overrides.get("summary", explanation.summary),
        metadata=deepcopy(overrides.get("metadata", explanation.metadata)),
        schema_version=overrides.get("schema_version", explanation.schema_version),
    )


def _ensure_traceable(explanation: Explanation) -> Explanation:
    """Ensure every graph node reference is present in the reference ledger.

    The reference ledger is the traceable set. Node-derived references are
    added deterministically so every explanation is traceable by construction —
    no opaque reasoning. When a node is replaced with a new reference, its
    auto-derived entry is updated in place. Explicit ``add_reference`` entries
    are preserved and never duplicated by reference string.
    """
    existing = list(explanation.references)
    by_ref = {reference.reference: reference for reference in existing}
    by_id = {reference.reference_id: reference for reference in existing}
    changed = False

    for node in explanation.nodes:
        if node.reference in by_ref:
            continue
        reference_id = f"ref_{node.node_id}"
        new_reference = ExplanationReference(
            reference_id=reference_id,
            kind=node.kind,
            reference=node.reference,
            description=f"Traceable reference for node {node.node_id}.",
        )
        if reference_id in by_id:
            existing = [
                new_reference if reference.reference_id == reference_id else reference
                for reference in existing
            ]
        else:
            existing.append(new_reference)
        by_ref[node.reference] = new_reference
        by_id[reference_id] = new_reference
        changed = True

    if not changed:
        return explanation
    existing.sort(key=lambda reference: reference.reference_id)
    return _rebuild_explanation(explanation, references=tuple(existing))


def _finalize(explanation: Explanation) -> Explanation:
    """Rebuild an explanation with derived chains and summary, then validate."""
    traceable = _ensure_traceable(explanation)
    rebuilt = _rebuild_explanation(
        traceable,
        chains=compute_chains(traceable),
        summary=compute_summary(traceable),
    )

    result = validate_explanation(rebuilt)
    if not result.valid:
        raise ExplanationValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_explanation(
    root_reference: str,
    *,
    root_kind: ExplanationNodeKind | None = None,
    nodes: tuple[ExplanationNode, ...] | None = None,
    edges: tuple[ExplanationEdge, ...] | None = None,
    references: tuple[ExplanationReference, ...] | None = None,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Explanation:
    """Create a deterministic :class:`Explanation` rooted at ``root_reference``.

    When ``root_kind`` is provided and no node references the root, a root node
    is created automatically. Otherwise a node must reference the root.
    """
    if not root_reference or not str(root_reference).strip():
        raise ExplanationCompositionError(
            "A root reference is required to create an explanation."
        )

    identity = explanation_identity(root_reference, schema_version=schema_version)

    node_list = list(nodes) if nodes is not None else []
    edge_list = list(edges) if edges is not None else []
    reference_list = list(references) if references is not None else []

    root_node_id = ""
    for node in node_list:
        if node.reference == root_reference:
            root_node_id = node.node_id
            break

    if not root_node_id and root_kind is not None:
        node_list.append(
            ExplanationNode(
                node_id="node_root",
                kind=root_kind,
                reference=root_reference,
                description="Root of the explanation.",
            )
        )
        root_node_id = "node_root"

    if not root_node_id:
        raise ExplanationCompositionError(
            "No node references the root; provide root_kind or a node for the root."
        )

    explanation = Explanation(
        explanation_id=identity.explanation_id,
        root_reference=identity.root_reference,
        root_node_id=root_node_id,
        nodes=tuple(node_list),
        edges=tuple(edge_list),
        references=tuple(reference_list),
        chains=(),
        summary=ExplanationSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(explanation)


def add_node(explanation: Explanation, node: ExplanationNode) -> Explanation:
    """Return a new :class:`Explanation` with a node added (immutable).

    If a node with the same ``node_id`` exists, the existing one is replaced.
    """
    if explanation is None:
        raise ExplanationCompositionError("Cannot add a node to None.")
    if node is None:
        raise ExplanationCompositionError("Cannot add a None node.")

    node_result = validate_explanation_node(node)
    if not node_result.valid:
        raise ExplanationCompositionError("; ".join(i.message for i in node_result.issues))

    new_nodes: list[ExplanationNode] = []
    seen = False
    for existing in explanation.nodes:
        if existing.node_id == node.node_id:
            new_nodes.append(node)
            seen = True
        else:
            new_nodes.append(existing)
    if not seen:
        new_nodes.append(node)

    return _finalize(_rebuild_explanation(explanation, nodes=tuple(new_nodes)))


def add_reference(
    explanation: Explanation,
    reference: ExplanationReference,
) -> Explanation:
    """Return a new :class:`Explanation` with a traceable reference added.

    If a reference with the same ``reference_id`` exists, the existing one is
    replaced.
    """
    if explanation is None:
        raise ExplanationCompositionError("Cannot add a reference to None.")
    if reference is None:
        raise ExplanationCompositionError("Cannot add a None reference.")

    reference_result = validate_explanation_reference(reference)
    if not reference_result.valid:
        raise ExplanationCompositionError(
            "; ".join(i.message for i in reference_result.issues)
        )

    new_references: list[ExplanationReference] = []
    seen = False
    for existing in explanation.references:
        if existing.reference_id == reference.reference_id:
            new_references.append(reference)
            seen = True
        else:
            new_references.append(existing)
    if not seen:
        new_references.append(reference)

    return _finalize(
        _rebuild_explanation(explanation, references=tuple(new_references))
    )


def add_edge(explanation: Explanation, edge: ExplanationEdge) -> Explanation:
    """Return a new :class:`Explanation` with an edge added (immutable).

    Both endpoints must already exist as nodes. If an edge with the same
    ``edge_id`` exists, the existing one is replaced. Adding a cycle is
    rejected during validation.
    """
    if explanation is None:
        raise ExplanationCompositionError("Cannot add an edge to None.")
    if edge is None:
        raise ExplanationCompositionError("Cannot add a None edge.")

    edge_result = validate_explanation_edge(edge)
    if not edge_result.valid:
        raise ExplanationCompositionError("; ".join(i.message for i in edge_result.issues))

    node_ids = {node.node_id for node in explanation.nodes}
    if edge.source_node_id not in node_ids:
        raise ExplanationCompositionError(
            f"Edge source {edge.source_node_id!r} is not a known node."
        )
    if edge.target_node_id not in node_ids:
        raise ExplanationCompositionError(
            f"Edge target {edge.target_node_id!r} is not a known node."
        )

    new_edges: list[ExplanationEdge] = []
    seen = False
    for existing in explanation.edges:
        if existing.edge_id == edge.edge_id:
            new_edges.append(edge)
            seen = True
        else:
            new_edges.append(existing)
    if not seen:
        new_edges.append(edge)

    return _finalize(_rebuild_explanation(explanation, edges=tuple(new_edges)))


def derive_chains(explanation: Explanation) -> tuple[ExplanationChain, ...]:
    """Derive the deterministic explanation chains for an explanation.

    Chains are simple paths from the root node following outgoing edges,
    ordered by depth then node ids.
    """
    if explanation is None:
        raise ExplanationCompositionError("Cannot derive chains for None.")
    return compute_chains(explanation)


def derive_summary(explanation: Explanation) -> ExplanationSummary:
    """Derive the immutable :class:`ExplanationSummary` for an explanation.

    Summary is derived only.
    """
    if explanation is None:
        raise ExplanationCompositionError("Cannot derive a summary for None.")
    return compute_summary(explanation)


def validate(
    obj: (
        Explanation
        | ExplanationNode
        | ExplanationEdge
        | ExplanationReference
        | ExplanationChain
        | ExplanationSummary
        | ExplanationIdentity
        | None
    ),
) -> Any:
    """Validate an explanation object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.explanation.validation import (
        ValidationIssue,
        ValidationResult,
        validate_explanation_chain,
        validate_explanation_edge,
        validate_explanation_node,
        validate_explanation_reference,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Explanation):
        return validate_explanation(obj)
    if isinstance(obj, ExplanationNode):
        return validate_explanation_node(obj)
    if isinstance(obj, ExplanationEdge):
        return validate_explanation_edge(obj)
    if isinstance(obj, ExplanationReference):
        return validate_explanation_reference(obj)
    if isinstance(obj, ExplanationChain):
        return validate_explanation_chain(obj)
    if isinstance(obj, ExplanationSummary):
        return validate_explanation_summary(obj)
    if isinstance(obj, ExplanationIdentity):
        return validate_explanation_identity(obj)
    return ValidationResult.ok()
