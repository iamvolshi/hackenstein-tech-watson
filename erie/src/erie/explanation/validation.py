"""Explanation-domain validation.

Engine invariants only. No infrastructure validation, no rendering checks.
Validation recomputes deterministic identity and checks structural invariants:
valid references, unique nodes, valid edges, acyclic explanation chains, and
summary consistency.

Every node in the graph must be traceable — its reference must appear in the
explanation's reference ledger. No opaque reasoning.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.explanation.identity import (
    canonical_explanation_id as _canonical_explanation_id,
)
from erie.explanation.identity import (
    normalize_reference,
)
from erie.explanation.models import (
    Explanation,
    ExplanationChain,
    ExplanationEdge,
    ExplanationEdgeKind,
    ExplanationIdentity,
    ExplanationNode,
    ExplanationNodeKind,
    ExplanationReference,
    ExplanationSummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_chains",
    "compute_summary",
    "validate_explanation",
    "validate_explanation_identity",
    "validate_explanation_node",
    "validate_explanation_edge",
    "validate_explanation_reference",
    "validate_explanation_chain",
    "validate_explanation_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an explanation object."""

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


def compute_chains(explanation: Explanation) -> tuple[ExplanationChain, ...]:
    """Derive all deterministic explanation chains from the graph.

    A chain is a simple path from the root node following outgoing edges.
    Paths are sorted by depth then node ids, so ordering is always
    deterministic.
    """
    if not explanation.root_node_id:
        return ()
    if not explanation.nodes:
        return ()

    by_id = {node.node_id: node for node in explanation.nodes}
    if explanation.root_node_id not in by_id:
        return ()

    adjacency: dict[str, list[str]] = {node_id: [] for node_id in by_id}
    for edge in explanation.edges:
        if edge.source_node_id in adjacency:
            adjacency[edge.source_node_id].append(edge.target_node_id)
    for node_id in adjacency:
        adjacency[node_id].sort()

    paths: list[tuple[str, ...]] = []

    def dfs(current: str, path: list[str]) -> None:
        paths.append(tuple(path))
        for next_node in adjacency[current]:
            if next_node in path:
                continue  # simple paths only — chains are acyclic
            dfs(next_node, path + [next_node])

    dfs(explanation.root_node_id, [explanation.root_node_id])

    paths.sort(key=lambda p: (len(p), p))
    return tuple(
        ExplanationChain(
            chain_id=f"chain_{index + 1}",
            node_ids=path,
            depth=len(path) - 1,
        )
        for index, path in enumerate(paths)
    )


def compute_summary(explanation: Explanation) -> ExplanationSummary:
    """Derive the explanation summary deterministically from an explanation."""
    chains = compute_chains(explanation)
    maximum_depth = max((chain.depth for chain in chains), default=0)
    return ExplanationSummary(
        explanation_id=explanation.explanation_id,
        root_reference=explanation.root_reference,
        node_count=len(explanation.nodes),
        edge_count=len(explanation.edges),
        chain_count=len(chains),
        reference_count=len(explanation.references),
        maximum_depth=maximum_depth,
    )


def _graph_has_cycle(
    node_ids: set[str], edges: tuple[ExplanationEdge, ...]
) -> bool:
    """True if the directed graph contains a cycle (Kahn's algorithm)."""
    in_degree: dict[str, int] = {node_id: 0 for node_id in node_ids}
    adjacency: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    for edge in edges:
        if edge.source_node_id in adjacency and edge.target_node_id in adjacency:
            adjacency[edge.source_node_id].append(edge.target_node_id)
            in_degree[edge.target_node_id] += 1

    queue = [node_id for node_id, degree in in_degree.items() if degree == 0]
    processed = 0
    while queue:
        node = queue.pop(0)
        processed += 1
        for successor in adjacency[node]:
            in_degree[successor] -= 1
            if in_degree[successor] == 0:
                queue.append(successor)

    return processed < len(node_ids)


