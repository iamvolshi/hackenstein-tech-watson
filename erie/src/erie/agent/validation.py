"""Agent-domain validation.

Runtime invariants only. No infrastructure validation, no LLM/orchestration
checks. Validation recomputes deterministic identity and checks structural
invariants: unique capabilities, valid assignment references, state
consistency, and summary consistency.

Terminal states (completed, failed) are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.agent.identity import (
    canonical_agent_id as _canonical_agent_id,
)
from erie.agent.identity import (
    normalize_agent_name,
)
from erie.agent.models import (
    Agent,
    AgentAssignment,
    AgentAssignmentKind,
    AgentAssignmentStatus,
    AgentCapability,
    AgentIdentity,
    AgentRole,
    AgentState,
    AgentSummary,
)

__all__ = [
    "STATE_TRANSITIONS",
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "is_valid_state_transition",
    "state_allows_assignment",
    "validate_state_transition",
    "validate_agent",
    "validate_agent_identity",
    "validate_agent_capability",
    "validate_agent_assignment",
    "validate_agent_summary",
]


STATE_TRANSITIONS: dict[AgentState, frozenset[AgentState]] = {
    AgentState.CREATED: frozenset({AgentState.IDLE, AgentState.ASSIGNED, AgentState.OFFLINE, AgentState.FAILED}),
    AgentState.IDLE: frozenset({AgentState.ASSIGNED, AgentState.OFFLINE, AgentState.FAILED}),
    AgentState.ASSIGNED: frozenset({AgentState.WORKING, AgentState.WAITING, AgentState.PAUSED, AgentState.IDLE, AgentState.OFFLINE, AgentState.FAILED}),
    AgentState.WORKING: frozenset({AgentState.WAITING, AgentState.PAUSED, AgentState.COMPLETED, AgentState.FAILED, AgentState.OFFLINE, AgentState.IDLE}),
    AgentState.WAITING: frozenset({AgentState.WORKING, AgentState.PAUSED, AgentState.FAILED, AgentState.OFFLINE, AgentState.IDLE}),
    AgentState.PAUSED: frozenset({AgentState.WORKING, AgentState.WAITING, AgentState.FAILED, AgentState.OFFLINE, AgentState.IDLE}),
    AgentState.COMPLETED: frozenset(),
    AgentState.FAILED: frozenset(),
    AgentState.OFFLINE: frozenset({AgentState.IDLE, AgentState.FAILED}),
}

_ASSIGNMENT_ALLOWED_STATES = frozenset(
    {
        AgentState.ASSIGNED,
        AgentState.WORKING,
        AgentState.WAITING,
        AgentState.PAUSED,
        AgentState.COMPLETED,
    }
)


def state_allows_assignment(state: AgentState) -> bool:
    """True if an agent in ``state`` may hold an assignment."""
    return state in _ASSIGNMENT_ALLOWED_STATES


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an agent object."""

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


def is_valid_state_transition(
    current: AgentState, next_state: AgentState
) -> bool:
    """True if ``next_state`` is a valid transition from ``current``."""
    if not isinstance(current, AgentState) or not isinstance(next_state, AgentState):
        return False
    return next_state in STATE_TRANSITIONS[current]


