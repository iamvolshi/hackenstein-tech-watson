"""Delegation-domain validation.

Runtime invariants only. No infrastructure validation, no LLM/orchestration
checks. Validation recomputes deterministic identity and checks structural
invariants: valid participant references, source != target, assignment
integrity, chain integrity, policy consistency, state validity, and summary
consistency.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.delegation.identity import (
    canonical_delegation_id as _canonical_delegation_id,
)
from erie.delegation.identity import (
    is_participant_id,
    normalize_participant_id,
)
from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationAssignmentKind,
    DelegationChain,
    DelegationIdentity,
    DelegationPolicy,
    DelegationState,
    DelegationSummary,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "compute_summary",
    "validate_delegation",
    "validate_delegation_identity",
    "validate_delegation_assignment",
    "validate_delegation_chain",
    "validate_delegation_policy",
    "validate_delegation_state",
    "validate_delegation_summary",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a delegation object."""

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


def compute_summary(delegation: Delegation) -> DelegationSummary:
    """Derive the delegation summary deterministically from a delegation."""
    return DelegationSummary(
        delegation_id=delegation.delegation_id,
        source_id=delegation.source_id,
        target_id=delegation.target_id,
        assignment_id=delegation.assignment.assignment_id,
        assignment_kind=delegation.assignment.kind,
        policy=delegation.policy,
        assignment_state=delegation.state,
        current_owner=delegation.chain.current_owner
        if delegation.chain is not None
        else "",
        chain_depth=delegation.chain.chain_depth
        if delegation.chain is not None
        else 1,
        delegation_count=delegation.chain.delegation_count
        if delegation.chain is not None
        else 1,
    )


