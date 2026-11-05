"""Tests for governance validation — invariants, integrity, consistency."""

from __future__ import annotations

from dataclasses import replace

import pytest

from erie.governance.identity import canonical_governance_id
from erie.governance.lifecycle import (
    add_policy,
    add_rule,
    create_governance,
    record_decision,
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
from erie.governance.validation import (
    ValidationResult,
    validate_governance,
    validate_governance_decision,
    validate_governance_identity,
    validate_governance_policy,
    validate_governance_rule,
    validate_governance_state,
    validate_governance_summary,
)


def make_rule(rule_id: str = "r1") -> GovernanceRule:
    return GovernanceRule(
        rule_id,
        GovernanceRuleKind.APPROVAL_REQUIRED,
        GovernanceScope.DELEGATION,
    )


def make_policy(rule_ids: tuple[str, ...] = ("r1",)) -> GovernancePolicy:
    return GovernancePolicy("p1", "policy_a", rule_ids)


def make_decision(decision_id: str = "d1") -> GovernanceDecision:
    return GovernanceDecision(
        decision_id,
        GovernanceDecisionKind.APPROVED,
        GovernanceScope.WORKFLOW,
        "workflow_1",
    )


def make_governance() -> object:
    gov = create_governance("runtime_1", "compliance")
    gov = add_rule(gov, make_rule())
    gov = add_policy(gov, make_policy())
    gov = record_decision(gov, make_decision())
    return gov


class TestRuleValidation:
    def test_valid(self) -> None:
        assert validate_governance_rule(make_rule()).valid

    def test_null(self) -> None:
        result = validate_governance_rule(None)
        assert not result.valid
        assert result.issues[0].code == "missing_rule"

    def test_missing_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernanceRule(
                "", GovernanceRuleKind.APPROVAL_REQUIRED, GovernanceScope.RUNTIME
            )

    def test_invalid_kind_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            GovernanceRule("r1", "bogus", GovernanceScope.RUNTIME)  # type: ignore[arg-type]

    def test_invalid_scope_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="scope"):
            GovernanceRule("r1", GovernanceRuleKind.SINGLE_OWNER, "bogus")  # type: ignore[arg-type]


class TestPolicyValidation:
    def test_valid(self) -> None:
        assert validate_governance_policy(make_policy()).valid

    def test_null(self) -> None:
        assert not validate_governance_policy(None).valid

    def test_missing_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernancePolicy("", "policy_a", ("r1",))

    def test_missing_name_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernancePolicy("p1", "", ("r1",))

    def test_no_rules_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="at least one"):
            GovernancePolicy("p1", "policy_a", ())

    def test_duplicate_rule_refs_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="duplicates"):
            GovernancePolicy("p1", "policy_a", ("r1", "r1"))


class TestDecisionValidation:
    def test_valid(self) -> None:
        assert validate_governance_decision(make_decision()).valid

    def test_null(self) -> None:
        assert not validate_governance_decision(None).valid

    def test_missing_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernanceDecision(
                "", GovernanceDecisionKind.APPROVED, GovernanceScope.WORKFLOW, "workflow_1"
            )

    def test_invalid_kind_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            GovernanceDecision(
                "d1", "bogus", GovernanceScope.WORKFLOW, "workflow_1"  # type: ignore[arg-type]
            )

    def test_missing_subject_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernanceDecision(
                "d1", GovernanceDecisionKind.APPROVED, GovernanceScope.WORKFLOW, ""
            )


class TestStateValidation:
    def test_valid(self) -> None:
        assert validate_governance_state(GovernanceState.ACTIVE).valid

    def test_null(self) -> None:
        assert not validate_governance_state(None).valid

    def test_invalid(self) -> None:
        result = validate_governance_state("bogus")  # type: ignore[arg-type]
        assert not result.valid
        assert result.issues[0].code == "invalid_state"


