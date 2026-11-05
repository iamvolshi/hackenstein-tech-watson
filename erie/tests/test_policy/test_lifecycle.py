"""Tests for policy lifecycle operations — immutable, pure, validated."""

from __future__ import annotations

import pytest

from erie.policy.exceptions import (
    PolicyCompositionError,
    PolicyEvaluationError,
    PolicyValidationError,
)
from erie.policy.lifecycle import (
    add_rule,
    add_threshold,
    apply_threshold,
    combine_policies,
    create_policy,
    create_policy_rule,
    create_policy_set,
    create_threshold,
    evaluate_policy,
    evaluate_policy_set,
    evaluate_rule,
    validate,
)
from erie.policy.models import (
    Policy,
    PolicyArea,
    PolicyDecision,
    PolicySet,
    PolicyThreshold,
    ThresholdOperator,
)


def _make_policy() -> Policy:
    return create_policy(
        policy_id="test-policy",
        name="Test Policy",
        version=1,
        thresholds=(PolicyThreshold(name="min_conf", value=0.7),),
    )


def _make_policy_set() -> PolicySet:
    p1 = create_policy(policy_id="p1", name="P1", version=1)
    p2 = create_policy(policy_id="p2", name="P2", version=1)
    return create_policy_set(set_id="test-set", name="Test Set", policies=(p1, p2))


class TestCreatePolicy:
    def test_basic(self) -> None:
        policy = create_policy("test-policy", "Test Policy")
        assert policy.policy_id == "test-policy"
        assert policy.name == "Test Policy"
        assert policy.version == 1

    def test_normalizes_id(self) -> None:
        policy = create_policy("  Test Policy  ", "Test")
        assert policy.policy_id == "test policy"

    def test_rejects_empty(self) -> None:
        with pytest.raises(PolicyValidationError, match="required"):
            create_policy("", "Test")

    def test_with_thresholds(self) -> None:
        thresh = create_threshold("min_conf", 0.8)
        policy = create_policy("p1", "Test", thresholds=(thresh,))
        assert len(policy.thresholds) == 1

    def test_deterministic(self) -> None:
        p1 = create_policy("my-policy", "Test")
        p2 = create_policy("my-policy", "Test")
        assert p1.policy_id == p2.policy_id


class TestCreatePolicySet:
    def test_basic(self) -> None:
        ps = create_policy_set("test-set", "Test Set")
        assert ps.set_id == "test-set"
        assert ps.name == "Test Set"

    def test_with_policies(self) -> None:
        p1 = create_policy("p1", "P1")
        ps = create_policy_set("set-1", "Test", policies=(p1,))
        assert len(ps.policies) == 1


class TestCreateThreshold:
    def test_basic(self) -> None:
        thresh = create_threshold("min_conf", 0.8)
        assert thresh.name == "min_conf"
        assert thresh.value == 0.8

    def test_operator(self) -> None:
        thresh = create_threshold("max_age", 30, operator=ThresholdOperator.LE)
        assert thresh.operator == ThresholdOperator.LE

    def test_rejects_empty_name(self) -> None:
        with pytest.raises(PolicyValidationError, match="required"):
            create_threshold("", 0.5)


class TestApplyThreshold:
    def test_pass(self) -> None:
        thresh = create_threshold("min", 0.8, operator=ThresholdOperator.GE)
        decision, explanation = apply_threshold(thresh, 0.9)
        assert decision == PolicyDecision.PASS

    def test_fail(self) -> None:
        thresh = create_threshold("min", 0.8, operator=ThresholdOperator.GE)
        decision, explanation = apply_threshold(thresh, 0.7)
        assert decision == PolicyDecision.FAIL


class TestCreateRule:
    def test_basic(self) -> None:
        thresh = create_threshold("min", 0.8)
        rule = create_policy_rule("r1", PolicyArea.CONFIDENCE_THRESHOLDS, thresholds=(thresh,))
        assert rule.rule_id == "r1"
        assert rule.area == PolicyArea.CONFIDENCE_THRESHOLDS

    def test_rejects_empty_id(self) -> None:
        with pytest.raises(PolicyValidationError, match="required"):
            create_policy_rule("", PolicyArea.EVIDENCE_SUFFICIENCY)