def validate_explanation_identity(
    identity: ExplanationIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of an :class:`ExplanationIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "ExplanationIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.explanation_id or not identity.explanation_id.startswith(
        "explanation_"
    ):
        issues.append(
            _issue(
                "invalid_explanation_id",
                "explanation_id must be an 'explanation_' id.",
            )
        )

    if not identity.root_reference or not str(identity.root_reference).strip():
        issues.append(
            _issue("missing_root_reference", "root_reference must be non-empty.")
        )

    if normalize_reference(identity.root_reference):
        expected = _canonical_explanation_id(
            identity.root_reference, schema_version=identity.schema_version
        )
        if identity.explanation_id != expected:
            issues.append(
                _issue(
                    "explanation_id_mismatch",
                    f"explanation_id {identity.explanation_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_explanation_node(node: ExplanationNode | None) -> ValidationResult:
    """Validate an :class:`ExplanationNode`: id, kind, reference."""
    if node is None:
        return ValidationResult.fail(
            _issue("missing_node", "ExplanationNode must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not node.node_id or not str(node.node_id).strip():
        issues.append(_issue("missing_node_id", "ExplanationNode.node_id is required."))

    if not isinstance(node.kind, ExplanationNodeKind):
        issues.append(_issue("invalid_kind", f"Unknown node kind {node.kind!r}."))

    if not node.reference or not str(node.reference).strip():
        issues.append(
            _issue("missing_reference", "ExplanationNode.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_explanation_edge(edge: ExplanationEdge | None) -> ValidationResult:
    """Validate an :class:`ExplanationEdge`: id, endpoints, kind."""
    if edge is None:
        return ValidationResult.fail(
            _issue("missing_edge", "ExplanationEdge must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not edge.edge_id or not str(edge.edge_id).strip():
        issues.append(_issue("missing_edge_id", "ExplanationEdge.edge_id is required."))

    if not edge.source_node_id or not str(edge.source_node_id).strip():
        issues.append(
            _issue("missing_source", "ExplanationEdge.source_node_id is required.")
        )

    if not edge.target_node_id or not str(edge.target_node_id).strip():
        issues.append(
            _issue("missing_target", "ExplanationEdge.target_node_id is required.")
        )

    if not isinstance(edge.kind, ExplanationEdgeKind):
        issues.append(_issue("invalid_kind", f"Unknown edge kind {edge.kind!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_explanation_reference(
    reference: ExplanationReference | None,
) -> ValidationResult:
    """Validate an :class:`ExplanationReference`: id, kind, reference."""
    if reference is None:
        return ValidationResult.fail(
            _issue("missing_reference", "ExplanationReference must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not reference.reference_id or not str(reference.reference_id).strip():
        issues.append(
            _issue(
                "missing_reference_id",
                "ExplanationReference.reference_id is required.",
            )
        )

    if not isinstance(reference.kind, ExplanationNodeKind):
        issues.append(
            _issue("invalid_kind", f"Unknown reference kind {reference.kind!r}.")
        )

    if not reference.reference or not str(reference.reference).strip():
        issues.append(
            _issue("missing_reference", "ExplanationReference.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_explanation_chain(chain: ExplanationChain | None) -> ValidationResult:
    """Validate an :class:`ExplanationChain`: id, path, depth."""
    if chain is None:
        return ValidationResult.fail(
            _issue("missing_chain", "ExplanationChain must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not chain.chain_id or not str(chain.chain_id).strip():
        issues.append(_issue("missing_chain_id", "ExplanationChain.chain_id is required."))

    if not chain.node_ids:
        issues.append(
            _issue("empty_chain", "ExplanationChain.node_ids must not be empty.")
        )

    if chain.depth < 0:
        issues.append(
            _issue("invalid_depth", "ExplanationChain.depth must be non-negative.")
        )
    elif chain.node_ids:
        expected_depth = len(chain.node_ids) - 1
        if chain.depth != expected_depth:
            issues.append(
                _issue(
                    "depth_mismatch",
                    "ExplanationChain.depth must equal len(node_ids) - 1.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_explanation_summary(
    summary: ExplanationSummary | None,
) -> ValidationResult:
    """Validate an :class:`ExplanationSummary`: counts non-negative."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    for name in (
        "node_count",
        "edge_count",
        "chain_count",
        "reference_count",
        "maximum_depth",
    ):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue("negative_count", f"ExplanationSummary.{name} must be non-negative.")
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: ExplanationSummary, computed: ExplanationSummary) -> bool:
    return (
        stored.explanation_id == computed.explanation_id
        and stored.root_reference == computed.root_reference
        and stored.node_count == computed.node_count
        and stored.edge_count == computed.edge_count
        and stored.chain_count == computed.chain_count
        and stored.reference_count == computed.reference_count
        and stored.maximum_depth == computed.maximum_depth
    )


def validate_explanation(explanation: Explanation | None) -> ValidationResult:
    """Validate an :class:`Explanation`: identity, graph, chains, summary."""
    if explanation is None:
        return ValidationResult.fail(
            _issue("missing_explanation", "Explanation must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not explanation.explanation_id or not explanation.explanation_id.startswith(
        "explanation_"
    ):
        issues.append(
            _issue(
                "invalid_explanation_id",
                "explanation_id must be an 'explanation_' id.",
            )
        )

    if normalize_reference(explanation.root_reference):
        expected = _canonical_explanation_id(
            explanation.root_reference, schema_version=explanation.schema_version
        )
        if explanation.explanation_id != expected:
            issues.append(
                _issue(
                    "explanation_id_mismatch",
                    f"explanation_id {explanation.explanation_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    node_ids: set[str] = set()
    node_refs: set[str] = set()
    for i, node in enumerate(explanation.nodes):
        node_result = validate_explanation_node(node)
        for issue in node_result.issues:
            issues.append(_issue(issue.code, f"Node {i}: {issue.message}"))
        if node.node_id in node_ids:
            issues.append(
                _issue("duplicate_node_id", f"Duplicate node_id {node.node_id!r}.")
            )
        node_ids.add(node.node_id)
        node_refs.add(node.reference)

    # Root consistency.
    if explanation.root_node_id:
        if explanation.root_node_id not in node_ids:
            issues.append(
                _issue(
                    "unknown_root_node",
                    "root_node_id must reference an existing node.",
                )
            )
        else:
            root_node = next(
                node for node in explanation.nodes if node.node_id == explanation.root_node_id
            )
            if root_node.reference != explanation.root_reference:
                issues.append(
                    _issue(
                        "root_reference_mismatch",
                        "The root node's reference must equal root_reference.",
                    )
                )
    elif node_ids:
        issues.append(
            _issue("missing_root_node", "An explanation with nodes requires a root_node_id.")
        )

    edge_ids: set[str] = set()
    for i, edge in enumerate(explanation.edges):
        edge_result = validate_explanation_edge(edge)
        for issue in edge_result.issues:
            issues.append(_issue(issue.code, f"Edge {i}: {issue.message}"))
        if edge.edge_id in edge_ids:
            issues.append(
                _issue("duplicate_edge_id", f"Duplicate edge_id {edge.edge_id!r}.")
            )
        edge_ids.add(edge.edge_id)
        if edge.source_node_id not in node_ids:
            issues.append(
                _issue(
                    "edge_unknown_source",
                    f"Edge {edge.edge_id!r} references unknown source node.",
                )
            )
        if edge.target_node_id not in node_ids:
            issues.append(
                _issue(
                    "edge_unknown_target",
                    f"Edge {edge.edge_id!r} references unknown target node.",
                )
            )
        if edge.source_node_id == edge.target_node_id:
            issues.append(
                _issue("self_loop", f"Edge {edge.edge_id!r} is a self-loop.")
            )

    # Acyclic graph.
    if node_ids and _graph_has_cycle(node_ids, explanation.edges):
        issues.append(
            _issue("graph_cycle", "Explanation edges must not form a cycle.")
        )

    # Reference ledger integrity and traceability (no opaque reasoning).
    reference_ids: set[str] = set()
    reference_refs: set[str] = set()
    for i, reference in enumerate(explanation.references):
        reference_result = validate_explanation_reference(reference)
        for issue in reference_result.issues:
            issues.append(_issue(issue.code, f"Reference {i}: {issue.message}"))
        if reference.reference_id in reference_ids:
            issues.append(
                _issue(
                    "duplicate_reference_id",
                    f"Duplicate reference_id {reference.reference_id!r}.",
                )
            )
        reference_ids.add(reference.reference_id)
        reference_refs.add(reference.reference)

    untraceable = sorted(node_refs - reference_refs)
    if untraceable:
        issues.append(
            _issue(
                "untraceable_nodes",
                f"Node references missing from the reference ledger: {untraceable}.",
            )
        )

    # Chain consistency.
    computed_chains = compute_chains(explanation)
    if computed_chains != explanation.chains:
        issues.append(
            _issue(
                "chains_inconsistent",
                "Explanation.chains must match the derived chains.",
            )
        )
    chain_ids: set[str] = set()
    for i, chain in enumerate(explanation.chains):
        chain_result = validate_explanation_chain(chain)
        for issue in chain_result.issues:
            issues.append(_issue(issue.code, f"Chain {i}: {issue.message}"))
        if chain.chain_id in chain_ids:
            issues.append(
                _issue("duplicate_chain_id", f"Duplicate chain_id {chain.chain_id!r}.")
            )
        chain_ids.add(chain.chain_id)
        for node_id in chain.node_ids:
            if node_id not in node_ids:
                issues.append(
                    _issue(
                        "chain_unknown_node",
                        f"Chain references unknown node {node_id!r}.",
                    )
                )

    # Summary consistency.
    computed_summary = compute_summary(explanation)
    if not _summary_fields_match(explanation.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Explanation.summary must match the derived summary.",
            )
        )
    summary_result = validate_explanation_summary(explanation.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
