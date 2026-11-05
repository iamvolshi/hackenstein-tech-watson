"""Tests for explanation models — immutability, bounds, construction."""

from __future__ import annotations

import pytest

from erie.explanation.models import (
    Explanation,
    ExplanationChain,
    ExplanationEdge,
    ExplanationEdgeKind,
    ExplanationNode,
    ExplanationNodeKind,
    ExplanationReference,
    ExplanationSummary,
)


class TestExplanationNode:
    def test_construct(self) -> None:
        node = ExplanationNode(
            node_id="n_1",
            kind=ExplanationNodeKind.EVIDENCE,
            reference="evidence_1",
        )
        assert node.kind == ExplanationNodeKind.EVIDENCE
        assert node.reference == "evidence_1"

    def test_rejects_empty_node_id(self) -> None:
        with pytest.raises(ValueError, match="node_id is required"):
            ExplanationNode(node_id="", kind=ExplanationNodeKind.CLAIM, reference="r1")

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ExplanationNode(node_id="n1", kind="bogus", reference="r1")  # type: ignore[arg-type]

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            ExplanationNode(node_id="n1", kind=ExplanationNodeKind.CLAIM, reference="")

    def test_frozen(self) -> None:
        node = ExplanationNode(node_id="n1", kind=ExplanationNodeKind.CLAIM, reference="r1")
        with pytest.raises(AttributeError):
            node.reference = "r2"  # type: ignore[misc]


class TestExplanationEdge:
    def test_construct(self) -> None:
        edge = ExplanationEdge(
            edge_id="e1",
            source_node_id="n_evidence",
            target_node_id="n_claim",
            kind=ExplanationEdgeKind.SUPPORTS,
        )
        assert edge.kind == ExplanationEdgeKind.SUPPORTS

    def test_rejects_empty_source(self) -> None:
        with pytest.raises(ValueError, match="source_node_id is required"):
            ExplanationEdge(
                edge_id="e1",
                source_node_id="",
                target_node_id="n_claim",
                kind=ExplanationEdgeKind.SUPPORTS,
            )

    def test_rejects_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            ExplanationEdge(
                edge_id="e1",
                source_node_id="a",
                target_node_id="b",
                kind="bogus",  # type: ignore[arg-type]
            )

    def test_frozen(self) -> None:
        edge = ExplanationEdge(
            edge_id="e1",
            source_node_id="a",
            target_node_id="b",
            kind=ExplanationEdgeKind.REFERENCES,
        )
        with pytest.raises(AttributeError):
            edge.kind = ExplanationEdgeKind.SUPPORTS  # type: ignore[misc]


class TestExplanationReference:
    def test_construct(self) -> None:
        reference = ExplanationReference(
            reference_id="ref_1",
            kind=ExplanationNodeKind.STRATEGY,
            reference="strategy_1",
        )
        assert reference.reference == "strategy_1"

    def test_rejects_empty_reference_id(self) -> None:
        with pytest.raises(ValueError, match="reference_id is required"):
            ExplanationReference(
                reference_id="", kind=ExplanationNodeKind.CLAIM, reference="r1"
            )

    def test_rejects_empty_reference(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            ExplanationReference(
                reference_id="r1", kind=ExplanationNodeKind.CLAIM, reference=""
            )

    def test_frozen(self) -> None:
        reference = ExplanationReference(
            reference_id="r1", kind=ExplanationNodeKind.CLAIM, reference="x"
        )
        with pytest.raises(AttributeError):
            reference.reference = "y"  # type: ignore[misc]


class TestExplanationChain:
    def test_construct(self) -> None:
        chain = ExplanationChain(
            chain_id="chain_1",
            node_ids=("a", "b", "c"),
            depth=2,
        )
        assert chain.depth == 2

    def test_rejects_empty_node_ids(self) -> None:
        with pytest.raises(ValueError, match="must not be empty"):
            ExplanationChain(chain_id="c1", node_ids=())

    def test_rejects_negative_depth(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ExplanationChain(chain_id="c1", node_ids=("a",), depth=-1)

    def test_frozen(self) -> None:
        chain = ExplanationChain(chain_id="c1", node_ids=("a",))
        with pytest.raises(AttributeError):
            chain.depth = 1  # type: ignore[misc]


class TestExplanationSummary:
    def test_defaults(self) -> None:
        summary = ExplanationSummary()
        assert summary.node_count == 0
        assert summary.maximum_depth == 0

    def test_rejects_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ExplanationSummary(node_count=-1)

    def test_frozen(self) -> None:
        summary = ExplanationSummary()
        with pytest.raises(AttributeError):
            summary.node_count = 3  # type: ignore[misc]


class TestExplanation:
    def test_construct(self) -> None:
        explanation = Explanation(
            explanation_id="explanation_abc",
            root_reference="decision_1",
        )
        assert explanation.explanation_id == "explanation_abc"
        assert explanation.nodes == ()
        assert explanation.chains == ()

    def test_str(self) -> None:
        explanation = Explanation(
            explanation_id="explanation_abc",
            root_reference="decision_1",
        )
        assert str(explanation) == "explanation_abc"

    def test_frozen(self) -> None:
        explanation = Explanation(
            explanation_id="explanation_abc",
            root_reference="decision_1",
        )
        with pytest.raises(AttributeError):
            explanation.root_reference = "decision_2"  # type: ignore[misc]
