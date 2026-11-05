"""Tests for governance lifecycle — pure, immutable, deterministic."""

from __future__ import annotations

import pytest

from erie.governance.exceptions import GovernanceCompositionError
from erie.governance.identity import canonical_governance_id
from erie.governance.lifecycle import (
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
from erie.governance.validation import validate_governance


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


class TestCreateGovernance:
    def test_creates_deterministic(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        assert gov.governance_id == canonical_governance_id("runtime_1", "compliance")
        assert gov.state == GovernanceState.DRAFT
        assert gov.rules == ()
        assert gov.policies == ()
        assert gov.decisions == ()
        assert gov.summary.rule_count == 0
        assert gov.summary.current_state == GovernanceState.DRAFT

    def test_requires_runtime(self) -> None:
        with pytest.raises(GovernanceCompositionError, match="runtime"):
            create_governance("agent_1", "compliance")

    def test_requires_policy_name(self) -> None:
        with pytest.raises(GovernanceCompositionError, match="policy name"):
            create_governance("runtime_1", "")

    def test_optional_references(self) -> None:
        gov = create_governance(
            "runtime_1",
            "compliance",
            session_id="session_1",
            capability_id="capability_1",
        )
        assert gov.session_id == "session_1"
        assert gov.capability_id == "capability_1"

    def test_rejects_bad_session(self) -> None:
        with pytest.raises(GovernanceCompositionError, match="session"):
            create_governance("runtime_1", "compliance", session_id="workflow_1")

    def test_rejects_bad_capability(self) -> None:
        with pytest.raises(GovernanceCompositionError, match="capability"):
            create_governance("runtime_1", "compliance", capability_id="runtime_1")

    def test_same_inputs_same_id(self) -> None:
        a = create_governance("runtime_1", "compliance")
        b = create_governance("runtime_1", "compliance")
        assert a.governance_id == b.governance_id
        assert a == b

    def test_schema_version_two_validation(self) -> None:
        gov = create_governance("runtime_1", "compliance", schema_version=2)
        assert gov.schema_version == 2
        assert gov.governance_id != create_governance(
            "runtime_1", "compliance"
        ).governance_id
        assert validate_governance(gov).valid


class TestAddRule:
    def test_adds_rule(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        assert len(gov.rules) == 1
        assert gov.summary.rule_count == 1
        assert gov.summary.active_rule_count == 1

    def test_replaces_by_id(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule("r1"))
        gov = add_rule(gov, make_rule("r1"))
        assert len(gov.rules) == 1

    def test_disabled_rule_not_active(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule("r1"))
        gov = add_rule(gov, GovernanceRule("r2", GovernanceRuleKind.SINGLE_OWNER, GovernanceScope.RUNTIME, enabled=False))
        assert gov.summary.rule_count == 2
        assert gov.summary.active_rule_count == 1

    def test_original_unchanged(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        _ = add_rule(gov, make_rule())
        assert gov.rules == ()

    def test_rejects_none(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        with pytest.raises(GovernanceCompositionError):
            add_rule(gov, None)  # type: ignore[arg-type]

    def test_rejects_invalid_rule_at_construction(self) -> None:
        with pytest.raises(ValueError, match="kind"):
            GovernanceRule("r1", "bogus", GovernanceScope.RUNTIME)  # type: ignore[arg-type]

    def test_rejects_when_retired(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.RETIRED)
        with pytest.raises(GovernanceCompositionError, match="modify"):
            add_rule(gov, make_rule())


class TestAddPolicy:
    def test_adds_policy(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        gov = add_policy(gov, make_policy())
        assert len(gov.policies) == 1
        assert gov.summary.policy_count == 1

    def test_replaces_by_id(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        gov = add_policy(gov, make_policy())
        gov = add_policy(gov, make_policy())
        assert len(gov.policies) == 1

    def test_rejects_unresolved_rule(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        with pytest.raises(GovernanceCompositionError, match="unknown rule"):
            add_policy(gov, make_policy(("r_missing",)))

    def test_rejects_duplicate_name(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        gov = add_policy(gov, make_policy())
        second = GovernancePolicy("p2", "policy_a", ("r1",))
        with pytest.raises(GovernanceCompositionError, match="Duplicate policy name"):
            add_policy(gov, second)

    def test_rejects_when_retired(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.RETIRED)
        with pytest.raises(GovernanceCompositionError, match="modify"):
            add_policy(gov, make_policy())


class TestRecordDecision:
    def test_records_decision(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = record_decision(gov, make_decision())
        assert len(gov.decisions) == 1
        assert gov.summary.decision_count == 1

    def test_replaces_by_id(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = record_decision(gov, make_decision("d1"))
        gov = record_decision(gov, make_decision("d1"))
        assert len(gov.decisions) == 1

    def test_rejects_when_superseded(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.ACTIVE)
        gov = change_state(gov, GovernanceState.SUPERSEDED)
        with pytest.raises(GovernanceCompositionError, match="modify"):
            record_decision(gov, make_decision())


class TestChangeState:
    def test_valid_transitions(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.ACTIVE)
        gov = change_state(gov, GovernanceState.SUPERSEDED)
        gov = change_state(gov, GovernanceState.RETIRED)
        assert gov.state == GovernanceState.RETIRED
        assert gov.summary.current_state == GovernanceState.RETIRED

    def test_draft_to_retired(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.RETIRED)
        assert gov.state == GovernanceState.RETIRED

    def test_invalid_transition(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        with pytest.raises(GovernanceCompositionError, match="Cannot transition"):
            change_state(gov, GovernanceState.SUPERSEDED)

    def test_terminal_never_regressed(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.RETIRED)
        with pytest.raises(GovernanceCompositionError, match="terminal"):
            change_state(gov, GovernanceState.ACTIVE)

    def test_active_cannot_regress_to_draft(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = change_state(gov, GovernanceState.ACTIVE)
        with pytest.raises(GovernanceCompositionError, match="Cannot transition"):
            change_state(gov, GovernanceState.DRAFT)

    def test_invalid_state_value(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        with pytest.raises(GovernanceCompositionError, match="Invalid state"):
            change_state(gov, "bogus")  # type: ignore[arg-type]


class TestDeriveSummaryAndValidate:
    def test_derive_summary(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        gov = record_decision(gov, make_decision())
        summary = derive_summary(gov)
        assert summary == gov.summary
        assert summary.rule_count == 1
        assert summary.decision_count == 1

    def test_validate_wrapper(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        assert validate(gov).valid
        assert validate(None).valid is False
        assert validate(make_rule()).valid
        assert validate(make_policy()).valid
        assert validate(make_decision()).valid

    def test_finalize_recomputes_summary(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        assert gov.summary.rule_count == 1
        stale = change_state(gov, GovernanceState.RETIRED)
        assert stale.summary.current_state == GovernanceState.RETIRED


class TestNoSideEffects:
    def test_pure_operations_do_not_mutate(self) -> None:
        gov = create_governance("runtime_1", "compliance")
        gov = add_rule(gov, make_rule())
        before_rules = gov.rules
        before_decisions = gov.decisions
        gov2 = record_decision(gov, make_decision())
        gov3 = change_state(gov2, GovernanceState.ACTIVE)
        assert gov.rules == before_rules
        assert gov.decisions == before_decisions
        assert gov.state == GovernanceState.DRAFT
        assert gov2.state == GovernanceState.DRAFT
        assert gov3.state == GovernanceState.ACTIVE
        assert len(gov3.decisions) == 1