class TestEvaluateRule:
    def test_evaluates_thresholds(self) -> None:
        thresh = create_threshold("confidence", 0.8, operator=ThresholdOperator.GE)
        rule = create_policy_rule("r1", PolicyArea.CONFIDENCE_THRESHOLDS, thresholds=(thresh,))

        def get_value(name: str) -> float | None:
            return 0.9 if name == "confidence" else None

        result = evaluate_rule(rule, None, get_value=get_value)
        assert result.decision == PolicyDecision.PASS

    def test_fail_on_threshold(self) -> None:
        thresh = create_threshold("confidence", 0.8, operator=ThresholdOperator.GE)
        rule = create_policy_rule("r1", PolicyArea.CONFIDENCE_THRESHOLDS, thresholds=(thresh,))

        def get_value(name: str) -> float | None:
            return 0.7 if name == "confidence" else None

        result = evaluate_rule(rule, None, get_value=get_value)
        assert result.decision == PolicyDecision.FAIL

    def test_not_applicable(self) -> None:
        thresh = create_threshold("confidence", 0.8)
        rule = create_policy_rule("r1", PolicyArea.CONFIDENCE_THRESHOLDS, thresholds=(thresh,))

        def get_value(name: str) -> float | None:
            return None

        result = evaluate_rule(rule, None, get_value=get_value)
        assert result.decision == PolicyDecision.NOT_APPLICABLE


class TestEvaluatePolicy:
    def test_evaluates_rules_and_thresholds(self) -> None:
        policy = create_policy(
            "p1", "Test",
            rules=(create_policy_rule("r1", PolicyArea.CONFIDENCE_THRESHOLDS,
                thresholds=(create_threshold("conf", 0.8),)),),
            thresholds=(create_threshold("min_evidence", 2),),
        )

        def get_value(name: str) -> float | None:
            if name == "conf":
                return 0.9
            if name == "min_evidence":
                return 3
            return None

        result = evaluate_policy(policy, None, get_value=get_value)
        assert result.overall == PolicyDecision.PASS
        assert len(result.decisions) >= 1

    def test_overall_fail(self) -> None:
        policy = create_policy(
            "p1", "Test",
            thresholds=(create_threshold("min", 0.9),),
        )

        def get_value(name: str) -> float | None:
            return 0.7 if name == "min" else None

        result = evaluate_policy(policy, None, get_value=get_value)
        assert result.overall == PolicyDecision.FAIL

    def test_rejects_invalid_policy(self) -> None:
        # evaluate_policy must reject invalid input with PolicyEvaluationError.
        with pytest.raises(PolicyEvaluationError):
            evaluate_policy(None, None, get_value=lambda _: None)


class TestEvaluatePolicySet:
    def test_evaluates_all_policies(self) -> None:
        ps = create_policy_set(
            "set-1", "Test",
            policies=(
                create_policy("p1", "P1", thresholds=(create_threshold("a", 0.5),)),
                create_policy("p2", "P2", thresholds=(create_threshold("b", 0.5),)),
            ),
        )

        def get_value(name: str) -> float | None:
            if name in ("a", "b"):
                return 0.9
            return None

        result = evaluate_policy_set(ps, None, get_value=get_value)
        assert result.overall == PolicyDecision.PASS

    def test_rejects_invalid_set(self) -> None:
        # evaluate_policy_set must reject invalid input with PolicyEvaluationError.
        with pytest.raises(PolicyEvaluationError):
            evaluate_policy_set(None, None, get_value=lambda _: None)


