"""Tests for governance models — immutability, bounds, defaults."""

from __future__ import annotations

import pytest

from erie.governance.models import (
    Governance,
    GovernanceDecision,
    GovernanceDecisionKind,
    GovernancePolicy,
    GovernanceRule,
    GovernanceRuleKind,
    GovernanceScope,
    GovernanceState,
    GovernanceSummary,
)


class TestGovernanceRule:
    def test_defaults(self) -> None:
        rule = GovernanceRule(
            "r1", GovernanceRuleKind.APPROVAL_REQUIRED, GovernanceScope.DELEGATION
        )
        assert rule.enabled is True
        assert rule.description == ""
        assert rule.metadata == {}

    def test_requires_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernanceRule(
                "", GovernanceRuleKind.APPROVAL_REQUIRED, GovernanceScope.RUNTIME
            )

    def test_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            GovernanceRule("r1", "bogus", GovernanceScope.RUNTIME)  # type: ignore[arg-type]

    def test_invalid_scope(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            GovernanceRule("r1", GovernanceRuleKind.SINGLE_OWNER, "bogus")  # type: ignore[arg-type]

    def test_immutable(self) -> None:
        rule = GovernanceRule(
            "r1", GovernanceRuleKind.SINGLE_OWNER, GovernanceScope.RUNTIME
        )
        with pytest.raises(AttributeError):
            rule.enabled = False  # type: ignore[misc]


class TestGovernancePolicy:
    def test_requires_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernancePolicy("", "p1", ("r1",))

    def test_requires_name(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernancePolicy("p1", "", ("r1",))

    def test_requires_rules(self) -> None:
        with pytest.raises(ValueError, match="at least one"):
            GovernancePolicy("p1", "p", ())

    def test_rejects_duplicate_rule_refs(self) -> None:
        with pytest.raises(ValueError, match="duplicates"):
            GovernancePolicy("p1", "p", ("r1", "r1"))


class TestGovernanceDecision:
    def test_requires_id(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernanceDecision(
                "", GovernanceDecisionKind.APPROVED, GovernanceScope.WORKFLOW, "wf1"
            )

    def test_invalid_kind(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            GovernanceDecision(
                "d1", "bogus", GovernanceScope.WORKFLOW, "wf1"  # type: ignore[arg-type]
            )

    def test_requires_subject(self) -> None:
        with pytest.raises(ValueError, match="required"):
            GovernanceDecision(
                "d1", GovernanceDecisionKind.APPROVED, GovernanceScope.WORKFLOW, ""
            )


class TestGovernanceSummary:
    def test_defaults(self) -> None:
        summary = GovernanceSummary()
        assert summary.current_state == GovernanceState.DRAFT
        assert summary.rule_count == 0

    def test_invalid_state(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            GovernanceSummary(current_state="bogus")  # type: ignore[arg-type]

    def test_negative_counts(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            GovernanceSummary(rule_count=-1)


class TestGovernanceAggregate:
    def test_defaults(self) -> None:
        governance = Governance("governance_x", "runtime_1", "compliance")
        assert governance.session_id is None
        assert governance.capability_id is None
        assert governance.rules == ()
        assert governance.policies == ()
        assert governance.decisions == ()
        assert governance.state == GovernanceState.DRAFT

    def test_immutable(self) -> None:
        governance = Governance("governance_x", "runtime_1", "compliance")
        with pytest.raises(AttributeError):
            governance.state = GovernanceState.ACTIVE  # type: ignore[misc]

    def test_str_is_id(self) -> None:
        governance = Governance("governance_x", "runtime_1", "compliance")
        assert str(governance) == "governance_x"
