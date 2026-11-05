"""Tests for ERIE-NEXT-006 — Docket chain-of-custody traversal.

Custody chains are computed, reference-only structural views: sources,
evidence members, parent Dockets, derived outputs, and unresolved references
become nodes and edges around the Docket. No content, no conclusions.
Lineage traversal follows parent references upward through a repository,
records missing parents explicitly, and detects cycles.
"""

from __future__ import annotations

from typing import Any

import pytest

import erie
from erie.docket import (
    CustodyEdge,
    CustodyEdgeKind,
    CustodyNode,
    CustodyNodeKind,
    Docket,
    DocketCustodyChain,
    DocketRepository,
    FileDocketRepository,
    build_docket_custody_chain,
    build_docket_lineage_chain,
    create_docket,
    validate_docket_custody_chain,
)
from erie.docket.exceptions import (
    DocketLineageCycleError,
    DocketNotFoundError,
    DocketTraversalError,
)

EVIDENCE_A = "canonical_aaa"
EVIDENCE_B = "canonical_bbb"
EVIDENCE_C = "canonical_ccc"

EVENT_CONTENT = "The contract was signed on June 4."
OUTPUT_TEXT = "The timeline was established."


def _raw_docket(**kwargs: Any) -> Docket:
    """Build a Docket bypassing ``__post_init__`` bounds checks."""
    fields: dict[str, Any] = {
        "docket_id": "docket_x",
        "target": "t",
        "member_evidence_ids": (),
        "source_ids": (),
        "retrieval_context_id": None,
        "parent_docket_id": None,
        "unresolved": (),
        "derived_output_ids": (),
        "revision": 1,
    }
    fields.update(kwargs)
    raw = object.__new__(Docket)
    for name, value in fields.items():
        object.__setattr__(raw, name, value)
    return raw


def _single_docket() -> Docket:
    return create_docket(
        "establish timeline",
        (EVIDENCE_C, EVIDENCE_A, EVIDENCE_B),
        source_ids=("source_y", "source_x"),
        parent_docket_id="docket_0000000000000001",
        unresolved=("exact date unknown",),
        derived_output_ids=("answer_1", "report_2"),
    )


