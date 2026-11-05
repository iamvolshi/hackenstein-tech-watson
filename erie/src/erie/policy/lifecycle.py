"""Policy-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage.

The Policy engine evaluates policies against targets and produces deterministic
decisions. It never changes the underlying engine domains.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Callable, Iterable

from erie.policy.exceptions import (
    PolicyCompositionError,
    PolicyEvaluationError,
    PolicyIdentityError,
    PolicyValidationError,
)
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

__all__ = [
    "create_policy",
    "create_policy_set",
    "create_policy_rule",
    "create_threshold",
    "create_identity",
    "evaluate_policy",
    "evaluate_policy_set",
    "evaluate_rule",
    "apply_threshold",
    "add_rule",
    "add_threshold",
    "combine_policies",
    "validate",
]


def create_identity(
    policy: Policy,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic canonical_id for a policy.

    Raises :class:`PolicyIdentityError` if the policy id is missing.
    """
    if not policy.policy_id or not str(policy.policy_id).strip():
        raise PolicyIdentityError(
            "Policy id is required for identity derivation."
        )
    return _canonical_policy_id(policy.policy_id, schema_version=schema_version)


def create_policy(
    policy_id: str,
    name: str,
    version: int = 1,
    *,
    rules: tuple[PolicyRule, ...] | None = None,
    thresholds: tuple[PolicyThreshold, ...] | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Policy:
    """Create a deterministic :class:`Policy`.

    ``policy_id`` must be non-empty after normalization. ``canonical_id``
    is derived from the normalized id + schema version.
    """
    normalized = normalize_policy_id(policy_id)
    if not normalized:
        raise PolicyValidationError("Policy id is required.")

    policy = Policy(
        policy_id=normalized,
        name=name,
        version=version,
        rules=tuple(rules) if rules is not None else (),
        thresholds=tuple(thresholds) if thresholds is not None else (),
        description=description,
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    result = validate_policy(policy)
    if not result.valid:
        raise PolicyValidationError("; ".join(i.message for i in result.issues))
    return policy


def create_policy_set(
    set_id: str,
    name: str,
    *,
    policies: tuple[Policy, ...] | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> PolicySet:
    """Create a deterministic :class:`PolicySet`."""
    normalized = normalize_policy_id(set_id)
    if not normalized:
        raise PolicyValidationError("Policy set id is required.")

    policy_set = PolicySet(
        set_id=normalized,
        name=name,
        policies=tuple(policies) if policies is not None else (),
        description=description,
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    result = validate_policy_set(policy_set)
    if not result.valid:
        raise PolicyValidationError("; ".join(i.message for i in result.issues))
    return policy_set


def create_policy_rule(
    rule_id: str,
    area: PolicyArea,
    *,
    thresholds: tuple[PolicyThreshold, ...] | None = None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> PolicyRule:
    """Create a :class:`PolicyRule`."""
    if not rule_id or not str(rule_id).strip():
        raise PolicyValidationError("Rule id is required.")

    rule = PolicyRule(
        rule_id=str(rule_id).strip(),
        area=area,
        thresholds=tuple(thresholds) if thresholds is not None else (),
        description=description,
        metadata=deepcopy(metadata or {}),
    )

    result = validate_policy_rule(rule)
    if not result.valid:
        raise PolicyValidationError("; ".join(i.message for i in result.issues))
    return rule


def create_threshold(
    name: str,
    value: float,
    *,
    operator: ThresholdOperator = ThresholdOperator.GE,
    description: str = "",
    metadata: dict[str, Any] | None = None,
) -> PolicyThreshold:
    """Create a :class:`PolicyThreshold`."""
    if not name or not str(name).strip():
        raise PolicyValidationError("Threshold name is required.")

    threshold = PolicyThreshold(
        name=str(name).strip(),
        value=value,
        operator=operator,
        description=description,
        metadata=deepcopy(metadata or {}),
    )

    result = validate_policy_threshold(threshold)
    if not result.valid:
        raise PolicyValidationError("; ".join(i.message for i in result.issues))
    return threshold


def apply_threshold(
    threshold: PolicyThreshold,
    actual: float,
) -> tuple[PolicyDecision, str]:
    """Evaluate an actual value against a threshold.

    Returns (decision, explanation).
    """
    return threshold.evaluate(actual)


def evaluate_rule(
    rule: PolicyRule,
    target: Any,
    *,
    get_value: Callable[[str], float | None],
) -> PolicyDecisionResult:
    """Evaluate a single rule against a target.

    ``get_value`` is a function that extracts the relevant value from the
    target for each threshold (threshold.name -> value).
    """
    threshold_results: list[tuple[PolicyThreshold, PolicyDecision, str]] = []
    has_applicable = False
    all_pass = True

    for threshold in rule.thresholds:
        value = get_value(threshold.name)
        if value is None:
            decision = PolicyDecision.NOT_APPLICABLE
            explanation = f"{threshold.name}: no value provided"
        else:
            has_applicable = True
            decision, explanation = apply_threshold(threshold, value)
        threshold_results.append((threshold, decision, explanation))
        if decision == PolicyDecision.FAIL:
            all_pass = False

    if not has_applicable:
        overall = PolicyDecision.NOT_APPLICABLE
    else:
        overall = PolicyDecision.PASS if all_pass else (
            PolicyDecision.FAIL if any(d == PolicyDecision.FAIL for _, d, _ in threshold_results)
            else PolicyDecision.WARNING
        )

    explanation = "; ".join(expl for _, _, expl in threshold_results)

    return PolicyDecisionResult(
        rule_id=rule.rule_id,
        area=rule.area,
        decision=overall,
        explanation=explanation,
        threshold_results=tuple(threshold_results),
    )


def _aggregate_overall(decisions: Iterable[PolicyDecision]) -> PolicyDecision:
    """Fold rule decisions into the overall result decision.

    Precedence: any FAIL is a FAIL; otherwise any WARNING is a WARNING;
    otherwise any PASS is a PASS; with no applicable decisions at all the
    result is NOT_APPLICABLE.
    """
    overall = PolicyDecision.NOT_APPLICABLE
    for decision in decisions:
        if decision == PolicyDecision.FAIL:
            return PolicyDecision.FAIL
        if decision == PolicyDecision.WARNING and overall != PolicyDecision.FAIL:
            overall = PolicyDecision.WARNING
        elif decision == PolicyDecision.PASS and overall == PolicyDecision.NOT_APPLICABLE:
            overall = PolicyDecision.PASS
    return overall


def evaluate_policy(
    policy: Policy,
    target: Any,
    *,
    get_value: Callable[[str], float | None],
) -> PolicyResult:
    """Evaluate a policy against a target, producing a deterministic :class:`PolicyResult`.

    The result_id is deterministic from the policy's canonical_id.
    """
    input_validation = validate_policy(policy)
    if not input_validation.valid:
        raise PolicyEvaluationError(
            "Policy is not valid for evaluation: "
            + "; ".join(i.message for i in input_validation.issues)
        )

    decisions: list[PolicyDecisionResult] = []
    for rule in policy.rules:
        decisions.append(evaluate_rule(rule, target, get_value=get_value))

    # Also evaluate standalone thresholds.
    for threshold in policy.thresholds:
        value = get_value(threshold.name)
        if value is not None:
            decision, explanation = apply_threshold(threshold, value)
            decisions.append(
                PolicyDecisionResult(
                    rule_id=f"threshold:{threshold.name}",
                    area=PolicyArea.CONFIDENCE_THRESHOLDS,
                    decision=decision,
                    explanation=explanation,
                    threshold_results=((threshold, decision, explanation),),
                )
            )

    # Compute overall decision.
    overall = _aggregate_overall(d.decision for d in decisions)

    explanation = "; ".join(d.explanation for d in decisions)

    result = PolicyResult(
        result_id=_canonical_policy_id(
            policy.policy_id, schema_version=policy.schema_version
        ),
        target_id=str(getattr(target, "canonical_id", getattr(target, "policy_id", "unknown"))),
        target_type=type(target).__name__,
        decisions=tuple(decisions),
        overall=overall,
        explanation=explanation,
    )

    validation = validate_policy_result(result)
    if not validation.valid:
        raise PolicyValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return result


def evaluate_policy_set(
    policy_set: PolicySet,
    target: Any,
    *,
    get_value: Callable[[str], float | None],
) -> PolicyResult:
    """Evaluate all policies in a set against a target."""
    input_validation = validate_policy_set(policy_set)
    if not input_validation.valid:
        raise PolicyEvaluationError(
            "PolicySet is not valid for evaluation: "
            + "; ".join(i.message for i in input_validation.issues)
        )

    all_decisions: list[PolicyDecisionResult] = []
    for policy in policy_set.policies:
        result = evaluate_policy(policy, target, get_value=get_value)
        all_decisions.extend(result.decisions)

    overall = _aggregate_overall(d.decision for d in all_decisions)

    explanation = "; ".join(d.explanation for d in all_decisions)

    result = PolicyResult(
        result_id=_canonical_set_id(
            policy_set.set_id, schema_version=policy_set.schema_version
        ),
        target_id=str(getattr(target, "canonical_id", getattr(target, "policy_id", "unknown"))),
        target_type=type(target).__name__,
        decisions=tuple(all_decisions),
        overall=overall,
        explanation=explanation,
    )

    validation = validate_policy_result(result)
    if not validation.valid:
        raise PolicyValidationError(
            "; ".join(i.message for i in validation.issues)
        )
    return result


def add_rule(
    policy: Policy,
    rule: PolicyRule,
) -> Policy:
    """Return a new :class:`Policy` with a rule added (immutable).

    If a rule with the same rule_id exists, the new one replaces it.
    """
    val_result = validate_policy_rule(rule)
    if not val_result.valid:
        raise PolicyValidationError(
            "; ".join(i.message for i in val_result.issues)
        )

    existing_map: dict[str, PolicyRule] = {}
    order: list[str] = []
    for r in policy.rules:
        if r.rule_id not in existing_map:
            order.append(r.rule_id)
        existing_map[r.rule_id] = r

    if rule.rule_id not in existing_map:
        order.append(rule.rule_id)
    existing_map[rule.rule_id] = rule

    new_rules = tuple(existing_map[k] for k in order)

    return Policy(
        policy_id=policy.policy_id,
        name=policy.name,
        version=policy.version,
        rules=new_rules,
        thresholds=policy.thresholds,
        description=policy.description,
        metadata=deepcopy(policy.metadata),
        schema_version=policy.schema_version,
    )


def add_threshold(
    policy: Policy,
    threshold: PolicyThreshold,
) -> Policy:
    """Return a new :class:`Policy` with a threshold added (immutable).

    If a threshold with the same name exists, the new one replaces it.
    """
    val_result = validate_policy_threshold(threshold)
    if not val_result.valid:
        raise PolicyValidationError(
            "; ".join(i.message for i in val_result.issues)
        )

    existing_map: dict[str, PolicyThreshold] = {}
    order: list[str] = []
    for t in policy.thresholds:
        if t.name not in existing_map:
            order.append(t.name)
        existing_map[t.name] = t

    if threshold.name not in existing_map:
        order.append(threshold.name)
    existing_map[threshold.name] = threshold

    new_thresholds = tuple(existing_map[k] for k in order)

    return Policy(
        policy_id=policy.policy_id,
        name=policy.name,
        version=policy.version,
        rules=policy.rules,
        thresholds=new_thresholds,
        description=policy.description,
        metadata=deepcopy(policy.metadata),
        schema_version=policy.schema_version,
    )


def combine_policies(
    policies: tuple[Policy, ...],
) -> Policy:
    """Combine multiple policies into a single effective policy.

    Rules and thresholds are merged, with later policies taking precedence
    on duplicate rule_ids / threshold names.
    """
    if not policies:
        raise PolicyCompositionError("At least one policy is required for combination.")

    # Use the first policy's identity as base.
    base = policies[0]
    merged_rules: dict[str, PolicyRule] = {}
    rule_order: list[str] = []
    merged_thresholds: dict[str, PolicyThreshold] = {}
    threshold_order: list[str] = []

    for policy in policies:
        for rule in policy.rules:
            if rule.rule_id not in merged_rules:
                rule_order.append(rule.rule_id)
            merged_rules[rule.rule_id] = rule

        for threshold in policy.thresholds:
            if threshold.name not in merged_thresholds:
                threshold_order.append(threshold.name)
            merged_thresholds[threshold.name] = threshold

    return Policy(
        policy_id=f"{base.policy_id}_combined",
        name=f"Combined: {', '.join(p.name for p in policies)}",
        version=max(p.version for p in policies),
        rules=tuple(merged_rules[k] for k in rule_order),
        thresholds=tuple(merged_thresholds[k] for k in threshold_order),
        schema_version=base.schema_version,
    )


def validate(
    obj: Any,
) -> ValidationResult:
    """Validate a policy object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Policy):
        return validate_policy(obj)
    if isinstance(obj, PolicySet):
        return validate_policy_set(obj)
    if isinstance(obj, PolicyRule):
        return validate_policy_rule(obj)
    if isinstance(obj, PolicyThreshold):
        return validate_policy_threshold(obj)
    if isinstance(obj, PolicyDecisionResult):
        return validate_policy_decision_result(obj)
    if isinstance(obj, PolicyResult):
        return validate_policy_result(obj)
    return ValidationResult.ok()


# Need to import ValidationIssue for the validate function.
