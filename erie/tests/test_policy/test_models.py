"""Tests for policy models — immutability, bounds, construction."""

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


class TestPolicyThreshold:
    def test_construct(self) -> None:
        thresh = PolicyThreshold(
            name="min_confidence",
            value=0.8,
            operator=ThresholdOperator.GE,
        )
        assert thresh.name == "min_confidence"
        assert thresh.value == 0.8

    def test_evaluate_pass(self) -> None:
        thresh = PolicyThreshold(name="min", value=0.8, operator=ThresholdOperator.GE)
        decision, explanation = thresh.evaluate(0.9)
        assert decision == PolicyDecision.PASS
        assert "PASS" in explanation

    def test_evaluate_fail(self) -> None:
        thresh = PolicyThreshold(name="min", value=0.8, operator=ThresholdOperator.GE)
        decision, explanation = thresh.evaluate(0.7)
        assert decision == PolicyDecision.FAIL
        assert "FAIL" in explanation

    def test_all_operators(self) -> None:
        thresh = PolicyThreshold(name="x", value=5, operator=ThresholdOperator.GT)
        assert thresh.evaluate(6)[0] == PolicyDecision.PASS
        assert thresh.evaluate(5)[0] == PolicyDecision.FAIL

        thresh = PolicyThreshold(name="x", value=5, operator=ThresholdOperator.LE)
        assert thresh.evaluate(5)[0] == PolicyDecision.PASS
        assert thresh.evaluate(6)[0] == PolicyDecision.FAIL

        thresh = PolicyThreshold(name="x", value=5, operator=ThresholdOperator.LT)
        assert thresh.evaluate(4)[0] == PolicyDecision.PASS
        assert thresh.evaluate(5)[0] == PolicyDecision.FAIL

        thresh = PolicyThreshold(name="x", value=5, operator=ThresholdOperator.EQ)
        assert thresh.evaluate(5)[0] == PolicyDecision.PASS
        assert thresh.evaluate(4)[0] == PolicyDecision.FAIL

        thresh = PolicyThreshold(name="x", value=5, operator=ThresholdOperator.NE)
        assert thresh.evaluate(4)[0] == PolicyDecision.PASS
        assert thresh.evaluate(5)[0] == PolicyDecision.FAIL

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(ValueError, match="name is required"):
            PolicyThreshold(name="", value=0.5)

    def test_frozen(self) -> None:
        thresh = PolicyThreshold(name="x", value=0.5)
        with pytest.raises(AttributeError):
            thresh.value = 0.9  # type: ignore[misc]


class TestPolicyRule:
    def test_construct(self) -> None:
        thresh = PolicyThreshold(name="min", value=0.8)
        rule = PolicyRule(
            rule_id="rule-1",
            area=PolicyArea.CONFIDENCE_THRESHOLDS,
            thresholds=(thresh,),
        )
        assert rule.rule_id == "rule-1"
        assert rule.area == PolicyArea.CONFIDENCE_THRESHOLDS

    def test_rejects_empty_rule_id(self) -> None:
        with pytest.raises(ValueError, match="rule_id is required"):
            PolicyRule(rule_id="", area=PolicyArea.EVIDENCE_SUFFICIENCY)

    def test_frozen(self) -> None:
        rule = PolicyRule(rule_id="r1", area=PolicyArea.EVIDENCE_SUFFICIENCY)
        with pytest.raises(AttributeError):
            rule.rule_id = "r2"  # type: ignore[misc]


class TestPolicyDecisionResult:
    def test_construct(self) -> None:
        result = PolicyDecisionResult(
            rule_id="rule-1",
            area=PolicyArea.CONFIDENCE_THRESHOLDS,
            decision=PolicyDecision.PASS,
            explanation="test",
        )
        assert result.decision == PolicyDecision.PASS

    def test_rejects_missing_explanation(self) -> None:
        with pytest.raises(ValueError, match="explanation is required"):
            PolicyDecisionResult(
                rule_id="r1",
                area=PolicyArea.EVIDENCE_SUFFICIENCY,
                decision=PolicyDecision.PASS,
                explanation="",
            )

    def test_frozen(self) -> None:
        result = PolicyDecisionResult(
            rule_id="r1", area=PolicyArea.EVIDENCE_SUFFICIENCY,
            decision=PolicyDecision.PASS, explanation="x"
        )
        with pytest.raises(AttributeError):
            result.decision = PolicyDecision.FAIL  # type: ignore[misc]


class TestPolicy:
    def test_construct(self) -> None:
        policy = Policy(policy_id="policy-1", name="Test Policy", version=1)
        assert policy.policy_id == "policy-1"
        assert policy.version == 1

    def test_rejects_invalid_version(self) -> None:
        with pytest.raises(ValueError, match="version must be >= 1"):
            Policy(policy_id="x", name="x", version=0)

    def test_frozen(self) -> None:
        policy = Policy(policy_id="p1", name="x", version=1)
        with pytest.raises(AttributeError):
            policy.name = "y"  # type: ignore[misc]


class TestPolicySet:
    def test_construct(self) -> None:
        ps = PolicySet(set_id="set-1", name="Test Set")
        assert ps.set_id == "set-1"

    def test_frozen(self) -> None:
        ps = PolicySet(set_id="s1", name="x")
        with pytest.raises(AttributeError):
            ps.name = "y"  # type: ignore[misc]


class TestPolicyResult:
    def test_construct(self) -> None:
        result = PolicyResult(
            result_id="result-1",
            target_id="target-1",
            target_type="investigation",
        )
        assert result.overall == PolicyDecision.NOT_APPLICABLE

    def test_frozen(self) -> None:
        result = PolicyResult(result_id="r1", target_id="t1", target_type="x")
        with pytest.raises(AttributeError):
            result.overall = PolicyDecision.PASS  # type: ignore[misc]