"""Governance-domain validation.

Runtime invariants only. No authorization validation, no infrastructure
validation. Validation recomputes deterministic identity and checks structural
invariants: valid runtime/session/capability references, unique rules, unique
policies, policy integrity (rule references resolve), decision integrity, state
validity, and summary consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.governance.identity import (
    canonical_governance_id as _canonical_governance_id,
)
from erie.governance.identity import (
    is_capability_id,
    is_runtime_id,
    is_session_id,
    normalize_policy_name,
    normalize_runtime_id,
)
from erie.governance.models import (
    Governance,
    GovernanceDecision,
    GovernanceDecisionKind,
    GovernanceIdentity,
    GovernancePolicy,
    GovernanceRule,
    GovernanceRuleKind,
    GovernanceScope,
    GovernanceState,
    GovernanceSummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_governance",
    "validate_governance_identity",
    "validate_governance_rule",
    "validate_governance_policy",
    "validate_governance_decision",
    "validate_governance_state",
    "validate_governance_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a governance object."""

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


def compute_summary(governance: Governance) -> GovernanceSummary:
    """Derive the governance summary deterministically."""
    return GovernanceSummary(
        governance_id=governance.governance_id,
        rule_count=len(governance.rules),
        active_rule_count=sum(1 for rule in governance.rules if rule.enabled),
        policy_count=len(governance.policies),
        decision_count=len(governance.decisions),
        current_state=governance.state,
    )


