"""Tests for the governance package — exports and integration."""

from __future__ import annotations

import erie.governance as governance_pkg


class TestPackageExports:
    def test_identity_exports(self) -> None:
        assert hasattr(governance_pkg, "GovernanceIdentity")
        assert hasattr(governance_pkg, "canonical_governance_id")
        assert hasattr(governance_pkg, "is_governance_id")
        assert hasattr(governance_pkg, "is_runtime_id")
        assert hasattr(governance_pkg, "is_session_id")
        assert hasattr(governance_pkg, "is_capability_id")
        assert hasattr(governance_pkg, "GOVERNANCE_PREFIX")
        assert hasattr(governance_pkg, "SCHEMA_VERSION")

    def test_model_exports(self) -> None:
        assert hasattr(governance_pkg, "Governance")
        assert hasattr(governance_pkg, "GovernanceRule")
        assert hasattr(governance_pkg, "GovernanceScope")
        assert hasattr(governance_pkg, "GovernanceDecision")
        assert hasattr(governance_pkg, "GovernancePolicy")
        assert hasattr(governance_pkg, "GovernanceState")
        assert hasattr(governance_pkg, "GovernanceSummary")

    def test_lifecycle_exports(self) -> None:
        assert hasattr(governance_pkg, "create_governance")
        assert hasattr(governance_pkg, "create_identity")
        assert hasattr(governance_pkg, "add_rule")
        assert hasattr(governance_pkg, "add_policy")
        assert hasattr(governance_pkg, "record_decision")
        assert hasattr(governance_pkg, "change_state")
        assert hasattr(governance_pkg, "derive_summary")
        assert hasattr(governance_pkg, "validate")

    def test_validation_exports(self) -> None:
        assert hasattr(governance_pkg, "ValidationIssue")
        assert hasattr(governance_pkg, "ValidationResult")
        assert hasattr(governance_pkg, "validate_governance")
        assert hasattr(governance_pkg, "validate_governance_rule")
        assert hasattr(governance_pkg, "validate_governance_policy")
        assert hasattr(governance_pkg, "validate_governance_decision")

    def test_contract_exports(self) -> None:
        assert hasattr(governance_pkg, "GovernanceRegistry")
        assert hasattr(governance_pkg, "GovernanceRepository")
        assert hasattr(governance_pkg, "GovernanceValidator")
        assert hasattr(governance_pkg, "GovernanceIdentityProvider")
        assert hasattr(governance_pkg, "create_governance_for_runtime")
        assert hasattr(governance_pkg, "get_governance")
        assert hasattr(governance_pkg, "upsert_governance")

    def test_exception_exports(self) -> None:
        assert hasattr(governance_pkg, "GovernanceError")
        assert hasattr(governance_pkg, "GovernanceValidationError")
        assert hasattr(governance_pkg, "GovernanceIdentityError")
        assert hasattr(governance_pkg, "GovernanceCompositionError")
        assert hasattr(governance_pkg, "GovernanceNotFoundError")


class TestIntegration:
    def test_full_governance_flow(self) -> None:
        from erie.capability import CapabilityKind, create_capability
        from erie.governance import (
            add_policy,
            add_rule,
            change_state,
            create_governance,
            derive_summary,
            record_decision,
            validate,
        )
        from erie.governance.models import (
            GovernanceDecision,
            GovernanceDecisionKind,
            GovernancePolicy,
            GovernanceRule,
            GovernanceRuleKind,
            GovernanceScope,
            GovernanceState,
        )

        capability = create_capability(
            "evidence_evaluation",
            CapabilityKind.EVIDENCE_EVALUATION,
        )

        governance = create_governance(
            "runtime_1",
            "compliance",
            capability_id=capability.capability_id,
        )
        governance = add_rule(
            governance,
            GovernanceRule(
                "r_approval",
                GovernanceRuleKind.APPROVAL_REQUIRED,
                GovernanceScope.DELEGATION,
            ),
        )
        governance = add_rule(
            governance,
            GovernanceRule(
                "r_owner",
                GovernanceRuleKind.SINGLE_OWNER,
                GovernanceScope.OBJECTIVE,
            ),
        )
        governance = add_policy(
            governance,
            GovernancePolicy("p_review", "review_policy", ("r_approval", "r_owner")),
        )
        governance = record_decision(
            governance,
            GovernanceDecision(
                "d_1",
                GovernanceDecisionKind.APPROVED,
                GovernanceScope.DELEGATION,
                "delegation_1",
            ),
        )
        governance = change_state(governance, GovernanceState.ACTIVE)

        assert validate(governance).valid
        assert governance.summary.rule_count == 2
        assert governance.summary.active_rule_count == 2
        assert governance.summary.policy_count == 1
        assert governance.summary.decision_count == 1
        assert governance.summary.current_state == GovernanceState.ACTIVE

        summary = derive_summary(governance)
        assert summary == governance.summary

        # Governance defines policy only — nothing is enforced or executed.
        assert capability.capability_id.startswith("capability_")
        assert governance.state.value == "active"
