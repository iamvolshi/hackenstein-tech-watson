"""Governance-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no enforcement,
no authorization, no execution, no agent invocation, no orchestration.

Governances consume the Runtime. They define policy — they never enforce
policy, never authorize execution, never invoke agents, and never orchestrate.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.governance.exceptions import (
    GovernanceCompositionError,
    GovernanceValidationError,
)
from erie.governance.identity import (
    canonical_governance_id as _canonical_governance_id,
)
from erie.governance.identity import (
    is_capability_id,
    is_runtime_id,
    is_session_id,
)
from erie.governance.models import (
    Governance,
    GovernanceDecision,
    GovernanceIdentity,
    GovernancePolicy,
    GovernanceRule,
    GovernanceState,
    GovernanceSummary,
)
from erie.governance.validation import (
    compute_summary,
    validate_governance,
    validate_governance_decision,
    validate_governance_identity,
    validate_governance_policy,
    validate_governance_rule,
    validate_governance_summary,
)

__all__ = [
    "create_governance",
    "create_identity",
    "add_rule",
    "add_policy",
    "record_decision",
    "change_state",
    "derive_summary",
    "validate",
]

TERMINAL_STATES = frozenset({GovernanceState.RETIRED})

MUTABLE_STATES = frozenset({GovernanceState.DRAFT, GovernanceState.ACTIVE})

_STATE_TRANSITIONS: dict[GovernanceState, frozenset[GovernanceState]] = {
    GovernanceState.DRAFT: frozenset(
        {GovernanceState.ACTIVE, GovernanceState.RETIRED}
    ),
    GovernanceState.ACTIVE: frozenset(
        {GovernanceState.SUPERSEDED, GovernanceState.RETIRED}
    ),
    GovernanceState.SUPERSEDED: frozenset({GovernanceState.RETIRED}),
    GovernanceState.RETIRED: frozenset(),
}


def create_identity(
    runtime_id: str,
    policy_name: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic governance_id.

    Raises :class:`GovernanceIdentityError` if the inputs are not stable.
    """
    return _canonical_governance_id(
        runtime_id,
        policy_name,
        schema_version=schema_version,
    )


def _rebuild_governance(
    governance: Governance, **overrides: Any
) -> Governance:
    """Return a new Governance with selected fields overridden (immutable)."""
    return Governance(
        governance_id=overrides.get("governance_id", governance.governance_id),
        runtime_id=overrides.get("runtime_id", governance.runtime_id),
        policy_name=overrides.get("policy_name", governance.policy_name),
        session_id=overrides.get("session_id", governance.session_id),
        capability_id=overrides.get("capability_id", governance.capability_id),
        rules=overrides.get("rules", governance.rules),
        policies=overrides.get("policies", governance.policies),
        decisions=overrides.get("decisions", governance.decisions),
        state=overrides.get("state", governance.state),
        summary=overrides.get("summary", governance.summary),
        metadata=deepcopy(overrides.get("metadata", governance.metadata)),
        schema_version=overrides.get("schema_version", governance.schema_version),
    )


def _finalize(governance: Governance) -> Governance:
    """Rebuild a governance with its derived summary and validate it."""
    rebuilt = _rebuild_governance(
        governance,
        summary=compute_summary(governance),
    )

    result = validate_governance(rebuilt)
    if not result.valid:
        raise GovernanceValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return rebuilt


def _require_mutable(governance: Governance) -> None:
    """Reject operations on a governance that is not mutable."""
    if governance.state not in MUTABLE_STATES:
        raise GovernanceCompositionError(
            f"Cannot modify a governance in state {governance.state.value!r}."
        )