class TestAddRule:
    def test_adds_new(self) -> None:
        policy = create_policy("p1", "Test")
        rule = create_policy_rule("r1", PolicyArea.EVIDENCE_SUFFICIENCY)
        updated = add_rule(policy, rule)
        assert len(updated.rules) == 1

    def test_replaces_existing(self) -> None:
        rule1 = create_policy_rule("r1", PolicyArea.EVIDENCE_SUFFICIENCY)
        rule2 = create_policy_rule("r1", PolicyArea.CONFIDENCE_THRESHOLDS)  # different area
        policy = create_policy("p1", "Test", rules=(rule1,))
        updated = add_rule(policy, rule2)
        assert len(updated.rules) == 1
        assert updated.rules[0].area == PolicyArea.CONFIDENCE_THRESHOLDS

    def test_immutable(self) -> None:
        policy = create_policy("p1", "Test")
        add_rule(policy, create_policy_rule("r1", PolicyArea.EVIDENCE_SUFFICIENCY))
        assert len(policy.rules) == 0


class TestAddThreshold:
    def test_adds_new(self) -> None:
        policy = create_policy("p1", "Test")
        thresh = create_threshold("new_thresh", 0.5)
        updated = add_threshold(policy, thresh)
        assert len(updated.thresholds) == 1

    def test_replaces_existing(self) -> None:
        thresh1 = create_threshold("t1", 0.5)
        thresh2 = create_threshold("t1", 0.8)
        policy = create_policy("p1", "Test", thresholds=(thresh1,))
        updated = add_threshold(policy, thresh2)
        assert len(updated.thresholds) == 1
        assert updated.thresholds[0].value == 0.8


class TestCombinePolicies:
    def test_combines_rules_and_thresholds(self) -> None:
        p1 = create_policy("p1", "P1", thresholds=(create_threshold("a", 0.5),))
        p2 = create_policy("p2", "P2", thresholds=(create_threshold("b", 0.8),))
        combined = combine_policies((p1, p2))
        assert len(combined.thresholds) == 2

    def test_later_policy_wins(self) -> None:
        p1 = create_policy("p1", "P1", thresholds=(create_threshold("shared", 0.5),))
        p2 = create_policy("p2", "P2", thresholds=(create_threshold("shared", 0.9),))
        combined = combine_policies((p1, p2))
        assert len(combined.thresholds) == 1
        assert combined.thresholds[0].value == 0.9

    def test_rejects_empty(self) -> None:
        with pytest.raises(PolicyCompositionError, match="required"):
            combine_policies(())


class TestValidate:
    def test_policy(self) -> None:
        policy = create_policy("p1", "Test")
        assert validate(policy).valid

    def test_policy_set(self) -> None:
        ps = create_policy_set("s1", "Test")
        assert validate(ps).valid

    def test_none(self) -> None:
        assert not validate(None).valid


class TestSchemaVersionRegression:
    def test_policy_schema_version_two_validates(self) -> None:
        policy = create_policy("p1", "Test", schema_version=2)
        assert policy.schema_version == 2
        assert validate(policy).valid

    def test_policy_set_schema_version_two_validates(self) -> None:
        policy_set = create_policy_set("s1", "Test", schema_version=2)
        assert policy_set.schema_version == 2
        assert validate(policy_set).valid

    def test_schema_version_preserved_by_rebuilds(self) -> None:
        policy = create_policy("p1", "Test", schema_version=2)
        policy = add_rule(
            policy, create_policy_rule("r1", PolicyArea.EVIDENCE_SUFFICIENCY)
        )
        policy = add_threshold(policy, create_threshold("t1", 0.5))
        combined = combine_policies((policy,))
        assert policy.schema_version == 2
        assert combined.schema_version == 2
        assert validate(policy).valid

    def test_evaluation_result_id_differs_by_schema_version(self) -> None:
        v1 = evaluate_policy(create_policy("p1", "Test"), None, get_value=lambda _: None)
        v2 = evaluate_policy(
            create_policy("p1", "Test", schema_version=2),
            None,
            get_value=lambda _: None,
        )
        assert v1.result_id != v2.result_id