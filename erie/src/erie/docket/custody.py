"""ERIE Docket chain-of-custody traversal.

A custody chain is a computed, reference-only structural view of how a Docket
connects to its compilation inputs and downstream references:

    Source refs / Evidence refs / Parent Dockets
                        |
                       Docket
                        |
        Derived outputs / Unresolved refs

Traversal follows references. It never loads or judges evidence, sources, or
derived outputs — those are reference nodes only. The chain is a structural
graph, not a truth graph: no conclusions, no claims, no confidence, no scores,
no timestamps, no legal meaning.

Chains are computed, never stored. ``FileDocketRepository`` persists Dockets;
custody chains are derived views built on demand.

Parent lineage is traversed upward only (parent references are resolved
through a :class:`~erie.docket.repository.DocketRepository`). Missing parents
are preserved as explicit gaps in ``missing_docket_ids``, never invented and
never silently dropped. Cycles raise
:class:`~erie.docket.exceptions.DocketLineageCycleError` — corrupt lineage is
never walked forever.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from erie.docket.exceptions import (
    DocketLineageCycleError,
    DocketNotFoundError,
)
from erie.docket.models import Docket
from erie.docket.repository import DocketRepository
from erie.docket.validation import ValidationIssue, ValidationResult

__all__ = [
    "CustodyEdge",
    "CustodyEdgeKind",
    "CustodyNode",
    "CustodyNodeKind",
    "DocketCustodyChain",
    "build_docket_custody_chain",
    "build_docket_lineage_chain",
    "validate_docket_custody_chain",
]

_DOCKET_ID_PREFIX = "docket_"


class CustodyNodeKind(StrEnum):
    """What a custody chain node is."""

    SOURCE = "source"
    EVIDENCE = "evidence"
    DOCKET = "docket"
    DERIVED_OUTPUT = "derived_output"
    UNRESOLVED = "unresolved"


class CustodyEdgeKind(StrEnum):
    """What a custody chain edge records."""

    SOURCE_REFERENCED_BY_DOCKET = "source_referenced_by_docket"
    EVIDENCE_MEMBER_OF_DOCKET = "evidence_member_of_docket"
    PARENT_OF_DOCKET = "parent_of_docket"
    DOCKET_DERIVED_OUTPUT = "docket_derived_output"
    DOCKET_UNRESOLVED = "docket_unresolved"


@dataclass(frozen=True)
class CustodyNode:
    """A single reference node in a custody chain. Reference only, never content."""

    kind: CustodyNodeKind
    ref_id: str


@dataclass(frozen=True)
class CustodyEdge:
    """A single directed reference edge between custody nodes."""

    kind: CustodyEdgeKind
    from_node: CustodyNode
    to_node: CustodyNode


@dataclass(frozen=True)
class DocketCustodyChain:
    """An immutable, computed custody view of one or more Dockets.

    ``root_docket_id`` is the requested Docket; ``nodes``/``edges`` are the
    deterministic structural view; ``missing_docket_ids`` records parent
    references that could not be resolved during lineage traversal — explicit
    gaps, never invented parents.
    """

    root_docket_id: str
    nodes: tuple[CustodyNode, ...]
    edges: tuple[CustodyEdge, ...]
    missing_docket_ids: tuple[str, ...] = ()


def _node_key(node: CustodyNode) -> tuple[str, str]:
    return (node.kind.value, node.ref_id)


def _edge_key(edge: CustodyEdge) -> tuple[str, str, str, str, str]:
    return (
        edge.kind.value,
        *(
            edge.from_node.kind.value,
            edge.from_node.ref_id,
            edge.to_node.kind.value,
            edge.to_node.ref_id,
        ),
    )


def _merge(
    node_lists: list[list[CustodyNode]], edge_lists: list[list[CustodyEdge]]
) -> tuple[tuple[CustodyNode, ...], tuple[CustodyEdge, ...]]:
    """Concatenate node/edge groups, canonicalizing duplicates in first order."""
    nodes: list[CustodyNode] = []
    edges: list[CustodyEdge] = []
    seen_nodes: set[tuple[str, str]] = set()
    seen_edges: set[tuple[str, str, str, str, str]] = set()
    for node_list in node_lists:
        for node in node_list:
            node_key = _node_key(node)
            if node_key not in seen_nodes:
                seen_nodes.add(node_key)
                nodes.append(node)
    for edge_list in edge_lists:
        for edge in edge_list:
            edge_key = _edge_key(edge)
            if edge_key not in seen_edges:
                seen_edges.add(edge_key)
                edges.append(edge)
    return tuple(nodes), tuple(edges)


def _chain_parts(docket: Docket) -> tuple[list[CustodyNode], list[CustodyEdge]]:
    """Project one Docket into ordered, deduplicated chain parts."""
    root_node = CustodyNode(CustodyNodeKind.DOCKET, docket.docket_id)
    nodes: list[CustodyNode] = []
    edges: list[CustodyEdge] = []

    for source_id in sorted(docket.source_ids):
        node = CustodyNode(CustodyNodeKind.SOURCE, source_id)
        nodes.append(node)
        edges.append(
            CustodyEdge(
                CustodyEdgeKind.SOURCE_REFERENCED_BY_DOCKET, node, root_node
            )
        )
    for evidence_id in sorted(docket.member_evidence_ids):
        node = CustodyNode(CustodyNodeKind.EVIDENCE, evidence_id)
        nodes.append(node)
        edges.append(
            CustodyEdge(CustodyEdgeKind.EVIDENCE_MEMBER_OF_DOCKET, node, root_node)
        )
    if docket.parent_docket_id is not None:
        parent_node = CustodyNode(CustodyNodeKind.DOCKET, docket.parent_docket_id)
        nodes.append(parent_node)
        edges.append(
            CustodyEdge(CustodyEdgeKind.PARENT_OF_DOCKET, parent_node, root_node)
        )
    nodes.append(root_node)
    for output_id in sorted(docket.derived_output_ids):
        node = CustodyNode(CustodyNodeKind.DERIVED_OUTPUT, output_id)
        nodes.append(node)
        edges.append(
            CustodyEdge(CustodyEdgeKind.DOCKET_DERIVED_OUTPUT, root_node, node)
        )
    for unresolved_ref in sorted(docket.unresolved):
        node = CustodyNode(CustodyNodeKind.UNRESOLVED, unresolved_ref)
        nodes.append(node)
        edges.append(CustodyEdge(CustodyEdgeKind.DOCKET_UNRESOLVED, root_node, node))
    return nodes, edges


def build_docket_custody_chain(docket: Docket) -> DocketCustodyChain:
    """Project a single Docket into a deterministic custody chain.

    Reference-only: sources, evidence members, parent Docket, derived outputs,
    and unresolved references become nodes and edges around the root Docket.
    No content, no conclusions. Node and edge ordering is deterministic
    (source, evidence, parent, root, derived output, unresolved), and
    duplicates are canonicalized explicitly.
    """
    node_list, edge_list = _chain_parts(docket)
    nodes, edges = _merge([node_list], [edge_list])
    return DocketCustodyChain(
        root_docket_id=docket.docket_id, nodes=nodes, edges=edges
    )


def build_docket_lineage_chain(
    docket_id: str, repository: DocketRepository
) -> DocketCustodyChain:
    """Traverse parent lineage upward through a Docket repository.

    Loads the root Docket, includes its custody chain, then follows
    ``parent_docket_id`` upward, including each parent found. Stops when a
    parent reference is absent (``None``), recording the missing parent id
    explicitly in ``missing_docket_ids``. Traversal never loads evidence,
    sources, or derived outputs, never traverses children, and raises
    :class:`~erie.docket.exceptions.DocketNotFoundError` for a missing root.
    Cycles raise :class:`~erie.docket.exceptions.DocketLineageCycleError`.

    Chain order is deterministic: ancestors first (oldest context first),
    root last, so the chain reads from older custody context into the
    requested Docket.
    """
    root = repository.get(docket_id)
    if root is None:
        raise DocketNotFoundError(
            f"root Docket {docket_id!r} was not found in the repository."
        )

    ancestors: list[Docket] = []
    seen: set[str] = {root.docket_id}
    missing: list[str] = []
    current = root
    while current.parent_docket_id is not None:
        parent_id = current.parent_docket_id
        if parent_id in seen:
            raise DocketLineageCycleError(
                f"lineage cycle detected at parent Docket {parent_id!r}."
            )
        seen.add(parent_id)
        parent = repository.get(parent_id)
        if parent is None:
            missing.append(parent_id)
            break
        ancestors.append(parent)
        current = parent

    ordered = list(reversed(ancestors)) + [root]
    node_lists = [_chain_parts(docket)[0] for docket in ordered]
    edge_lists = [_chain_parts(docket)[1] for docket in ordered]
    nodes, edges = _merge(node_lists, edge_lists)

    missing_ids: list[str] = []
    for missing_id in missing:
        if missing_id not in missing_ids:
            missing_ids.append(missing_id)

    return DocketCustodyChain(
        root_docket_id=docket_id,
        nodes=nodes,
        edges=edges,
        missing_docket_ids=tuple(missing_ids),
    )


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def validate_docket_custody_chain(chain: DocketCustodyChain | None) -> ValidationResult:
    """Validate the structural invariants of a custody chain.

    Non-raising. Catches: empty root id, missing root Docket node, empty node
    refs, invalid node/edge kinds, edges referencing missing nodes, duplicate
    nodes/edges, and malformed missing-Docket ids. Existence of referenced
    evidence/source/output records is deliberately out of scope — that belongs
    to storage-aware traversal.
    """
    if chain is None:
        return ValidationResult.fail(
            _issue("missing_chain", "Custody chain must not be null.")
        )

    issues: list[ValidationIssue] = []

    root_id = str(chain.root_docket_id).strip()
    if not root_id:
        issues.append(
            _issue("empty_root_docket_id", "root_docket_id must not be empty.")
        )

    node_keys: set[tuple[str, str]] = set()
    for node in chain.nodes:
        if node.kind not in CustodyNodeKind:
            issues.append(
                _issue(
                    "invalid_node_kind",
                    f"custody node has invalid kind {node.kind!r}.",
                )
            )
        if not node.ref_id or not str(node.ref_id).strip():
            issues.append(
                _issue("empty_node_ref", "custody node ref_id must not be empty.")
            )
        node_key = (node.kind.value, node.ref_id)
        if node_key in node_keys:
            issues.append(
                _issue(
                    "duplicate_node",
                    f"duplicate custody node ({node.kind.value}, {node.ref_id!r}).",
                )
            )
        node_keys.add(node_key)

    if root_id and (CustodyNodeKind.DOCKET.value, root_id) not in node_keys:
        issues.append(
            _issue(
                "missing_root_node",
                f"custody chain has no root Docket node {root_id!r}.",
            )
        )

    edge_keys: set[tuple[str, str, str, str, str]] = set()
    for edge in chain.edges:
        if edge.kind not in CustodyEdgeKind:
            issues.append(
                _issue(
                    "invalid_edge_kind",
                    f"custody edge has invalid kind {edge.kind!r}.",
                )
            )
        from_key = _node_key(edge.from_node)
        to_key = _node_key(edge.to_node)
        if from_key not in node_keys:
            issues.append(
                _issue(
                    "edge_missing_from_node",
                    f"custody edge references missing node {from_key!r}.",
                )
            )
        if to_key not in node_keys:
            issues.append(
                _issue(
                    "edge_missing_to_node",
                    f"custody edge references missing node {to_key!r}.",
                )
            )
        edge_key = _edge_key(edge)
        if edge_key in edge_keys:
            issues.append(
                _issue(
                    "duplicate_edge",
                    f"duplicate custody edge {edge_key!r}.",
                )
            )
        edge_keys.add(edge_key)

    for missing_id in chain.missing_docket_ids:
        if not missing_id or not str(missing_id).strip():
            issues.append(
                _issue(
                    "empty_missing_docket_id",
                    "missing_docket_ids must not contain empty ids.",
                )
            )
        elif not str(missing_id).startswith(_DOCKET_ID_PREFIX):
            issues.append(
                _issue(
                    "malformed_missing_docket_id",
                    f"missing Docket id {missing_id!r} must use the "
                    f"'{_DOCKET_ID_PREFIX}' prefix.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))