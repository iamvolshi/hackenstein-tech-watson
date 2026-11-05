"""Lineage and ancestry tracking models for developmental provenance in ELLE."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Mapping, Optional

from elle._internal import (
    _freeze,
    _require_datetime,
    _require_mapping,
    _require_non_empty_str,
    _sequence,
)


@dataclass(frozen=True, kw_only=True)
class AncestryNode:
    """Immutable node representing an event, transformation, or derivation in provenance."""

    node_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    node_type: str
    parent_ids: tuple[str, ...] = ()
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        object.__setattr__(self, "parent_ids", _sequence(self.parent_ids, "parent_ids"))
        if any(not isinstance(parent_id, str) for parent_id in self.parent_ids):
            raise TypeError("parent_ids must contain strings")
        if any(not parent_id for parent_id in self.parent_ids):
            raise ValueError("parent_ids must contain non-empty identifiers")
        _require_non_empty_str(self.node_id, "node_id and node_type must be non-empty")
        _require_non_empty_str(self.node_type, "node_id and node_type must be non-empty")
        _require_datetime(self.created_at, "created_at must be a datetime")
        if not isinstance(self.metadata, MappingProxyType):
            _require_mapping(self.metadata, "metadata must be a mapping")
            object.__setattr__(self, "metadata", _freeze(self.metadata))


@dataclass(frozen=True, kw_only=True)
class ProvenanceTrace:
    """Immutable directed acyclic lineage trace recording developmental ancestry."""

    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    root_node_id: str
    current_node_id: str
    nodes: tuple[AncestryNode, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "nodes", _sequence(self.nodes, "nodes"))
        if any(not isinstance(node, AncestryNode) for node in self.nodes):
            raise TypeError("nodes must contain only AncestryNode instances")
        _require_non_empty_str(
            self.trace_id, "trace_id, root_node_id, and current_node_id must be non-empty"
        )
        _require_non_empty_str(
            self.root_node_id, "trace_id, root_node_id, and current_node_id must be non-empty"
        )
        _require_non_empty_str(
            self.current_node_id, "trace_id, root_node_id, and current_node_id must be non-empty"
        )
        if not self.verify_integrity():
            raise ValueError("ProvenanceTrace must be structurally valid")

    def get_node(self, node_id: str) -> Optional[AncestryNode]:
        """Find node by id."""
        for node in self.nodes:
            if node.node_id == node_id:
                return node
        return None

    def extend(
        self, node_type: str, metadata: Optional[Mapping[str, Any]] = None
    ) -> ProvenanceTrace:
        """Append a new derived node to the trace, returning a new immutable ProvenanceTrace."""
        if not self.verify_integrity():
            raise ValueError("Cannot extend an invalid provenance trace")
        if not node_type:
            raise ValueError("node_type must be non-empty")
        new_node = AncestryNode(
            node_type=node_type,
            parent_ids=(self.current_node_id,),
            metadata=MappingProxyType(dict(metadata or {})),
        )
        return ProvenanceTrace(
            trace_id=self.trace_id,
            root_node_id=self.root_node_id,
            current_node_id=new_node.node_id,
            nodes=(*self.nodes, new_node),
        )

    def verify_integrity(self) -> bool:
        """Verify unique nodes, a rooted acyclic graph, and a valid current node."""
        node_ids = {node.node_id for node in self.nodes}
        if len(node_ids) != len(self.nodes):
            return False
        if self.root_node_id not in node_ids:
            return False
        if self.current_node_id not in node_ids:
            return False
        by_id = {node.node_id: node for node in self.nodes}
        root = by_id[self.root_node_id]
        if root.parent_ids:
            return False
        if any(node.node_id != self.root_node_id and not node.parent_ids for node in self.nodes):
            return False
        for node in self.nodes:
            for parent_id in node.parent_ids:
                if parent_id not in node_ids or parent_id == node.node_id:
                    return False
        # Iterative three-color DFS over parent edges: encountering an
        # in-progress node again means a cycle. Iterative so long
        # developmental traces cannot hit the interpreter recursion limit.
        unvisited, in_progress, done = 0, 1, 2
        state = dict.fromkeys(node_ids, unvisited)
        for start_id in node_ids:
            if state[start_id] != unvisited:
                continue
            state[start_id] = in_progress
            stack: list[tuple[str, list[str]]] = [(start_id, list(by_id[start_id].parent_ids))]
            while stack:
                current_id, remaining = stack[-1]
                if remaining:
                    parent_id = remaining.pop()
                    if state[parent_id] == in_progress:
                        return False
                    if state[parent_id] == unvisited:
                        state[parent_id] = in_progress
                        stack.append((parent_id, list(by_id[parent_id].parent_ids)))
                else:
                    state[current_id] = done
                    stack.pop()
        # The current node must descend from the root.
        ancestors = {self.current_node_id}
        pending = [self.current_node_id]
        while pending:
            current = by_id[pending.pop()]
            for parent_id in current.parent_ids:
                if parent_id not in ancestors:
                    ancestors.add(parent_id)
                    pending.append(parent_id)
        return self.root_node_id in ancestors

    @classmethod
    def create_root(
        cls, root_type: str, metadata: Optional[Mapping[str, Any]] = None
    ) -> ProvenanceTrace:
        """Instantiate a new root provenance trace."""
        root_node = AncestryNode(
            node_type=root_type,
            parent_ids=(),
            metadata=MappingProxyType(dict(metadata or {})),
        )
        trace = cls(
            root_node_id=root_node.node_id,
            current_node_id=root_node.node_id,
            nodes=(root_node,),
        )
        return trace
