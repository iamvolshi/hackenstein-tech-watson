"""Engine-semantic claim validation.

Preserved from SHERLOCK (claimEngine.js:49-61 minimum statement length;
:74 confidence clamp; :198-201 relationship validation).
Validation is **engine semantics only** — no UI rules, no persistence rules
(OCME-008 §Validation).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite

from erie.claims.identity import claim_id, is_stable
from erie.claims.models import (
    Claim,
    ClaimStatus,
    RelationshipType,
    confidence_to_status,
)
from erie.claims.transitions import TransitionError, can_transition

MIN_STATEMENT_LENGTH = 10
MIN_STATEMENT_LENGTH_MSG = "Claim statement must be at least 10 characters."

#: Statuses reachable only through the lifecycle (transition_claim_status),
#: never derivable from confidence — exempt from the status-derivation check.
_LIFECYCLE_DERIVED_STATUSES = frozenset(
    {ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED}
)


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a claim."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid


def validate_claim(claim: Claim | None) -> ValidationResult:
    """Validate engine-semantic invariants of a Claim."""
    issues: list[ValidationIssue] = []

    if claim is None:
        issues.append(ValidationIssue("missing_claim", "Claim must not be null."))
        return ValidationResult(valid=False, issues=tuple(issues))

    # Required identity (claimEngine.js:41-43 deterministic id; statement present).
    if not is_stable(claim.statement):
        issues.append(
            ValidationIssue("missing_statement", "Claim statement is required.")
        )
    elif len(claim.statement) < MIN_STATEMENT_LENGTH:
        issues.append(
            ValidationIssue(
                "statement_too_short",
                f"Claim statement must be at least {MIN_STATEMENT_LENGTH} characters.",
            )
        )

    # Identity stability (claimEngine.js:64-68 idempotency): id must match
    # recomputation from the statement.
    expected = claim_id(claim.statement) if is_stable(claim.statement) else ""
    if claim.claim_id != expected:
        issues.append(
            ValidationIssue(
                "identity_mismatch",
                f"claim_id {claim.claim_id!r} does not match deterministic id {expected!r}.",
            )
        )

    # Confidence clamp (claimEngine.js:74) + status derivation (claimModel.js:55-62).
    confidence_is_number = (
        isinstance(claim.confidence, (int, float))
        and not isinstance(claim.confidence, bool)
    )
    confidence_is_finite = (
        confidence_is_number and isfinite(claim.confidence)
    )
    confidence_in_range = (
        confidence_is_finite and 0.0 <= claim.confidence <= 1.0
    )
    if not confidence_in_range:
        issues.append(
            ValidationIssue(
                "confidence_out_of_range",
                "Confidence must be a finite number in [0, 1].",
            )
        )
    status_is_valid = isinstance(claim.status, ClaimStatus)
    if not status_is_valid:
        issues.append(
            ValidationIssue(
                "invalid_status",
                f"Claim.status must be a ClaimStatus, got {claim.status!r}.",
            )
        )

    # DISPUTED and CONTRADICTED are lifecycle-derived terminal states reached
    # via transition_claim_status (claims/transitions.py) — confidence can
    # never derive them, so they are exempt from the derivation check.
    if (
        confidence_in_range
        and status_is_valid
        and claim.status not in _LIFECYCLE_DERIVED_STATUSES
    ):
        expected_status = confidence_to_status(claim.confidence)
        if claim.status != expected_status:
            issues.append(
                ValidationIssue(
                    "status_mismatch",
                    f"Status {claim.status.value!r} inconsistent with confidence "
                    f"{claim.confidence}; expected {expected_status.value!r}.",
                )
            )

    # Revision sanity (claimEngine.js:119-123 revision-type rules).
    if claim.revision_count < 1:
        issues.append(
            ValidationIssue(
                "invalid_revision_count",
                "revision_count must be >= 1.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_relationship_type(
    relationship_type: str | RelationshipType,
) -> bool:
    """True iff ``relationship_type`` is an allowed claim relationship
    (claimEngine.js:199-200)."""
    try:
        RelationshipType(relationship_type)
    except ValueError:
        return False
    return True


def validate_status_transition(
    current: ClaimStatus, target: ClaimStatus
) -> tuple[bool, str]:
    """Validate a claim status transition; returns (ok, reason)."""
    if not isinstance(current, ClaimStatus) or not isinstance(target, ClaimStatus):
        return False, f"Invalid claim status transition: {current!r} -> {target!r}"
    try:
        allowed = can_transition(current, target)
        return allowed, f"{current.value} -> {target.value}" if allowed else (
            f"Illegal transition: {current.value} -> {target.value}"
        )
    except TransitionError as exc:
        return False, str(exc)