def validate_state_transition(
    current: AgentState, next_state: AgentState
) -> ValidationResult:
    """Validate a single agent state transition."""
    issues: list[ValidationIssue] = []

    if not isinstance(current, AgentState):
        issues.append(_issue("invalid_state", f"Unknown state {current!r}."))
    if not isinstance(next_state, AgentState):
        issues.append(_issue("invalid_state", f"Unknown state {next_state!r}."))

    if not issues and not is_valid_state_transition(current, next_state):
        issues.append(
            _issue(
                "invalid_transition",
                f"State {current.value} -> {next_state.value} is not a valid transition.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def compute_summary(agent: Agent) -> AgentSummary:
    """Derive the agent summary deterministically from an agent."""
    return AgentSummary(
        agent_id=agent.agent_id,
        current_state=agent.state,
        current_role=agent.role,
        assignment_status=(
            AgentAssignmentStatus.ASSIGNED
            if agent.assignment is not None
            else AgentAssignmentStatus.UNASSIGNED
        ),
        capability_count=len(agent.capabilities),
    )


def validate_agent_identity(identity: AgentIdentity | None) -> ValidationResult:
    """Validate engine invariants of an :class:`AgentIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "AgentIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if (
        not isinstance(identity.agent_id, str)
        or not identity.agent_id
        or not identity.agent_id.startswith("agent_")
    ):
        issues.append(_issue("invalid_agent_id", "agent_id must be a 'agent_' id."))

    if not identity.agent_name or not str(identity.agent_name).strip():
        issues.append(_issue("missing_agent_name", "agent_name must be non-empty."))

    if normalize_agent_name(identity.agent_name):
        expected = _canonical_agent_id(
            identity.agent_name, schema_version=identity.schema_version
        )
        if identity.agent_id != expected:
            issues.append(
                _issue(
                    "agent_id_mismatch",
                    f"agent_id {identity.agent_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_agent_capability(
    capability: AgentCapability | None,
) -> ValidationResult:
    """Validate an :class:`AgentCapability`: id and reference."""
    if capability is None:
        return ValidationResult.fail(
            _issue("missing_capability", "AgentCapability must not be null.")
        )
    if not isinstance(capability, AgentCapability):
        return ValidationResult.fail(
            _issue(
                "invalid_capability",
                f"AgentCapability must be an AgentCapability, got {type(capability).__name__}.",
            )
        )

    issues: list[ValidationIssue] = []

    if not capability.capability_id or not str(capability.capability_id).strip():
        issues.append(
            _issue(
                "missing_capability_id",
                "AgentCapability.capability_id is required.",
            )
        )

    if not capability.capability_reference or not str(
        capability.capability_reference
    ).strip():
        issues.append(
            _issue(
                "missing_capability_reference",
                "AgentCapability.capability_reference is required.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_agent_assignment(
    assignment: AgentAssignment | None,
) -> ValidationResult:
    """Validate an :class:`AgentAssignment`: id, kind, reference."""
    if assignment is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not assignment.assignment_id or not str(assignment.assignment_id).strip():
        issues.append(
            _issue(
                "missing_assignment_id",
                "AgentAssignment.assignment_id is required.",
            )
        )

    if not isinstance(assignment.kind, AgentAssignmentKind):
        issues.append(
            _issue("invalid_kind", f"Unknown assignment kind {assignment.kind!r}.")
        )

    if not assignment.reference or not str(assignment.reference).strip():
        issues.append(
            _issue("missing_reference", "AgentAssignment.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_agent_summary(summary: AgentSummary | None) -> ValidationResult:
    """Validate an :class:`AgentSummary`: state, role, status, counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not isinstance(summary.current_state, AgentState):
        issues.append(_issue("invalid_state", f"Unknown state {summary.current_state!r}."))

    if summary.current_role is not None and not isinstance(summary.current_role, AgentRole):
        issues.append(
            _issue("invalid_role", f"Unknown role {summary.current_role!r}.")
        )

    if not isinstance(summary.assignment_status, AgentAssignmentStatus):
        issues.append(
            _issue(
                "invalid_assignment_status",
                f"Unknown assignment status {summary.assignment_status!r}.",
            )
        )

    if summary.capability_count < 0:
        issues.append(
            _issue("negative_count", "AgentSummary.capability_count must be non-negative.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(
    stored: AgentSummary | None, computed: AgentSummary | None
) -> bool:
    if stored is None or computed is None:
        return stored is None and computed is None
    return (
        stored.agent_id == computed.agent_id
        and stored.current_state == computed.current_state
        and stored.current_role == computed.current_role
        and stored.assignment_status == computed.assignment_status
        and stored.capability_count == computed.capability_count
    )


def validate_agent(agent: Agent | None) -> ValidationResult:
    """Validate an :class:`Agent`: identity, role, capabilities, assignment."""
    if agent is None:
        return ValidationResult.fail(
            _issue("missing_agent", "Agent must not be null.")
        )

    issues: list[ValidationIssue] = []

    if (
        not isinstance(agent.agent_id, str)
        or not agent.agent_id
        or not agent.agent_id.startswith("agent_")
    ):
        issues.append(_issue("invalid_agent_id", "agent_id must be a 'agent_' id."))

    if normalize_agent_name(agent.agent_name):
        expected = _canonical_agent_id(
            agent.agent_name, schema_version=agent.schema_version
        )
        if agent.agent_id != expected:
            issues.append(
                _issue(
                    "agent_id_mismatch",
                    f"agent_id {agent.agent_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    if not isinstance(agent.role, AgentRole):
        issues.append(_issue("invalid_role", f"Unknown role {agent.role!r}."))

    if not isinstance(agent.state, AgentState):
        issues.append(_issue("invalid_state", f"Unknown state {agent.state!r}."))

    # Capability integrity: unique capability ids.
    capability_ids: set[str] = set()
    for i, capability in enumerate(agent.capabilities):
        capability_result = validate_agent_capability(capability)
        for issue in capability_result.issues:
            issues.append(_issue(issue.code, f"Capability {i}: {issue.message}"))
        if not isinstance(capability, AgentCapability):
            continue
        if capability.capability_id in capability_ids:
            issues.append(
                _issue(
                    "duplicate_capability_id",
                    f"Duplicate capability_id {capability.capability_id!r}.",
                )
            )
        capability_ids.add(capability.capability_id)

    # Assignment integrity.
    assignment_result = validate_agent_assignment(agent.assignment)
    for issue in assignment_result.issues:
        issues.append(issue)

    # State consistency: ASSIGNED requires an assignment; an assignment implies
    # an active working state.
    if agent.state == AgentState.ASSIGNED and agent.assignment is None:
        issues.append(
            _issue(
                "assigned_without_assignment",
                "An assigned agent must have an assignment.",
            )
        )
    if agent.assignment is not None and not state_allows_assignment(agent.state):
        issues.append(
            _issue(
                "assignment_without_active_state",
                "An assignment requires an active or completed working state.",
            )
        )

    # Summary consistency. Derivation requires valid enums; when the role
    # or state is invalid the corresponding issues are already recorded
    # above, so a derivation failure is reported as an issue, not raised.
    try:
        computed_summary = compute_summary(agent)
    except ValueError as exc:
        issues.append(
            _issue(
                "summary_derivation",
                f"Agent.summary cannot be derived: {exc}",
            )
        )
    else:
        if not _summary_fields_match(agent.summary, computed_summary):
            issues.append(
                _issue("summary_consistency", "Agent.summary must match the derived summary.")
            )
    summary_result = validate_agent_summary(agent.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
