"""Policy-domain validation — engine invariants only.

No storage validation, no infrastructure validation. Validation checks
deterministic identity, threshold validity, rule consistency, and
decision integrity.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.policy.identity import (
    canonical_policy_id as _canonical_policy_id,
)
from erie.policy.identity import (
    canonical_set_id as _canonical_set_id,
)
from erie.policy.identity import (
    normalize_policy_id,
)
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

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_policy",
    "validate_policy_set",
    "validate_policy_rule",
    "validate_policy_threshold",
    "validate_policy_decision_result",
    "validate_policy_result",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a policy object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def validate_policy_threshold(
    threshold: PolicyThreshold | None,
) -> ValidationResult:
    """Validate a :class:`PolicyThreshold`."""
    if threshold is None:
        return ValidationResult.fail(
            _issue("missing_threshold", "PolicyThreshold must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not threshold.name or not str(threshold.name).strip():
        issues.append(_issue("missing_threshold_name", "PolicyThreshold.name is required."))

    if not isinstance(threshold.operator, ThresholdOperator):
        issues.append(
            _issue("invalid_threshold_operator", f"Unknown operator {threshold.operator!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_policy_rule(rule: PolicyRule | None) -> ValidationResult:
    """Validate a :class:`PolicyRule`."""
    if rule is None:
        return ValidationResult.fail(
            _issue("missing_rule", "PolicyRule must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not rule.rule_id or not str(rule.rule_id).strip():
        issues.append(_issue("missing_rule_id", "PolicyRule.rule_id is required."))

    if not isinstance(rule.area, PolicyArea):
        issues.append(_issue("invalid_policy_area", f"Unknown area {rule.area!r}."))

    for i, threshold in enumerate(rule.thresholds):
        t_result = validate_policy_threshold(threshold)
        for issue in t_result.issues:
            issues.append(_issue(issue.code, f"Threshold {i}: {issue.message}"))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_policy(policy: Policy | None) -> ValidationResult:
    """Validate a :class:`Policy`: identity, rules, thresholds, version."""
    if policy is None:
        return ValidationResult.fail(
            _issue("missing_policy", "Policy must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not policy.policy_id or not str(policy.policy_id).strip():
        issues.append(_issue("invalid_policy_id", "policy_id must be non-empty."))

    # The policy_id is the human-assigned identifier; canonical_id is derived.
    # We validate that a canonical_id CAN be derived, not that the input has the prefix.
    normalized = normalize_policy_id(policy.policy_id)
    if not normalized:
        issues.append(
            _issue("invalid_policy_id_format", "policy_id must be non-empty after normalization.")
        )
    else:
        # Verify canonical_id derivation works
        try:
            _canonical_policy_id(policy.policy_id, schema_version=policy.schema_version)
        except ValueError as e:
            issues.append(
                _issue("invalid_policy_id_format", f"policy_id cannot derive canonical_id: {e}")
            )

    if not policy.name or not str(policy.name).strip():
        issues.append(_issue("missing_policy_name", "Policy.name is required."))

    if policy.version < 1:
        issues.append(
            _issue("invalid_version", f"Policy.version must be >= 1, got {policy.version}.")
        )

    # Validate rules.
    rule_ids: set[str] = set()
    for i, rule in enumerate(policy.rules):
        r_result = validate_policy_rule(rule)
        for issue in r_result.issues:
            issues.append(_issue(issue.code, f"Rule {i}: {issue.message}"))
        if rule.rule_id in rule_ids:
            issues.append(
                _issue("duplicate_rule_id", f"Duplicate rule_id {rule.rule_id!r}.")
            )
        rule_ids.add(rule.rule_id)

    # Validate thresholds.
    threshold_names: set[str] = set()
    for i, threshold in enumerate(policy.thresholds):
        t_result = validate_policy_threshold(threshold)
        for issue in t_result.issues:
            issues.append(_issue(issue.code, f"Threshold {i}: {issue.message}"))
        if threshold.name in threshold_names:
            issues.append(
                _issue("duplicate_threshold_name", f"Duplicate threshold name {threshold.name!r}.")
            )
        threshold_names.add(threshold.name)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_policy_set(policy_set: PolicySet | None) -> ValidationResult:
    """Validate a :class:`PolicySet`: identity, policies."""
    if policy_set is None:
        return ValidationResult.fail(
            _issue("missing_policy_set", "PolicySet must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not policy_set.set_id or not str(policy_set.set_id).strip():
        issues.append(_issue("invalid_set_id", "set_id must be non-empty."))

    normalized = normalize_policy_id(policy_set.set_id)
    if not normalized:
        issues.append(
            _issue("invalid_set_id_format", "set_id must be non-empty after normalization.")
        )
    else:
        try:
            _canonical_set_id(
                policy_set.set_id, schema_version=policy_set.schema_version
            )
        except ValueError as e:
            issues.append(
                _issue("invalid_set_id_format", f"set_id cannot derive canonical_id: {e}")
            )

    if not policy_set.name or not str(policy_set.name).strip():
        issues.append(_issue("missing_set_name", "PolicySet.name is required."))

    policy_ids: set[str] = set()
    for i, policy in enumerate(policy_set.policies):
        p_result = validate_policy(policy)
        for issue in p_result.issues:
            issues.append(_issue(issue.code, f"Policy {i}: {issue.message}"))
        if policy.policy_id in policy_ids:
            issues.append(
                _issue("duplicate_policy_id", f"Duplicate policy_id {policy.policy_id!r}.")
            )
        policy_ids.add(policy.policy_id)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_policy_decision_result(
    decision: PolicyDecisionResult | None,
) -> ValidationResult:
    """Validate a :class:`PolicyDecisionResult`."""
    if decision is None:
        return ValidationResult.fail(
            _issue("missing_decision", "PolicyDecisionResult must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not decision.rule_id or not str(decision.rule_id).strip():
        issues.append(_issue("missing_rule_id", "Decision.rule_id is required."))

    if not isinstance(decision.decision, PolicyDecision):
        issues.append(
            _issue("invalid_decision", f"Unknown decision {decision.decision!r}.")
        )

    if not decision.explanation or not str(decision.explanation).strip():
        issues.append(_issue("missing_explanation", "Decision.explanation is required."))

    if not isinstance(decision.area, PolicyArea):
        issues.append(_issue("invalid_area", f"Unknown area {decision.area!r}."))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_policy_result(
    result: PolicyResult | None,
) -> ValidationResult:
    """Validate a :class:`PolicyResult`: identity, decisions."""
    if result is None:
        return ValidationResult.fail(
            _issue("missing_result", "PolicyResult must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not result.result_id or not str(result.result_id).strip():
        issues.append(_issue("missing_result_id", "PolicyResult.result_id is required."))

    if not result.target_id or not str(result.target_id).strip():
        issues.append(_issue("missing_target_id", "PolicyResult.target_id is required."))

    if not result.target_type or not str(result.target_type).strip():
        issues.append(_issue("missing_target_type", "PolicyResult.target_type is required."))

    if not isinstance(result.overall, PolicyDecision):
        issues.append(
            _issue("invalid_overall_decision", f"Unknown overall decision {result.overall!r}.")
        )

    for i, decision in enumerate(result.decisions):
        d_result = validate_policy_decision_result(decision)
        for issue in d_result.issues:
            issues.append(_issue(issue.code, f"Decision {i}: {issue.message}"))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))