def validate_governance_identity(
    identity: GovernanceIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`GovernanceIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "GovernanceIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.governance_id or not identity.governance_id.startswith(
        "governance_"
    ):
        issues.append(
            _issue(
                "invalid_governance_id",
                "governance_id must be a 'governance_' id.",
            )
        )

    if not is_runtime_id(identity.runtime_id):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if not normalize_policy_name(identity.policy_name):
        issues.append(
            _issue(
                "missing_policy_name",
                "policy_name must be non-empty.",
            )
        )

    if normalize_runtime_id(identity.runtime_id) and normalize_policy_name(
        identity.policy_name
    ):
        expected = _canonical_governance_id(
            identity.runtime_id,
            identity.policy_name,
            schema_version=identity.schema_version,
        )
        if identity.governance_id != expected:
            issues.append(
                _issue(
                    "governance_id_mismatch",
                    f"governance_id {identity.governance_id!r} does not "
                    f"match deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_governance_rule(
    rule: GovernanceRule | None,
) -> ValidationResult:
    """Validate a :class:`GovernanceRule`: id, kind, scope."""
    if rule is None:
        return ValidationResult.fail(
            _issue("missing_rule", "GovernanceRule must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not rule.rule_id or not str(rule.rule_id).strip():
        issues.append(_issue("missing_rule_id", "GovernanceRule.rule_id is required."))

    if not isinstance(rule.kind, GovernanceRuleKind):
        issues.append(
            _issue("invalid_rule_kind", f"Unknown rule kind {rule.kind!r}.")
        )

    if not isinstance(rule.scope, GovernanceScope):
        issues.append(
            _issue("invalid_scope", f"Unknown scope {rule.scope!r}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_governance_policy(
    policy: GovernancePolicy | None,
) -> ValidationResult:
    """Validate a :class:`GovernancePolicy`: id, name, rule references."""
    if policy is None:
        return ValidationResult.fail(
            _issue("missing_policy", "GovernancePolicy must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not policy.policy_id or not str(policy.policy_id).strip():
        issues.append(
            _issue("missing_policy_id", "GovernancePolicy.policy_id is required.")
        )

    if not policy.name or not str(policy.name).strip():
        issues.append(
            _issue("missing_policy_name", "GovernancePolicy.name is required.")
        )

    if not policy.rule_ids:
        issues.append(
            _issue(
                "missing_policy_rules",
                "GovernancePolicy.rule_ids must reference at least one rule.",
            )
        )

    if len(set(policy.rule_ids)) != len(policy.rule_ids):
        issues.append(
            _issue(
                "duplicate_policy_rule",
                "GovernancePolicy.rule_ids must not contain duplicates.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_governance_decision(
    decision: GovernanceDecision | None,
) -> ValidationResult:
    """Validate a :class:`GovernanceDecision`: id, kind, scope, subject."""
    if decision is None:
        return ValidationResult.fail(
            _issue("missing_decision", "GovernanceDecision must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not decision.decision_id or not str(decision.decision_id).strip():
        issues.append(
            _issue(
                "missing_decision_id",
                "GovernanceDecision.decision_id is required.",
            )
        )

    if not isinstance(decision.kind, GovernanceDecisionKind):
        issues.append(
            _issue(
                "invalid_decision_kind",
                f"Unknown decision kind {decision.kind!r}.",
            )
        )

    if not isinstance(decision.scope, GovernanceScope):
        issues.append(
            _issue("invalid_scope", f"Unknown scope {decision.scope!r}.")
        )

    if not decision.subject or not str(decision.subject).strip():
        issues.append(
            _issue(
                "missing_decision_subject",
                "GovernanceDecision.subject is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_governance_state(
    state: GovernanceState | None,
) -> ValidationResult:
    """Validate a :class:`GovernanceState` value."""
    if state is None:
        return ValidationResult.fail(
            _issue("missing_state", "GovernanceState must not be null.")
        )
    if not isinstance(state, GovernanceState):
        return ValidationResult.fail(
            _issue("invalid_state", f"Unknown state {state!r}.")
        )
    return ValidationResult.ok()


def validate_governance_summary(
    summary: GovernanceSummary | None,
) -> ValidationResult:
    """Validate a :class:`GovernanceSummary`: enum and derived counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.current_state, GovernanceState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.current_state!r}.")
        )

    for name in ("rule_count", "active_rule_count", "policy_count", "decision_count"):
        val = getattr(summary, name)
        if val < 0:
            issues.append(
                _issue(
                    "negative_count",
                    f"GovernanceSummary.{name} must be non-negative.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(
    stored: GovernanceSummary, computed: GovernanceSummary
) -> bool:
    return (
        stored.governance_id == computed.governance_id
        and stored.rule_count == computed.rule_count
        and stored.active_rule_count == computed.active_rule_count
        and stored.policy_count == computed.policy_count
        and stored.decision_count == computed.decision_count
        and stored.current_state == computed.current_state
    )


def validate_governance(
    governance: Governance | None,
) -> ValidationResult:
    """Validate a :class:`Governance`: identity, references, rules, policies,
    decisions, state, and summary."""
    if governance is None:
        return ValidationResult.fail(
            _issue("missing_governance", "Governance must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not governance.governance_id or not governance.governance_id.startswith(
        "governance_"
    ):
        issues.append(
            _issue(
                "invalid_governance_id",
                "governance_id must be a 'governance_' id.",
            )
        )

    if not is_runtime_id(governance.runtime_id):
        issues.append(
            _issue(
                "invalid_runtime",
                "runtime_id must be a 'runtime_' id.",
            )
        )

    if not normalize_policy_name(governance.policy_name):
        issues.append(
            _issue(
                "missing_policy_name",
                "policy_name must be non-empty.",
            )
        )

    if governance.session_id is not None and not is_session_id(
        governance.session_id
    ):
        issues.append(
            _issue(
                "invalid_session",
                "session_id must be a 'session_' id.",
            )
        )

    if governance.capability_id is not None and not is_capability_id(
        governance.capability_id
    ):
        issues.append(
            _issue(
                "invalid_capability",
                "capability_id must be a 'capability_' id.",
            )
        )

    if normalize_runtime_id(governance.runtime_id) and normalize_policy_name(
        governance.policy_name
    ):
        expected = _canonical_governance_id(
            governance.runtime_id,
            governance.policy_name,
            schema_version=governance.schema_version,
        )
        if governance.governance_id != expected:
            issues.append(
                _issue(
                    "governance_id_mismatch",
                    f"governance_id {governance.governance_id!r} does not "
                    f"match deterministic id {expected!r}.",
                )
            )

    state_result = validate_governance_state(governance.state)
    for issue in state_result.issues:
        issues.append(issue)

    # Rule integrity: unique rule ids, valid kinds and scopes.
    rule_ids: set[str] = set()
    for i, rule in enumerate(governance.rules):
        rule_result = validate_governance_rule(rule)
        for issue in rule_result.issues:
            issues.append(_issue(issue.code, f"Rule {i}: {issue.message}"))
        if rule.rule_id in rule_ids:
            issues.append(
                _issue(
                    "duplicate_rule_id",
                    f"Duplicate rule_id {rule.rule_id!r}.",
                )
            )
        rule_ids.add(rule.rule_id)

    # Policy integrity: unique policies, unique names, resolving rule refs.
    policy_ids: set[str] = set()
    policy_names: set[str] = set()
    for i, policy in enumerate(governance.policies):
        policy_result = validate_governance_policy(policy)
        for issue in policy_result.issues:
            issues.append(_issue(issue.code, f"Policy {i}: {issue.message}"))
        if policy.policy_id in policy_ids:
            issues.append(
                _issue(
                    "duplicate_policy_id",
                    f"Duplicate policy_id {policy.policy_id!r}.",
                )
            )
        policy_ids.add(policy.policy_id)
        if policy.name in policy_names:
            issues.append(
                _issue(
                    "duplicate_policy_name",
                    f"Duplicate policy name {policy.name!r}.",
                )
            )
        policy_names.add(policy.name)
        for ref in policy.rule_ids:
            if ref not in rule_ids:
                issues.append(
                    _issue(
                        "policy_rule_unresolved",
                        f"Policy {i}: rule_id {ref!r} does not resolve to a rule.",
                    )
                )

    # Decision integrity: unique decision ids, valid kinds and scopes.
    decision_ids: set[str] = set()
    for i, decision in enumerate(governance.decisions):
        decision_result = validate_governance_decision(decision)
        for issue in decision_result.issues:
            issues.append(_issue(issue.code, f"Decision {i}: {issue.message}"))
        if decision.decision_id in decision_ids:
            issues.append(
                _issue(
                    "duplicate_decision_id",
                    f"Duplicate decision_id {decision.decision_id!r}.",
                )
            )
        decision_ids.add(decision.decision_id)

    # Summary consistency.
    computed_summary = compute_summary(governance)
    if not _summary_fields_match(governance.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Governance.summary must match the derived summary.",
            )
        )
    summary_result = validate_governance_summary(governance.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
