"""Tests for explanation lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.explanation import (
    add_edge,
    add_node,
    add_reference,
    create_explanation,
    create_identity,
    derive_chains,
    derive_summary,
    validate,
)
from erie.explanation.exceptions import (
    ExplanationCompositionError,
    ExplanationIdentityError,
    ExplanationValidationError,
)
from erie.explanation.identity import explanation_identity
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
from erie.explanation.validation import validate_explanation_identity


def _node(node_id: str, kind: ExplanationNodeKind, reference: str) -> ExplanationNode:
    return ExplanationNode(node_id=node_id, kind=kind, reference=reference)


class TestCreateIdentity:
    def test_deterministic(self) -> None:
        assert create_identity("decision_1") == create_identity("decision_1")

    def test_prefix(self) -> None:
        assert create_identity("decision_1").startswith("explanation_")

    def test_rejects_empty(self) -> None:
        with pytest.raises(ExplanationIdentityError, match="required"):
            create_identity("")


class TestCreateExplanation:
    def test_creates_root_node(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        assert explanation.root_reference == "decision_1"
        assert explanation.root_node_id == "node_root"
        assert len(explanation.nodes) == 1

    def test_deterministic(self) -> None:
        e1 = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        e2 = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        assert e1.explanation_id == e2.explanation_id
        assert e1.summary == e2.summary

    def test_rejects_empty_root(self) -> None:
        with pytest.raises(ExplanationCompositionError, match="root reference"):
            create_explanation("")

    def test_rejects_no_root_node(self) -> None:
        # nodes present but none reference the root, and no root_kind.
        explanation = Explanation(
            explanation_id="explanation_x",
            root_reference="decision_1",
            root_node_id="",
            nodes=(_node("n_other", ExplanationNodeKind.CLAIM, "claim_1"),),
        )
        with pytest.raises(ExplanationCompositionError, match="root"):
            create_explanation(
                "decision_1",
                nodes=explanation.nodes,
            )

    def test_uses_existing_root_node(self) -> None:
        explanation = create_explanation(
            "decision_1",
            nodes=(_node("n_decision", ExplanationNodeKind.DECISION, "decision_1"),),
        )
        assert explanation.root_node_id == "n_decision"

    def test_references_auto_ensured(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        assert any(r.reference == "decision_1" for r in explanation.references)
        assert explanation.summary.reference_count == len(explanation.references)


class TestSchemaVersionForwarding:
    def test_create_explanation_validate_with_schema_version_2(self) -> None:
        explanation_v2 = create_explanation(
            "decision_1", root_kind=ExplanationNodeKind.DECISION, schema_version=2
        )
        explanation_v1 = create_explanation(
            "decision_1", root_kind=ExplanationNodeKind.DECISION
        )
        assert explanation_v2.schema_version == 2
        assert explanation_v2.explanation_id != explanation_v1.explanation_id
        assert validate(explanation_v2).valid

    def test_identity_bundle_with_schema_version_2(self) -> None:
        identity = explanation_identity("decision_1", schema_version=2)
        assert identity.schema_version == 2
        assert validate_explanation_identity(identity).valid


class TestAddNode:
    def test_adds_node(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        updated = add_node(explanation, _node("n_claim", ExplanationNodeKind.CLAIM, "claim_1"))
        assert len(updated.nodes) == 2
        assert updated.summary.node_count == 2

    def test_replaces_existing(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        explanation = add_node(explanation, _node("n_claim", ExplanationNodeKind.CLAIM, "claim_1"))
        updated = add_node(explanation, _node("n_claim", ExplanationNodeKind.ENTITY, "entity_1"))
        assert len(updated.nodes) == 2
        target = next(n for n in updated.nodes if n.node_id == "n_claim")
        assert target.kind == ExplanationNodeKind.ENTITY

    def test_immutable(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        add_node(explanation, _node("n_claim", ExplanationNodeKind.CLAIM, "claim_1"))
        assert len(explanation.nodes) == 1


class TestAddReference:
    def test_adds_reference(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        updated = add_reference(
            explanation,
            ExplanationReference(
                reference_id="ref_policy",
                kind=ExplanationNodeKind.INVESTIGATION,
                reference="policy_1",
            ),
        )
        assert any(r.reference_id == "ref_policy" for r in updated.references)

    def test_deduplicates_by_id(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        ref = ExplanationReference(
            reference_id="ref_policy",
            kind=ExplanationNodeKind.INVESTIGATION,
            reference="policy_1",
        )
        explanation = add_reference(explanation, ref)
        updated = add_reference(explanation, ref)
        assert sum(1 for r in updated.references if r.reference_id == "ref_policy") == 1

    def test_immutable(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        count = len(explanation.references)
        add_reference(
            explanation,
            ExplanationReference(
                reference_id="ref_x",
                kind=ExplanationNodeKind.CLAIM,
                reference="claim_1",
            ),
        )
        assert len(explanation.references) == count


class TestAddEdge:
    def test_adds_edge(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        explanation = add_node(explanation, _node("n_claim", ExplanationNodeKind.CLAIM, "claim_1"))
        updated = add_edge(
            explanation,
            ExplanationEdge(
                edge_id="e1",
                source_node_id="node_root",
                target_node_id="n_claim",
                kind=ExplanationEdgeKind.DERIVES_FROM,
            ),
        )
        assert len(updated.edges) == 1
        assert updated.summary.edge_count == 1

    def test_rejects_unknown_source(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        with pytest.raises(ExplanationCompositionError, match="not a known node"):
            add_edge(
                explanation,
                ExplanationEdge(
                    edge_id="e1",
                    source_node_id="n_ghost",
                    target_node_id="node_root",
                    kind=ExplanationEdgeKind.SUPPORTS,
                ),
            )

    def test_rejects_cycle(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        explanation = add_node(explanation, _node("n_b", ExplanationNodeKind.CLAIM, "claim_1"))
        explanation = add_edge(
            explanation,
            ExplanationEdge(
                edge_id="e1",
                source_node_id="node_root",
                target_node_id="n_b",
                kind=ExplanationEdgeKind.SUPPORTS,
            ),
        )
        with pytest.raises(ExplanationValidationError, match="cycle"):
            add_edge(
                explanation,
                ExplanationEdge(
                    edge_id="e2",
                    source_node_id="n_b",
                    target_node_id="node_root",
                    kind=ExplanationEdgeKind.SUPPORTS,
                ),
            )

    def test_immutable(self) -> None:
        explanation = create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)
        explanation = add_node(explanation, _node("n_b", ExplanationNodeKind.CLAIM, "claim_1"))
        before = len(explanation.edges)
        add_edge(
            explanation,
            ExplanationEdge(
                edge_id="e1",
                source_node_id="node_root",
                target_node_id="n_b",
                kind=ExplanationEdgeKind.SUPPORTS,
            ),
        )
        assert len(explanation.edges) == before


class TestDeriveChains:
    def test_full_chain(self) -> None:
        explanation = _decision_chain()
        chains = derive_chains(explanation)
        assert any(
            chain.node_ids == (
                "n_decision",
                "n_strategy",
                "n_assessment",
                "n_reasoning",
                "n_claim",
                "n_evidence",
            )
            for chain in chains
        )

    def test_deterministic(self) -> None:
        explanation = _decision_chain()
        c1 = derive_chains(explanation)
        c2 = derive_chains(explanation)
        assert [(chain.node_ids, chain.depth) for chain in c1] == [
            (chain.node_ids, chain.depth) for chain in c2
        ]

    def test_sorted_by_depth(self) -> None:
        explanation = _decision_chain()
        chains = derive_chains(explanation)
        depths = [chain.depth for chain in chains]
        assert depths == sorted(depths)

    def test_rejects_none(self) -> None:
        with pytest.raises(ExplanationCompositionError, match="None"):
            derive_chains(None)  # type: ignore[arg-type]


class TestDeriveSummary:
    def test_derives_counts(self) -> None:
        explanation = _decision_chain()
        summary = derive_summary(explanation)
        assert isinstance(summary, ExplanationSummary)
        assert summary.node_count == 6
        assert summary.edge_count == 5
        assert summary.maximum_depth == 5
        assert summary.root_reference == "decision_1"

    def test_rejects_none(self) -> None:
        with pytest.raises(ExplanationCompositionError, match="None"):
            derive_summary(None)  # type: ignore[arg-type]


class TestValidateWrapper:
    def test_explanation(self) -> None:
        assert validate(create_explanation("decision_1", root_kind=ExplanationNodeKind.DECISION)).valid

    def test_none(self) -> None:
        assert not validate(None).valid

    def test_identity(self) -> None:
        identity = ExplanationIdentity(
            explanation_id=create_identity("decision_1"),
            root_reference="decision_1",
        )
        assert validate(identity).valid

    def test_node(self) -> None:
        assert validate(_node("n1", ExplanationNodeKind.CLAIM, "claim_1")).valid

    def test_chain(self) -> None:
        chain = ExplanationChain(chain_id="c1", node_ids=("a",), depth=0)
        assert validate(chain).valid


def _decision_chain() -> Explanation:
    explanation = create_explanation(
        "decision_1",
        nodes=(
            _node("n_decision", ExplanationNodeKind.DECISION, "decision_1"),
            _node("n_strategy", ExplanationNodeKind.STRATEGY, "strategy_1"),
            _node("n_assessment", ExplanationNodeKind.ASSESSMENT, "assessment_1"),
            _node("n_reasoning", ExplanationNodeKind.REASONING, "reasoning_1"),
            _node("n_claim", ExplanationNodeKind.CLAIM, "claim_1"),
            _node("n_evidence", ExplanationNodeKind.EVIDENCE, "evidence_1"),
        ),
    )
    edges = (
        ("e1", "n_decision", "n_strategy", ExplanationEdgeKind.SELECTED_BY),
        ("e2", "n_strategy", "n_assessment", ExplanationEdgeKind.DERIVES_FROM),
        ("e3", "n_assessment", "n_reasoning", ExplanationEdgeKind.PRODUCED_BY),
        ("e4", "n_reasoning", "n_claim", ExplanationEdgeKind.DERIVES_FROM),
        ("e5", "n_claim", "n_evidence", ExplanationEdgeKind.DERIVES_FROM),
    )
    for edge_id, source, target, kind in edges:
        explanation = add_edge(
            explanation,
            ExplanationEdge(
                edge_id=edge_id,
                source_node_id=source,
                target_node_id=target,
                kind=kind,
            ),
        )
    return explanation