class TestSummaryValidation:
    def test_valid(self) -> None:
        assert validate_governance_summary(None).valid

    def test_invalid_state_raises_at_construction(self) -> None:
        from erie.governance.models import GovernanceSummary

        with pytest.raises(ValueError, match="invalid"):
            GovernanceSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_negative_count_raises_at_construction(self) -> None:
        from erie.governance.models import GovernanceSummary

        with pytest.raises(ValueError, match="non-negative"):
            GovernanceSummary(decision_count=-1)


class TestIdentityValidation:
    def test_valid_identity(self) -> None:
        from erie.governance.identity import governance_identity

        assert validate_governance_identity(
            governance_identity("runtime_1", "compliance")
        ).valid

    def test_null(self) -> None:
        assert not validate_governance_identity(None).valid

    def test_wrong_prefix(self) -> None:
        from erie.governance.models import GovernanceIdentity

        identity = GovernanceIdentity("runtime_x", "runtime_1", "compliance")
        result = validate_governance_identity(identity)
        assert any(i.code == "invalid_governance_id" for i in result.issues)

    def test_bad_runtime(self) -> None:
        from erie.governance.models import GovernanceIdentity

        identity = GovernanceIdentity(
            "governance_x", "agent_1", "compliance"
        )
        result = validate_governance_identity(identity)
        assert any(i.code == "invalid_runtime" for i in result.issues)

    def test_id_mismatch(self) -> None:
        from erie.governance.models import GovernanceIdentity

        identity = GovernanceIdentity(
            "governance_wrong", "runtime_1", "compliance"
        )
        result = validate_governance_identity(identity)
        assert any(i.code == "governance_id_mismatch" for i in result.issues)


class TestGovernanceValidation:
    def test_valid(self) -> None:
        result = validate_governance(make_governance())  # type: ignore[arg-type]
        assert isinstance(result, ValidationResult)
        assert result.valid

    def test_null(self) -> None:
        assert not validate_governance(None).valid

    def test_id_mismatch(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        result = validate_governance(replace(gov, governance_id="governance_wrong"))
        assert any(i.code == "governance_id_mismatch" for i in result.issues)

    def test_bad_session_reference(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        result = validate_governance(replace(gov, session_id="runtime_1"))
        assert any(i.code == "invalid_session" for i in result.issues)

    def test_bad_capability_reference(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        result = validate_governance(replace(gov, capability_id="agent_1"))
        assert any(i.code == "invalid_capability" for i in result.issues)

    def test_missing_policy_name(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        result = validate_governance(replace(gov, policy_name=""))
        assert any(i.code == "missing_policy_name" for i in result.issues)

    def test_duplicate_rule(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        duplicated = gov.rules + (gov.rules[0],)
        result = validate_governance(replace(gov, rules=duplicated))
        assert any(i.code == "duplicate_rule_id" for i in result.issues)

    def test_unresolved_policy_rule(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        bad_policy = replace(gov.policies[0], rule_ids=("r_missing",))
        result = validate_governance(replace(gov, policies=(bad_policy,)))
        assert any(i.code == "policy_rule_unresolved" for i in result.issues)

    def test_duplicate_policy_name(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        second = GovernancePolicy("p2", gov.policies[0].name, ("r1",))
        result = validate_governance(replace(gov, policies=gov.policies + (second,)))
        assert any(i.code == "duplicate_policy_name" for i in result.issues)

    def test_duplicate_decision(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        duplicated = gov.decisions + (gov.decisions[0],)
        result = validate_governance(replace(gov, decisions=duplicated))
        assert any(i.code == "duplicate_decision_id" for i in result.issues)

    def test_summary_inconsistency(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        stale = replace(gov.summary, rule_count=999)
        result = validate_governance(replace(gov, summary=stale))
        assert any(i.code == "summary_consistency" for i in result.issues)

    def test_stale_state_in_summary(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        stale = replace(gov.summary, current_state=GovernanceState.RETIRED)
        result = validate_governance(replace(gov, summary=stale))
        assert any(i.code == "summary_consistency" for i in result.issues)

    def test_canonical_id_reproducible(self) -> None:
        gov = make_governance()  # type: ignore[assignment]
        assert gov.governance_id == canonical_governance_id("runtime_1", "compliance")
