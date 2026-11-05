"""Governance-domain models.

The Governance Domain models the semantic rules that govern runtime behavior.
A Governance aggregate represents the semantic governance model for a runtime.
Governance answers one question:

  What semantic rules govern runtime behavior?

Governance defines policy. It never enforces policy, never executes policy, and
never performs authorization — it models governance only. A Governance
references a Runtime, a Session, a Capability, and Policies. It owns references
only.

Governances reference the runtime and engine domains (runtime, agent,
specialist, delegation, messaging, orchestration, session, capability) but own
none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
Rules, scopes, decisions, and states are descriptive only — they never enforce
or authorize. Terminal states are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class GovernanceState(StrEnum):
    """Descriptive lifecycle state of a governance model.

    State is descriptive only — it performs no behavior. Terminal states are
    never regressed.
    """

    DRAFT = "draft"
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class GovernanceRuleKind(StrEnum):
    """One immutable governance rule.

    Rules are descriptive only — they never enforce behavior.
    """

    APPROVAL_REQUIRED = "approval_required"
    SINGLE_OWNER = "single_owner"
    CAPABILITY_REQUIRED = "capability_required"
    DELEGATION_ALLOWED = "delegation_allowed"
    DELEGATION_PROHIBITED = "delegation_prohibited"
    SPECIALIST_REQUIRED = "specialist_required"
    REVIEW_REQUIRED = "review_required"


class GovernanceScope(StrEnum):
    """Where a governance rule applies.

    Scope is semantic only — it never enforces.
    """

    RUNTIME = "runtime"
    SESSION = "session"
    WORKFLOW = "workflow"
    OBJECTIVE = "objective"
    DELEGATION = "delegation"
    MESSAGE = "message"
    ORCHESTRATION = "orchestration"


class GovernanceDecisionKind(StrEnum):
    """A governance determination.

    A decision records a semantic outcome. It never authorizes execution.
    """

    APPROVED = "approved"
    REJECTED = "rejected"
    DEFERRED = "deferred"
    ESCALATED = "escalated"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True)
class GovernanceRule:
    """One immutable governance rule.

    Descriptive only — a rule never enforces behavior. ``enabled`` marks
    whether the rule is currently active.
    """

    rule_id: str
    kind: GovernanceRuleKind
    scope: GovernanceScope
    enabled: bool = True
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.rule_id or not str(self.rule_id).strip():
            raise ValueError("GovernanceRule.rule_id is required.")
        if not isinstance(self.kind, GovernanceRuleKind):
            raise ValueError(
                f"GovernanceRule.kind is invalid: {self.kind!r}."
            )
        if not isinstance(self.scope, GovernanceScope):
            raise ValueError(
                f"GovernanceRule.scope is invalid: {self.scope!r}."
            )


@dataclass(frozen=True)
class GovernancePolicy:
    """A named collection of governance rules.

    Policies describe runtime expectations. They never implement
    authorization. ``rule_ids`` reference rules held by the aggregate.
    """

    policy_id: str
    name: str
    rule_ids: tuple[str, ...] = ()
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.policy_id or not str(self.policy_id).strip():
            raise ValueError("GovernancePolicy.policy_id is required.")
        if not self.name or not str(self.name).strip():
            raise ValueError("GovernancePolicy.name is required.")
        if not self.rule_ids:
            raise ValueError(
                "GovernancePolicy.rule_ids must reference at least one rule."
            )
        if len(set(self.rule_ids)) != len(self.rule_ids):
            raise ValueError(
                "GovernancePolicy.rule_ids must not contain duplicates."
            )


@dataclass(frozen=True)
class GovernanceDecision:
    """A governance determination.

    Records a semantic outcome only — it never authorizes execution.
    ``subject`` references the object the determination applies to.
    """

    decision_id: str
    kind: GovernanceDecisionKind
    scope: GovernanceScope
    subject: str
    rationale: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.decision_id or not str(self.decision_id).strip():
            raise ValueError("GovernanceDecision.decision_id is required.")
        if not isinstance(self.kind, GovernanceDecisionKind):
            raise ValueError(
                f"GovernanceDecision.kind is invalid: {self.kind!r}."
            )
        if not isinstance(self.scope, GovernanceScope):
            raise ValueError(
                f"GovernanceDecision.scope is invalid: {self.scope!r}."
            )
        if not self.subject or not str(self.subject).strip():
            raise ValueError("GovernanceDecision.subject is required.")


@dataclass(frozen=True)
class GovernanceSummary:
    """Immutable, derived summary of a governance model.

    Contains only derived governance information.
    """

    governance_id: str = ""
    rule_count: int = 0
    active_rule_count: int = 0
    policy_count: int = 0
    decision_count: int = 0
    current_state: GovernanceState = GovernanceState.DRAFT
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.current_state, GovernanceState):
            raise ValueError(
                f"GovernanceSummary.current_state is invalid: {self.current_state!r}."
            )
        for name in ("rule_count", "active_rule_count", "policy_count", "decision_count"):
            val = getattr(self, name)
            if val < 0:
                raise ValueError(
                    f"GovernanceSummary.{name} must be non-negative, got {val}."
                )


@dataclass(frozen=True)
class GovernanceIdentity:
    """The deterministic identity bundle for a governance model.

    ``governance_id`` is derived from the runtime id + policy name + schema
    version. Never a UUID, timestamp, runtime state, or randomness.
    """

    governance_id: str
    runtime_id: str
    policy_name: str
    schema_version: int = 1


@dataclass(frozen=True)
class Governance:
    """A complete, immutable governance model for a runtime.

    References a Runtime, a Session, a Capability, and Policies. Governance
    defines policy — it never enforces policy, never authorizes execution, and
    never invokes agents.
    """

    governance_id: str
    runtime_id: str
    policy_name: str
    session_id: str | None = None
    capability_id: str | None = None
    rules: tuple[GovernanceRule, ...] = ()
    policies: tuple[GovernancePolicy, ...] = ()
    decisions: tuple[GovernanceDecision, ...] = ()
    state: GovernanceState = GovernanceState.DRAFT
    summary: GovernanceSummary = field(default_factory=GovernanceSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.governance_id


__all__ = [
    "Governance",
    "GovernanceDecision",
    "GovernanceDecisionKind",
    "GovernanceIdentity",
    "GovernancePolicy",
    "GovernanceRule",
    "GovernanceRuleKind",
    "GovernanceScope",
    "GovernanceState",
    "GovernanceSummary",
]
