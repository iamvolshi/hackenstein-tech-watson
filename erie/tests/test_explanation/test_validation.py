"""Tests for explanation validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.explanation import create_explanation
from erie.explanation.identity import canonical_explanation_id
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
from erie.explanation.validation import (
    ValidationIssue,
    ValidationResult,
    validate_explanation,
    validate_explanation_chain,
    validate_explanation_edge,
    validate_explanation_identity,
    validate_explanation_node,
    validate_explanation_reference,
    validate_explanation_summary,
)


def _node(node_id: str = "n_root", reference: str = "decision_1") -> ExplanationNode:
    return ExplanationNode(
        node_id=node_id,
        kind=ExplanationNodeKind.DECISION,
        reference=reference,
    )


class TestValidationResult:
    def test_ok(self) -> None:
        result = ValidationResult.ok()
        assert result.valid
        assert bool(result)

    def test_fail(self) -> None:
        result = ValidationResult.fail(ValidationIssue(code="x", message="y"))
        assert not result.valid
        assert not bool(result)


class TestValidateIdentity:
    def test_valid(self) -> None:
        identity = ExplanationIdentity(
            explanation_id=canonical_explanation_id("decision_1"),
            root_reference="decision_1",
        )
        assert validate_explanation_identity(identity).valid

    def test_null(self) -> None:
        assert not validate_explanation_identity(None).valid

    def test_wrong_explanation_id(self) -> None:
        identity = ExplanationIdentity(
            explanation_id="explanation_wrong",
            root_reference="decision_1",
        )
        result = validate_explanation_identity(identity)
        assert not result.valid
        assert any(i.code == "explanation_id_mismatch" for i in result.issues)


class TestValidateNode:
    def test_valid(self) -> None:
        assert validate_explanation_node(_node()).valid

    def test_null(self) -> None:
        assert not validate_explanation_node(None).valid

    def test_empty_reference_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="reference is required"):
            ExplanationNode(
                node_id="n1", kind=ExplanationNodeKind.CLAIM, reference=""
            )


class TestValidateEdge:
    def test_valid(self) -> None:
        edge = ExplanationEdge(
            edge_id="e1",
            source_node_id="a",
            target_node_id="b",
            kind=ExplanationEdgeKind.SUPPORTS,
        )
        assert validate_explanation_edge(edge).valid

    def test_null(self) -> None:
        assert not validate_explanation_edge(None).valid

    def test_empty_target_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="target_node_id is required"):
            ExplanationEdge(
                edge_id="e1",
                source_node_id="a",
                target_node_id="",
                kind=ExplanationEdgeKind.SUPPORTS,
            )


class TestValidateReference:
    def test_valid(self) -> None:
        reference = ExplanationReference(
            reference_id="r1",
            kind=ExplanationNodeKind.STRATEGY,
            reference="strategy_1",
        )
        assert validate_explanation_reference(reference).valid

    def test_null(self) -> None:
        assert not validate_explanation_reference(None).valid


class TestValidateChain:
    def test_valid(self) -> None:
        chain = ExplanationChain(chain_id="c1", node_ids=("a", "b"), depth=1)
        assert validate_explanation_chain(chain).valid

    def test_null(self) -> None:
        assert not validate_explanation_chain(None).valid

    def test_depth_mismatch(self) -> None:
        chain = ExplanationChain(chain_id="c1", node_ids=("a", "b"), depth=2)
        result = validate_explanation_chain(chain)
        assert not result.valid
        assert any(i.code == "depth_mismatch" for i in result.issues)


class TestValidateSummary:
    def test_valid(self) -> None:
        summary = ExplanationSummary(node_count=3, edge_count=2, chain_count=1)
        assert validate_explanation_summary(summary).valid

    def test_negative_count_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            ExplanationSummary(maximum_depth=-1)


class TestValidateExplanation:
    def test_valid_created(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        assert validate_explanation(explanation).valid

    def test_null(self) -> None:
        assert not validate_explanation(None).valid

    def test_mismatched_explanation_id(self) -> None:
        explanation = Explanation(
            explanation_id="explanation_wrong",
            root_reference="decision_1",
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "explanation_id_mismatch" for i in result.issues)

    def test_unknown_root_node(self) -> None:
        explanation = Explanation(
            explanation_id=canonical_explanation_id("decision_1"),
            root_reference="decision_1",
            root_node_id="n_missing",
            nodes=(_node(),),
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "unknown_root_node" for i in result.issues)

    def test_root_reference_mismatch(self) -> None:
        explanation = Explanation(
            explanation_id=canonical_explanation_id("decision_1"),
            root_reference="decision_1",
            root_node_id="n_root",
            nodes=(_node(reference="decision_WRONG"),),
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "root_reference_mismatch" for i in result.issues)

    def test_duplicate_nodes(self) -> None:
        explanation = Explanation(
            explanation_id=canonical_explanation_id("decision_1"),
            root_reference="decision_1",
            root_node_id="n_root",
            nodes=(_node(), _node()),
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "duplicate_node_id" for i in result.issues)

    def test_edge_unknown_source(self) -> None:
        explanation = Explanation(
            explanation_id=canonical_explanation_id("decision_1"),
            root_reference="decision_1",
            root_node_id="n_root",
            nodes=(_node(),),
            edges=(
                ExplanationEdge(
                    edge_id="e1",
                    source_node_id="n_ghost",
                    target_node_id="n_root",
                    kind=ExplanationEdgeKind.SUPPORTS,
                ),
            ),
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "edge_unknown_source" for i in result.issues)

    def test_untraceable_nodes(self) -> None:
        explanation = Explanation(
            explanation_id=canonical_explanation_id("decision_1"),
            root_reference="decision_1",
            root_node_id="n_root",
            nodes=(_node(),),
            references=(),
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "untraceable_nodes" for i in result.issues)

    def test_chains_inconsistent(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        explanation = Explanation(
            explanation_id=explanation.explanation_id,
            root_reference=explanation.root_reference,
            root_node_id=explanation.root_node_id,
            nodes=explanation.nodes,
            edges=explanation.edges,
            references=explanation.references,
            chains=(ExplanationChain(chain_id="chain_x", node_ids=("n_other",), depth=0),),
            summary=explanation.summary,
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "chains_inconsistent" for i in result.issues)

    def test_summary_consistency(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        explanation = Explanation(
            explanation_id=explanation.explanation_id,
            root_reference=explanation.root_reference,
            root_node_id=explanation.root_node_id,
            nodes=explanation.nodes,
            edges=explanation.edges,
            references=explanation.references,
            chains=explanation.chains,
            summary=ExplanationSummary(),
        )
        result = validate_explanation(explanation)
        assert not result.valid
        assert any(i.code == "summary_consistency" for i in result.issues)
