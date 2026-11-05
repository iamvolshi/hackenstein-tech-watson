"""Tests for the explanation package — exports and integration."""

from __future__ import annotations

import erie.explanation as explanation_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(explanation_pkg, "ExplanationIdentity")
        assert hasattr(explanation_pkg, "canonical_explanation_id")
        assert hasattr(explanation_pkg, "explanation_identity")
        assert hasattr(explanation_pkg, "is_explanation_id")
        assert hasattr(explanation_pkg, "EXPLANATION_PREFIX")
        assert hasattr(explanation_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(explanation_pkg, "Explanation")
        assert hasattr(explanation_pkg, "ExplanationNode")
        assert hasattr(explanation_pkg, "ExplanationNodeKind")
        assert hasattr(explanation_pkg, "ExplanationEdge")
        assert hasattr(explanation_pkg, "ExplanationEdgeKind")
        assert hasattr(explanation_pkg, "ExplanationReference")
        assert hasattr(explanation_pkg, "ExplanationChain")
        assert hasattr(explanation_pkg, "ExplanationSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(explanation_pkg, "create_explanation")
        assert hasattr(explanation_pkg, "create_identity")
        assert hasattr(explanation_pkg, "add_node")
        assert hasattr(explanation_pkg, "add_reference")
        assert hasattr(explanation_pkg, "add_edge")
        assert hasattr(explanation_pkg, "derive_chains")
        assert hasattr(explanation_pkg, "derive_summary")
        assert hasattr(explanation_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(explanation_pkg, "ValidationIssue")
        assert hasattr(explanation_pkg, "ValidationResult")
        assert hasattr(explanation_pkg, "validate_explanation")
        assert hasattr(explanation_pkg, "validate_explanation_node")
        assert hasattr(explanation_pkg, "validate_explanation_edge")
        assert hasattr(explanation_pkg, "compute_chains")
        assert hasattr(explanation_pkg, "compute_summary")

    def test_contract_exports(self) -> None:
        assert hasattr(explanation_pkg, "ExplanationEngine")
        assert hasattr(explanation_pkg, "ExplanationRepository")
        assert hasattr(explanation_pkg, "ExplanationValidator")
        assert hasattr(explanation_pkg, "ExplanationIdentityProvider")
        assert hasattr(explanation_pkg, "create_explanation_for_root")
        assert hasattr(explanation_pkg, "get_explanation")
        assert hasattr(explanation_pkg, "upsert_explanation")

    def test_exception_exports(self) -> None:
        assert hasattr(explanation_pkg, "ExplanationError")
        assert hasattr(explanation_pkg, "ExplanationValidationError")
        assert hasattr(explanation_pkg, "ExplanationIdentityError")
        assert hasattr(explanation_pkg, "ExplanationCompositionError")
        assert hasattr(explanation_pkg, "ExplanationNotFoundError")


class TestIntegration:
    def test_decision_explained(self) -> None:
        from erie.decision import (
            DecisionChoice,
            DecisionType,
            create_decision,
        )
        from erie.explanation import (
            add_edge,
            create_explanation,
            derive_chains,
            validate,
        )
        from erie.explanation.models import (
            ExplanationEdge,
            ExplanationEdgeKind,
            ExplanationNode,
            ExplanationNodeKind,
        )

        # Record a decision, then explain it.
        decision = create_decision(
            DecisionChoice(
                choice_id="choice_1",
                decision_type=DecisionType.SELECT_STRATEGY,
                selected_reference="strategy_1",
                rationale="Highest score.",
            )
        )

        explanation = create_explanation(
            decision.decision_id,
            nodes=(
                ExplanationNode(
                    node_id="n_decision",
                    kind=ExplanationNodeKind.DECISION,
                    reference=decision.decision_id,
                ),
                ExplanationNode(
                    node_id="n_strategy",
                    kind=ExplanationNodeKind.STRATEGY,
                    reference="strategy_1",
                ),
                ExplanationNode(
                    node_id="n_evidence",
                    kind=ExplanationNodeKind.EVIDENCE,
                    reference="evidence_1",
                ),
            ),
        )
        explanation = add_edge(
            explanation,
            ExplanationEdge(
                edge_id="e1",
                source_node_id="n_decision",
                target_node_id="n_strategy",
                kind=ExplanationEdgeKind.SELECTED_BY,
            ),
        )
        explanation = add_edge(
            explanation,
            ExplanationEdge(
                edge_id="e2",
                source_node_id="n_strategy",
                target_node_id="n_evidence",
                kind=ExplanationEdgeKind.DERIVES_FROM,
            ),
        )

        chains = derive_chains(explanation)
        assert any(
            chain.node_ids == ("n_decision", "n_strategy", "n_evidence")
            for chain in chains
        )
        assert explanation.summary.node_count == 3
        assert explanation.summary.edge_count == 2
        assert explanation.summary.maximum_depth == 2
        assert validate(explanation).valid

        # Every node is traceable to an engine reference.
        assert len(explanation.references) >= len(explanation.nodes)