def create_governance(
    runtime_id: str,
    policy_name: str,
    *,
    session_id: str | None = None,
    capability_id: str | None = None,
    state: GovernanceState = GovernanceState.DRAFT,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Governance:
    """Create a deterministic :class:`Governance`.

    A governance defines policy for a runtime; it never enforces it.
    """
    if not is_runtime_id(runtime_id):
        raise GovernanceCompositionError(
            "A governance requires a 'runtime_' id."
        )
    if not policy_name or not str(policy_name).strip():
        raise GovernanceCompositionError(
            "A governance requires a policy name."
        )
    if session_id is not None and not is_session_id(session_id):
        raise GovernanceCompositionError(
            "A session reference must be a 'session_' id."
        )
    if capability_id is not None and not is_capability_id(capability_id):
        raise GovernanceCompositionError(
            "A capability reference must be a 'capability_' id."
        )
    if not isinstance(state, GovernanceState):
        raise GovernanceCompositionError(f"Invalid state {state!r}.")

    governance_id = _canonical_governance_id(
        runtime_id,
        policy_name,
        schema_version=schema_version,
    )

    governance = Governance(
        governance_id=governance_id,
        runtime_id=runtime_id,
        policy_name=str(policy_name).strip(),
        session_id=session_id,
        capability_id=capability_id,
        rules=(),
        policies=(),
        decisions=(),
        state=state,
        summary=GovernanceSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(governance)


def add_rule(
    governance: Governance,
    rule: GovernanceRule,
) -> Governance:
    """Return a new :class:`Governance` with a rule added.

    If a rule with the same ``rule_id`` exists, the existing one is replaced.
    Rules are descriptive only — they never enforce behavior.
    """
    if governance is None:
        raise GovernanceCompositionError(
            "Cannot add a rule to a None governance."
        )
    if rule is None:
        raise GovernanceCompositionError("Cannot add a None rule.")
    _require_mutable(governance)

    rule_result = validate_governance_rule(rule)
    if not rule_result.valid:
        raise GovernanceCompositionError(
            "; ".join(i.message for i in rule_result.issues)
        )

    new_rules: list[GovernanceRule] = []
    seen = False
    for existing in governance.rules:
        if existing.rule_id == rule.rule_id:
            new_rules.append(rule)
            seen = True
        else:
            new_rules.append(existing)
    if not seen:
        new_rules.append(rule)

    return _finalize(
        _rebuild_governance(
            governance, rules=tuple(new_rules)
        )
    )


def add_policy(
    governance: Governance,
    policy: GovernancePolicy,
) -> Governance:
    """Return a new :class:`Governance` with a policy added.

    If a policy with the same ``policy_id`` exists, the existing one is
    replaced. Every referenced rule must already exist in the governance.
    Policies describe expectations — they never implement authorization.
    """
    if governance is None:
        raise GovernanceCompositionError(
            "Cannot add a policy to a None governance."
        )
    if policy is None:
        raise GovernanceCompositionError("Cannot add a None policy.")
    _require_mutable(governance)

    policy_result = validate_governance_policy(policy)
    if not policy_result.valid:
        raise GovernanceCompositionError(
            "; ".join(i.message for i in policy_result.issues)
        )

    rule_ids = {rule.rule_id for rule in governance.rules}
    for ref in policy.rule_ids:
        if ref not in rule_ids:
            raise GovernanceCompositionError(
                f"Policy {policy.policy_id!r} references unknown rule {ref!r}."
            )

    for existing in governance.policies:
        if existing.policy_id != policy.policy_id and existing.name == policy.name:
            raise GovernanceCompositionError(
                f"Duplicate policy name {policy.name!r}."
            )

    new_policies: list[GovernancePolicy] = []
    seen = False
    for existing in governance.policies:
        if existing.policy_id == policy.policy_id:
            new_policies.append(policy)
            seen = True
        else:
            new_policies.append(existing)
    if not seen:
        new_policies.append(policy)

    return _finalize(
        _rebuild_governance(
            governance, policies=tuple(new_policies)
        )
    )


def record_decision(
    governance: Governance,
    decision: GovernanceDecision,
) -> Governance:
    """Return a new :class:`Governance` with a decision recorded.

    If a decision with the same ``decision_id`` exists, the existing one is
    replaced. Decisions record semantic outcomes — they never authorize
    execution.
    """
    if governance is None:
        raise GovernanceCompositionError(
            "Cannot record a decision on a None governance."
        )
    if decision is None:
        raise GovernanceCompositionError("Cannot record a None decision.")
    _require_mutable(governance)

    decision_result = validate_governance_decision(decision)
    if not decision_result.valid:
        raise GovernanceCompositionError(
            "; ".join(i.message for i in decision_result.issues)
        )

    new_decisions: list[GovernanceDecision] = []
    seen = False
    for existing in governance.decisions:
        if existing.decision_id == decision.decision_id:
            new_decisions.append(decision)
            seen = True
        else:
            new_decisions.append(existing)
    if not seen:
        new_decisions.append(decision)

    return _finalize(
        _rebuild_governance(
            governance, decisions=tuple(new_decisions)
        )
    )


def change_state(
    governance: Governance,
    new_state: GovernanceState,
) -> Governance:
    """Return a new :class:`Governance` in ``new_state``.

    Terminal states are never regressed.
    """
    if governance is None:
        raise GovernanceCompositionError("Cannot change state on None.")
    if not isinstance(new_state, GovernanceState):
        raise GovernanceCompositionError(f"Invalid state {new_state!r}.")
    if governance.state in TERMINAL_STATES:
        raise GovernanceCompositionError(
            f"Cannot change state from terminal state {governance.state.value!r}."
        )
    allowed = _STATE_TRANSITIONS.get(governance.state, frozenset())
    if new_state not in allowed:
        raise GovernanceCompositionError(
            f"Cannot transition from {governance.state.value!r} to {new_state.value!r}."
        )
    return _finalize(_rebuild_governance(governance, state=new_state))


def derive_summary(governance: Governance) -> GovernanceSummary:
    """Derive the immutable :class:`GovernanceSummary`.

    Summary is derived only.
    """
    if governance is None:
        raise GovernanceCompositionError("Cannot derive a summary for None.")
    return compute_summary(governance)


def validate(
    obj: (
        Governance
        | GovernanceRule
        | GovernancePolicy
        | GovernanceDecision
        | GovernanceSummary
        | GovernanceIdentity
        | None
    ),
) -> Any:
    """Validate a governance object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.governance.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Governance):
        return validate_governance(obj)
    if isinstance(obj, GovernanceRule):
        return validate_governance_rule(obj)
    if isinstance(obj, GovernancePolicy):
        return validate_governance_policy(obj)
    if isinstance(obj, GovernanceDecision):
        return validate_governance_decision(obj)
    if isinstance(obj, GovernanceSummary):
        return validate_governance_summary(obj)
    if isinstance(obj, GovernanceIdentity):
        return validate_governance_identity(obj)
    return ValidationResult.ok()
