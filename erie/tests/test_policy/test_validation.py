"""Tests for policy validation — engine invariants."""

from __future__ import annotations

import pytest

from erie.policy.models import (
    Policy,
    PolicyArea,
    PolicyDecision,
    PolicyDecisionResult,
    PolicyResult,
    PolicyRule,
    PolicySet,
    PolicyThreshold,
    ThresholdOperator,
)
from erie.policy.validation import (
    ValidationIssue,
    ValidationResult,
    validate_policy,
    validate_policy_decision_result,
    validate_policy_result,
    validate_policy_rule,
    validate_policy_set,
    validate_policy_threshold,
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


class TestValidateThreshold:
    def test_valid(self) -> None:
        thresh = PolicyThreshold(name="min", value=0.8, operator=ThresholdOperator.GE)
        assert validate_policy_threshold(thresh).valid

    def test_null(self) -> None:
        result = validate_policy_threshold(None)
        assert not result.valid

    def test_empty_name_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="name is required"):
            PolicyThreshold(name="", value=0.5, operator=ThresholdOperator.GE)


class TestValidateRule:
    def test_valid(self) -> None:
        thresh = PolicyThreshold(name="min", value=0.8, operator=ThresholdOperator.GE)
        rule = PolicyRule(rule_id="r1", area=PolicyArea.CONFIDENCE_THRESHOLDS, thresholds=(thresh,))
        assert validate_policy_rule(rule).valid

    def test_null(self) -> None:
        result = validate_policy_rule(None)
        assert not result.valid

    def test_empty_rule_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="rule_id is required"):
            PolicyRule(rule_id="", area=PolicyArea.EVIDENCE_SUFFICIENCY)


class TestValidatePolicy:
    def test_valid(self) -> None:
        policy = Policy(policy_id="policy-1", name="Test", version=1)
        assert validate_policy(policy).valid

    def test_null(self) -> None:
        result = validate_policy(None)
        assert not result.valid

    def test_empty_policy_id_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="policy_id is required"):
            Policy(policy_id="", name="x", version=1)

    def test_invalid_version_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="version must be >= 1"):
            Policy(policy_id="p1", name="x", version=0)


class TestValidatePolicySet:
    def test_valid(self) -> None:
        ps = PolicySet(set_id="set-1", name="Test Set")
        assert validate_policy_set(ps).valid

    def test_duplicate_policy_id(self) -> None:
        p1 = Policy(policy_id="p1", name="x", version=1)
        p2 = Policy(policy_id="p1", name="y", version=2)
        ps = PolicySet(set_id="set-1", name="Test", policies=(p1, p2))
        result = validate_policy_set(ps)
        assert not result.valid
        assert any(i.code == "duplicate_policy_id" for i in result.issues)


class TestValidateDecisionResult:
    def test_valid(self) -> None:
        result = PolicyDecisionResult(
            rule_id="r1", area=PolicyArea.EVIDENCE_SUFFICIENCY,
            decision=PolicyDecision.PASS, explanation="test"
        )
        assert validate_policy_decision_result(result).valid

    def test_null(self) -> None:
        result = validate_policy_decision_result(None)
        assert not result.valid

    def test_empty_explanation_raises_at_construction(self) -> None:
        with pytest.raises(ValueError, match="explanation is required"):
            PolicyDecisionResult(
                rule_id="r1", area=PolicyArea.EVIDENCE_SUFFICIENCY,
                decision=PolicyDecision.PASS, explanation=""
            )


class TestValidatePolicyResult:
    def test_valid(self) -> None:
        result = PolicyResult(
            result_id="res-1", target_id="t1", target_type="investigation"
        )
        assert validate_policy_result(result).valid

    def test_null(self) -> None:
        result = validate_policy_result(None)
        assert not result.valid

    def test_missing_target_id(self) -> None:
        result = PolicyResult(result_id="res-1", target_id="", target_type="x")
        val = validate_policy_result(result)
        assert not val.valid
        assert any(i.code == "missing_target_id" for i in val.issues)