class TestSingleDocketChain:
    def test_single_docket_chain_includes_root_docket_node(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        chain = build_docket_custody_chain(docket)
        assert chain.root_docket_id == docket.docket_id
        assert (CustodyNodeKind.DOCKET, docket.docket_id) in [
            (n.kind, n.ref_id) for n in chain.nodes
        ]

    def test_source_ids_become_source_to_docket_edges(self) -> None:
        docket = _single_docket()
        chain = build_docket_custody_chain(docket)
        source_edges = [
            e
            for e in chain.edges
            if e.kind is CustodyEdgeKind.SOURCE_REFERENCED_BY_DOCKET
        ]
        assert [e.from_node.ref_id for e in source_edges] == ["source_x", "source_y"]
        assert all(e.to_node.ref_id == docket.docket_id for e in source_edges)

    def test_evidence_ids_become_evidence_to_docket_edges(self) -> None:
        docket = _single_docket()
        chain = build_docket_custody_chain(docket)
        evidence_edges = [
            e
            for e in chain.edges
            if e.kind is CustodyEdgeKind.EVIDENCE_MEMBER_OF_DOCKET
        ]
        assert [e.from_node.ref_id for e in evidence_edges] == [
            EVIDENCE_A,
            EVIDENCE_B,
            EVIDENCE_C,
        ]
        assert all(e.to_node.ref_id == docket.docket_id for e in evidence_edges)

    def test_parent_docket_id_becomes_parent_to_docket_edge(self) -> None:
        docket = _single_docket()
        chain = build_docket_custody_chain(docket)
        parent_edges = [
            e for e in chain.edges if e.kind is CustodyEdgeKind.PARENT_OF_DOCKET
        ]
        assert len(parent_edges) == 1
        assert parent_edges[0].from_node.ref_id == "docket_0000000000000001"
        assert parent_edges[0].from_node.kind is CustodyNodeKind.DOCKET
        assert parent_edges[0].to_node.ref_id == docket.docket_id

    def test_derived_output_ids_become_docket_to_output_edges(self) -> None:
        docket = _single_docket()
        chain = build_docket_custody_chain(docket)
        output_edges = [
            e for e in chain.edges if e.kind is CustodyEdgeKind.DOCKET_DERIVED_OUTPUT
        ]
        assert [e.to_node.ref_id for e in output_edges] == ["answer_1", "report_2"]
        assert all(e.from_node.ref_id == docket.docket_id for e in output_edges)

    def test_unresolved_refs_become_docket_to_unresolved_edges(self) -> None:
        docket = _single_docket()
        chain = build_docket_custody_chain(docket)
        unresolved_edges = [
            e for e in chain.edges if e.kind is CustodyEdgeKind.DOCKET_UNRESOLVED
        ]
        assert [e.to_node.ref_id for e in unresolved_edges] == ["exact date unknown"]
        assert all(e.from_node.ref_id == docket.docket_id for e in unresolved_edges)

    def test_no_evidence_content_in_nodes_or_edges(self) -> None:
        docket = create_docket("establish timeline", (EVIDENCE_A,))
        chain = build_docket_custody_chain(docket)
        assert EVENT_CONTENT not in repr(chain.nodes)
        assert EVENT_CONTENT not in repr(chain.edges)
        assert not any("content" in f for f in CustodyNode.__dataclass_fields__)
        assert not any("content" in f for f in CustodyEdge.__dataclass_fields__)

    def test_no_output_content_in_nodes_or_edges(self) -> None:
        docket = create_docket(
            "establish timeline", (EVIDENCE_A,), derived_output_ids=("report_2",)
        )
        chain = build_docket_custody_chain(docket)
        assert OUTPUT_TEXT not in repr(chain.nodes)
        assert OUTPUT_TEXT not in repr(chain.edges)

    def test_node_ordering_is_deterministic(self) -> None:
        docket = _single_docket()
        first = build_docket_custody_chain(docket)
        second = build_docket_custody_chain(docket)
        assert first.nodes == second.nodes
        assert [n.kind for n in first.nodes] == [
            CustodyNodeKind.SOURCE,
            CustodyNodeKind.SOURCE,
            CustodyNodeKind.EVIDENCE,
            CustodyNodeKind.EVIDENCE,
            CustodyNodeKind.EVIDENCE,
            CustodyNodeKind.DOCKET,
            CustodyNodeKind.DOCKET,
            CustodyNodeKind.DERIVED_OUTPUT,
            CustodyNodeKind.DERIVED_OUTPUT,
            CustodyNodeKind.UNRESOLVED,
        ]
        assert first.nodes[6].ref_id == docket.docket_id

    def test_edge_ordering_is_deterministic(self) -> None:
        docket = _single_docket()
        first = build_docket_custody_chain(docket)
        second = build_docket_custody_chain(docket)
        assert first.edges == second.edges
        assert [e.kind for e in first.edges] == [
            CustodyEdgeKind.SOURCE_REFERENCED_BY_DOCKET,
            CustodyEdgeKind.SOURCE_REFERENCED_BY_DOCKET,
            CustodyEdgeKind.EVIDENCE_MEMBER_OF_DOCKET,
            CustodyEdgeKind.EVIDENCE_MEMBER_OF_DOCKET,
            CustodyEdgeKind.EVIDENCE_MEMBER_OF_DOCKET,
            CustodyEdgeKind.PARENT_OF_DOCKET,
            CustodyEdgeKind.DOCKET_DERIVED_OUTPUT,
            CustodyEdgeKind.DOCKET_DERIVED_OUTPUT,
            CustodyEdgeKind.DOCKET_UNRESOLVED,
        ]

    def test_duplicate_refs_are_canonicalized(self) -> None:
        docket = _raw_docket(
            docket_id="docket_0000000000000002",
            target="t",
            member_evidence_ids=(EVIDENCE_A, EVIDENCE_A),
            source_ids=("source_x", "source_x"),
        )
        chain = build_docket_custody_chain(docket)
        assert len([n for n in chain.nodes if n.kind is CustodyNodeKind.EVIDENCE]) == 1
        assert len([n for n in chain.nodes if n.kind is CustodyNodeKind.SOURCE]) == 1
        assert len(chain.edges) == 2
        assert validate_docket_custody_chain(chain).valid


class _MemoryRepository(DocketRepository):
    """Minimal in-memory double for corrupted-store traversal tests.

    ``FileDocketRepository`` re-validates identity on load, so it cannot hold
    a cycle — corrupt lineage can only arrive through a boundary that skips
    validation. This double represents exactly that corrupted store.
    """

    def __init__(self, dockets: list[Docket]) -> None:
        self._dockets = {d.docket_id: d for d in dockets}

    def save(self, docket: Docket) -> None:
        raise NotImplementedError("test double is read-only.")

    def get(self, docket_id: str) -> Docket | None:
        return self._dockets.get(docket_id)

    def list(self) -> tuple[Docket, ...]:
        return tuple(self._dockets.values())

    def list_for_target(self, target: str) -> tuple[Docket, ...]:
        return tuple(d for d in self.list() if d.target == target)


class TestLineageTraversal:
    def test_missing_root_docket_fails_clearly(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        with pytest.raises(DocketNotFoundError) as excinfo:
            build_docket_lineage_chain("docket_missing", repo)
        assert isinstance(excinfo.value, DocketTraversalError)
        assert "not found" in str(excinfo.value)

    def test_lineage_follows_parent_dockets(self, tmp_path: Any) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        grandparent = create_docket("establish timeline", (EVIDENCE_A,))
        parent = create_docket(
            "refine timeline",
            (EVIDENCE_A, EVIDENCE_B),
            parent_docket_id=grandparent.docket_id,
        )
        root = create_docket(
            "final timeline",
            (EVIDENCE_A, EVIDENCE_B, EVIDENCE_C),
            parent_docket_id=parent.docket_id,
        )
        for docket in (grandparent, parent, root):
            repo.save(docket)

        chain = build_docket_lineage_chain(root.docket_id, repo)
        assert chain.root_docket_id == root.docket_id
        docket_nodes = [
            n.ref_id for n in chain.nodes if n.kind is CustodyNodeKind.DOCKET
        ]
        assert docket_nodes == [grandparent.docket_id, parent.docket_id, root.docket_id]
        assert chain.nodes[-1].ref_id == root.docket_id
        assert chain.missing_docket_ids == ()
        parent_edges = [
            e for e in chain.edges if e.kind is CustodyEdgeKind.PARENT_OF_DOCKET
        ]
        assert {(e.from_node.ref_id, e.to_node.ref_id) for e in parent_edges} == {
            (grandparent.docket_id, parent.docket_id),
            (parent.docket_id, root.docket_id),
        }
        assert validate_docket_custody_chain(chain).valid

    def test_missing_parent_docket_is_recorded_explicitly(
        self, tmp_path: Any
    ) -> None:
        repo = FileDocketRepository(tmp_path / "dockets.json")
        root = create_docket(
            "refine timeline",
            (EVIDENCE_A, EVIDENCE_B),
            parent_docket_id="docket_0000000000000001",
        )
        repo.save(root)
        chain = build_docket_lineage_chain(root.docket_id, repo)
        assert chain.missing_docket_ids == ("docket_0000000000000001",)
        assert chain.nodes[-1].ref_id == root.docket_id
        parent_edges = [
            e for e in chain.edges if e.kind is CustodyEdgeKind.PARENT_OF_DOCKET
        ]
        assert [e.from_node.ref_id for e in parent_edges] == [
            "docket_0000000000000001"
        ]
        assert validate_docket_custody_chain(chain).valid

    def test_lineage_cycle_is_detected(self) -> None:
        a = _raw_docket(
            docket_id="docket_aaaa0000000000",
            target="target a",
            member_evidence_ids=(EVIDENCE_A,),
            parent_docket_id="docket_bbbb0000000000",
        )
        b = _raw_docket(
            docket_id="docket_bbbb0000000000",
            target="target b",
            member_evidence_ids=(EVIDENCE_B,),
            parent_docket_id="docket_aaaa0000000000",
        )
        repo = _MemoryRepository([a, b])
        with pytest.raises(DocketLineageCycleError) as excinfo:
            build_docket_lineage_chain(a.docket_id, repo)
        assert "cycle" in str(excinfo.value)
        assert isinstance(excinfo.value, DocketTraversalError)


class TestCustodyValidation:
    def test_edge_to_missing_node_is_caught(self) -> None:
        chain = DocketCustodyChain(
            root_docket_id="docket_0000000000000001",
            nodes=(CustodyNode(CustodyNodeKind.DOCKET, "docket_0000000000000001"),),
            edges=(
                CustodyEdge(
                    CustodyEdgeKind.EVIDENCE_MEMBER_OF_DOCKET,
                    CustodyNode(CustodyNodeKind.EVIDENCE, "canonical_aaa"),
                    CustodyNode(CustodyNodeKind.DOCKET, "docket_0000000000000001"),
                ),
            ),
        )
        result = validate_docket_custody_chain(chain)
        assert not result
        assert any(i.code == "edge_missing_from_node" for i in result.issues)

    def test_missing_root_docket_node_is_caught(self) -> None:
        chain = DocketCustodyChain(
            root_docket_id="docket_0000000000000001",
            nodes=(CustodyNode(CustodyNodeKind.SOURCE, "source_x"),),
            edges=(),
        )
        result = validate_docket_custody_chain(chain)
        assert not result
        assert any(i.code == "missing_root_node" for i in result.issues)

    def test_malformed_missing_docket_id_is_caught(self) -> None:
        chain = DocketCustodyChain(
            root_docket_id="docket_0000000000000001",
            nodes=(CustodyNode(CustodyNodeKind.DOCKET, "docket_0000000000000001"),),
            edges=(),
            missing_docket_ids=("not_a_docket",),
        )
        result = validate_docket_custody_chain(chain)
        assert not result
        assert any(i.code == "malformed_missing_docket_id" for i in result.issues)

    def test_duplicate_node_is_caught(self) -> None:
        chain = DocketCustodyChain(
            root_docket_id="docket_0000000000000001",
            nodes=(
                CustodyNode(CustodyNodeKind.DOCKET, "docket_0000000000000001"),
                CustodyNode(CustodyNodeKind.DOCKET, "docket_0000000000000001"),
            ),
            edges=(),
        )
        result = validate_docket_custody_chain(chain)
        assert not result
        assert any(i.code == "duplicate_node" for i in result.issues)

    def test_valid_chain_passes(self) -> None:
        docket = _single_docket()
        chain = build_docket_custody_chain(docket)
        result = validate_docket_custody_chain(chain)
        assert result.valid
        assert result.issues == ()


class TestComputedNotStored:
    def test_chain_is_computed_not_stored_in_file_repository(
        self, tmp_path: Any
    ) -> None:
        path = tmp_path / "dockets.json"
        repo = FileDocketRepository(path)
        docket = _single_docket()
        repo.save(docket)
        build_docket_custody_chain(docket)
        text = path.read_text(encoding="utf-8")
        assert "custody" not in text
        assert "nodes" not in text
        assert "edges" not in text
        assert FileDocketRepository(path).list() == (docket,)

    def test_top_level_package_exports_remain_untouched(self) -> None:
        assert not any("docket" in name.lower() for name in erie.__all__)
        assert not hasattr(erie, "Docket")