"""Policy-domain models.

The Policy Domain defines the evaluation rules for all engine domains. It contains
immutable dataclass models: policies, sets, rules, thresholds, and the deterministic
results of evaluating them against targets.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class PolicyArea(StrEnum):
    """Domain areas that policies govern."""

    EVIDENCE_SUFFICIENCY = "evidence_sufficiency"
    CONFIDENCE_THRESHOLDS = "confidence_thresholds"
    CLAIM_PROMOTION = "claim_promotion"
    ENTITY_MERGE = "entity_merge"
    RELATIONSHIP_CONFIDENCE = "relationship_confidence"
    CANON_ACCEPTANCE = "canon_acceptance"
    INVESTIGATION_COMPLETION = "investigation_completion"
    REASONING_CONFIDENCE = "reasoning_confidence"


class PolicyDecision(StrEnum):
    """Possible outcomes of policy evaluation."""

    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    NOT_APPLICABLE = "not_applicable"


class ThresholdOperator(StrEnum):
    """Comparison operators for threshold evaluation."""

    GE = "ge"  # greater than or equal to
    GT = "gt"  # greater than
    LE = "le"  # less than or equal to
    LT = "lt"  # less than
    EQ = "eq"  # equal to
    NE = "ne"  # not equal to


@dataclass(frozen=True)
class PolicyThreshold:
    """A threshold rule with a name, value, and operator.

    Thresholds are the atomic units of policy evaluation.
    """

    name: str
    value: float
    operator: ThresholdOperator = ThresholdOperator.GE
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name or not str(self.name).strip():
            raise ValueError("PolicyThreshold.name is required.")
        if not isinstance(self.operator, ThresholdOperator):
            raise ValueError(f"Invalid operator: {self.operator}")

    def evaluate(self, actual: float) -> tuple[PolicyDecision, str]:
        """Evaluate ``actual`` against this threshold.

        Returns ``(decision, explanation)`` where the explanation records the
        comparison in a human-readable form.
        """
        passed = {
            ThresholdOperator.GE: actual >= self.value,
            ThresholdOperator.GT: actual > self.value,
            ThresholdOperator.LE: actual <= self.value,
            ThresholdOperator.LT: actual < self.value,
            ThresholdOperator.EQ: actual == self.value,
            ThresholdOperator.NE: actual != self.value,
        }[self.operator]

        comparison = {
            ThresholdOperator.GE: ">=",
            ThresholdOperator.GT: ">",
            ThresholdOperator.LE: "<=",
            ThresholdOperator.LT: "<",
            ThresholdOperator.EQ: "==",
            ThresholdOperator.NE: "!=",
        }[self.operator]

        decision = PolicyDecision.PASS if passed else PolicyDecision.FAIL
        explanation = (
            f"{self.name}: {actual} {comparison} {self.value} -> {decision.value.upper()}"
        )
        return decision, explanation


@dataclass(frozen=True)
class PolicyRule:
    """A policy rule that combines thresholds for a specific area.

    Rules are the basic units of policy evaluation.
    """

    rule_id: str
    area: PolicyArea
    thresholds: tuple[PolicyThreshold, ...] = ()
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.rule_id or not str(self.rule_id).strip():
            raise ValueError("PolicyRule.rule_id is required.")
        if not isinstance(self.area, PolicyArea):
            raise ValueError(f"Invalid area: {self.area}")


@dataclass(frozen=True)
class Policy:
    """A policy: a named, versioned collection of rules and thresholds.

    Policies define the evaluation rules that govern an engine domain.
    """

    policy_id: str
    name: str
    version: int
    rules: tuple[PolicyRule, ...] = ()
    thresholds: tuple[PolicyThreshold, ...] = ()
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.policy_id or not str(self.policy_id).strip():
            raise ValueError("Policy.policy_id is required.")
        if not self.name or not str(self.name).strip():
            raise ValueError("Policy.name is required.")
        if self.version < 1:
            raise ValueError("Policy.version must be >= 1")


@dataclass(frozen=True)
class PolicySet:
    """A collection of policies that are evaluated together."""

    set_id: str
    name: str
    policies: tuple[Policy, ...] = ()
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __post_init__(self) -> None:
        if not self.set_id or not str(self.set_id).strip():
            raise ValueError("PolicySet.set_id is required.")
        if not self.name or not str(self.name).strip():
            raise ValueError("PolicySet.name is required.")


@dataclass(frozen=True)
class PolicyDecisionResult:
    """Result of evaluating a single policy rule.

    Contains the rule, the decision, and per-threshold results.
    """

    rule_id: str
    area: PolicyArea
    decision: PolicyDecision
    explanation: str
    threshold_results: tuple[tuple[PolicyThreshold, PolicyDecision, str], ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.explanation or not str(self.explanation).strip():
            raise ValueError("PolicyDecisionResult.explanation is required.")
        if not isinstance(self.decision, PolicyDecision):
            raise ValueError(f"Invalid policy decision: {self.decision}")


@dataclass(frozen=True)
class PolicyResult:
    """Result of evaluating a policy or policy set against a target."""

    result_id: str
    target_id: str
    target_type: str
    overall: PolicyDecision = PolicyDecision.NOT_APPLICABLE
    decisions: tuple[PolicyDecisionResult, ...] = ()
    explanation: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.overall, PolicyDecision):
            raise ValueError(f"Invalid overall decision: {self.overall}")


__all__ = [
    "PolicyArea",
    "PolicyDecision",
    "PolicyDecisionResult",
    "PolicyResult",
    "PolicyRule",
    "PolicySet",
    "PolicyThreshold",
    "ThresholdOperator",
    "Policy",
]