def validate_delegation_identity(
    identity: DelegationIdentity | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`DelegationIdentity`."""
    if identity is None:
        return ValidationResult.fail(
            _issue("missing_identity", "DelegationIdentity must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not identity.delegation_id or not identity.delegation_id.startswith(
        "delegation_"
    ):
        issues.append(
            _issue(
                "invalid_delegation_id",
                "delegation_id must be a 'delegation_' id.",
            )
        )

    if not is_participant_id(identity.source_id):
        issues.append(
            _issue(
                "invalid_source",
                "source_id must reference an Agent or Specialist.",
            )
        )

    if not is_participant_id(identity.target_id):
        issues.append(
            _issue(
                "invalid_target",
                "target_id must reference an Agent or Specialist.",
            )
        )

    if identity.source_id == identity.target_id:
        issues.append(
            _issue(
                "source_equals_target",
                "A delegation cannot reference the same participant twice.",
            )
        )

    if (
        normalize_participant_id(identity.source_id)
        and normalize_participant_id(identity.target_id)
        and str(identity.assignment_reference).strip()
    ):
        expected = _canonical_delegation_id(
            identity.source_id,
            identity.target_id,
            identity.assignment_reference,
            schema_version=identity.schema_version,
        )
        if identity.delegation_id != expected:
            issues.append(
                _issue(
                    "delegation_id_mismatch",
                    f"delegation_id {identity.delegation_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_delegation_assignment(
    assignment: DelegationAssignment | None,
) -> ValidationResult:
    """Validate a :class:`DelegationAssignment`: id, kind, reference."""
    if assignment is None:
        return ValidationResult.fail(
            _issue("missing_assignment", "DelegationAssignment must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not assignment.assignment_id or not str(assignment.assignment_id).strip():
        issues.append(
            _issue(
                "missing_assignment_id",
                "DelegationAssignment.assignment_id is required.",
            )
        )

    if not isinstance(assignment.kind, DelegationAssignmentKind):
        issues.append(
            _issue(
                "invalid_assignment_kind",
                f"Unknown assignment kind {assignment.kind!r}.",
            )
        )

    if not assignment.reference or not str(assignment.reference).strip():
        issues.append(
            _issue("missing_reference", "DelegationAssignment.reference is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_delegation_chain(
    chain: DelegationChain | None,
) -> ValidationResult:
    """Validate a :class:`DelegationChain`: lineage integrity."""
    if chain is None:
        return ValidationResult.fail(
            _issue("missing_chain", "DelegationChain must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not is_participant_id(chain.origin):
        issues.append(
            _issue(
                "invalid_origin",
                "Chain origin must reference an Agent or Specialist.",
            )
        )

    if not is_participant_id(chain.current_owner):
        issues.append(
            _issue(
                "invalid_current_owner",
                "Chain current_owner must reference an Agent or Specialist.",
            )
        )

    previous_owners = chain.previous_owners
    if any(not is_participant_id(owner) for owner in previous_owners):
        issues.append(
            _issue(
                "invalid_previous_owner",
                "Every previous owner must reference an Agent or Specialist.",
            )
        )

    if len(previous_owners) != len(set(previous_owners)):
        issues.append(
            _issue(
                "duplicate_previous_owner",
                "A participant may appear at most once in previous_owners.",
            )
        )

    if chain.current_owner in previous_owners:
        issues.append(
            _issue(
                "current_owner_in_history",
                "current_owner must not appear in previous_owners.",
            )
        )

    if chain.origin in previous_owners:
        issues.append(
            _issue(
                "origin_in_history",
                "origin must not appear in previous_owners.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_delegation_policy(
    policy: DelegationPolicy | None,
) -> ValidationResult:
    """Validate a :class:`DelegationPolicy` value."""
    if policy is None:
        return ValidationResult.fail(
            _issue("missing_policy", "DelegationPolicy must not be null.")
        )
    if not isinstance(policy, DelegationPolicy):
        return ValidationResult.fail(
            _issue("invalid_policy", f"Unknown policy {policy!r}.")
        )
    return ValidationResult.ok()


def validate_delegation_state(
    state: DelegationState | None,
) -> ValidationResult:
    """Validate a :class:`DelegationState` value."""
    if state is None:
        return ValidationResult.fail(
            _issue("missing_state", "DelegationState must not be null.")
        )
    if not isinstance(state, DelegationState):
        return ValidationResult.fail(
            _issue("invalid_state", f"Unknown state {state!r}.")
        )
    return ValidationResult.ok()


def validate_delegation_summary(
    summary: DelegationSummary | None,
) -> ValidationResult:
    """Validate a :class:`DelegationSummary`: enums and derived counts."""
    if summary is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if (
        summary.assignment_kind is not None
        and not isinstance(summary.assignment_kind, DelegationAssignmentKind)
    ):
        issues.append(
            _issue(
                "invalid_assignment_kind",
                f"Unknown assignment kind {summary.assignment_kind!r}.",
            )
        )

    if not isinstance(summary.policy, DelegationPolicy):
        issues.append(
            _issue("invalid_policy", f"Unknown policy {summary.policy!r}.")
        )

    if not isinstance(summary.assignment_state, DelegationState):
        issues.append(
            _issue("invalid_state", f"Unknown state {summary.assignment_state!r}.")
        )

    for name in ("chain_depth", "delegation_count"):
        val = getattr(summary, name)
        if val < 1:
            issues.append(
                _issue(
                    "non_positive_count",
                    f"DelegationSummary.{name} must be positive.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def _summary_fields_match(stored: DelegationSummary, computed: DelegationSummary) -> bool:
    return (
        stored.delegation_id == computed.delegation_id
        and stored.source_id == computed.source_id
        and stored.target_id == computed.target_id
        and stored.assignment_id == computed.assignment_id
        and stored.assignment_kind == computed.assignment_kind
        and stored.policy == computed.policy
        and stored.assignment_state == computed.assignment_state
        and stored.current_owner == computed.current_owner
        and stored.chain_depth == computed.chain_depth
        and stored.delegation_count == computed.delegation_count
    )


def validate_delegation(delegation: Delegation | None) -> ValidationResult:
    """Validate a :class:`Delegation`: identity, participants, assignment,
    chain, policy, state, and summary."""
    if delegation is None:
        return ValidationResult.fail(
            _issue("missing_delegation", "Delegation must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not delegation.delegation_id or not delegation.delegation_id.startswith(
        "delegation_"
    ):
        issues.append(
            _issue(
                "invalid_delegation_id",
                "delegation_id must be a 'delegation_' id.",
            )
        )

    if not is_participant_id(delegation.source_id):
        issues.append(
            _issue(
                "invalid_source",
                "source_id must reference an Agent or Specialist.",
            )
        )

    if not is_participant_id(delegation.target_id):
        issues.append(
            _issue(
                "invalid_target",
                "target_id must reference an Agent or Specialist.",
            )
        )

    if delegation.source_id == delegation.target_id:
        issues.append(
            _issue(
                "source_equals_target",
                "A delegation cannot reference the same participant twice.",
            )
        )

    if (
        normalize_participant_id(delegation.source_id)
        and normalize_participant_id(delegation.target_id)
    ):
        expected = _canonical_delegation_id(
            delegation.source_id,
            delegation.target_id,
            delegation.assignment.reference,
            schema_version=delegation.schema_version,
        )
        if delegation.delegation_id != expected:
            issues.append(
                _issue(
                    "delegation_id_mismatch",
                    f"delegation_id {delegation.delegation_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    assignment_result = validate_delegation_assignment(delegation.assignment)
    for issue in assignment_result.issues:
        issues.append(issue)

    policy_result = validate_delegation_policy(delegation.policy)
    for issue in policy_result.issues:
        issues.append(issue)

    state_result = validate_delegation_state(delegation.state)
    for issue in state_result.issues:
        issues.append(issue)

    chain_result = validate_delegation_chain(delegation.chain)
    for issue in chain_result.issues:
        issues.append(issue)

    if delegation.chain is not None:
        if delegation.chain.current_owner != delegation.target_id:
            issues.append(
                _issue(
                    "current_owner_mismatch",
                    "Chain current_owner must equal the delegation target.",
                )
            )

    computed_summary = compute_summary(delegation)
    if not _summary_fields_match(delegation.summary, computed_summary):
        issues.append(
            _issue(
                "summary_consistency",
                "Delegation.summary must match the derived summary.",
            )
        )
    summary_result = validate_delegation_summary(delegation.summary)
    for issue in summary_result.issues:
        issues.append(issue)

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
