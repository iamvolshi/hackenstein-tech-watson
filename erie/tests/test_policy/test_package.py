"""Tests for policy package — exports and integration."""

from __future__ import annotations

import erie.policy as policy_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(policy_pkg, "canonical_policy_id")
        assert hasattr(policy_pkg, "canonical_set_id")
        assert hasattr(policy_pkg, "normalize_policy_id")
        assert hasattr(policy_pkg, "policy_identity")
        assert hasattr(policy_pkg, "set_identity")

    def test_model_exports(self) -> None:
        assert hasattr(policy_pkg, "Policy")
        assert hasattr(policy_pkg, "PolicySet")
        assert hasattr(policy_pkg, "PolicyRule")
        assert hasattr(policy_pkg, "PolicyThreshold")
        assert hasattr(policy_pkg, "PolicyDecision")
        assert hasattr(policy_pkg, "PolicyDecisionResult")
        assert hasattr(policy_pkg, "PolicyResult")
        assert hasattr(policy_pkg, "PolicyArea")
        assert hasattr(policy_pkg, "ThresholdOperator")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(policy_pkg, "create_policy")
        assert hasattr(policy_pkg, "create_policy_set")
        assert hasattr(policy_pkg, "create_threshold")
        assert hasattr(policy_pkg, "create_policy_rule")
        assert hasattr(policy_pkg, "evaluate_policy")
        assert hasattr(policy_pkg, "evaluate_policy_set")
        assert hasattr(policy_pkg, "evaluate_rule")
        assert hasattr(policy_pkg, "apply_threshold")
        assert hasattr(policy_pkg, "add_rule")
        assert hasattr(policy_pkg, "add_threshold")
        assert hasattr(policy_pkg, "combine_policies")
        assert hasattr(policy_pkg, "validate")

    def test_contract_exports(self) -> None:
        assert hasattr(policy_pkg, "PolicyEngine")
        assert hasattr(policy_pkg, "PolicyRepository")
        assert hasattr(policy_pkg, "PolicyValidator")
        assert hasattr(policy_pkg, "PolicyIdentityProvider")
        assert hasattr(policy_pkg, "get_policy")
        assert hasattr(policy_pkg, "upsert_policy")

    def test_exception_exports(self) -> None:
        assert hasattr(policy_pkg, "PolicyError")
        assert hasattr(policy_pkg, "PolicyValidationError")
        assert hasattr(policy_pkg, "PolicyIdentityError")
        assert hasattr(policy_pkg, "PolicyEvaluationError")
        assert hasattr(policy_pkg, "PolicyCompositionError")


class TestIntegration:
    def test_full_lifecycle(self) -> None:
        from erie.policy import (
            PolicyArea,
            ThresholdOperator,
            add_rule,
            create_policy,
            create_policy_rule,
            create_threshold,
            evaluate_policy,
        )

        # Create a policy with thresholds and rules
        pol = create_policy(
            policy_id="integration-test",
            name="Integration Test Policy",
            version=1,
            thresholds=(create_threshold("min_confidence", 0.75, operator=ThresholdOperator.GE),),
        )

        # Add a rule
        rule = create_policy_rule(
            "evidence-rule",
            PolicyArea.EVIDENCE_SUFFICIENCY,
            thresholds=(create_threshold("evidence_count", 3, operator=ThresholdOperator.GE),),
        )
        pol = add_rule(pol, rule)

        # Evaluate
        def get_value(name: str):
            if name == "min_confidence":
                return 0.85
            if name == "evidence_count":
                return 5
            return None

        result = evaluate_policy(pol, None, get_value=get_value)

        assert result.overall == "pass"
        assert len(result.decisions) >= 1
        assert result.explanation != ""