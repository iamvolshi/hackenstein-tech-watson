"""Centralized claim status transition validation.

From SHERLOCK the claim status lifecycle is a 7-state enumeration
(claimModel.js:4-7). SHERLOCK does not publish a claim-*status* state
machine (unlike the Chronos lifecycle in CHRONOS_LIFECYCLE.md), so the
transition rules here encode the conservative, audit-required invariant:

  claims may not regress from a stronger epistemic state to a weaker one,
  except where Sherlock explicitly permits it (disputed/contradicted are
  terminal-negative states reachable from any positive state; unknown is
  the initial/default state reachable only by explicit reclassification).

This centralizes the rule so it is not scattered (OCME-008 §State Transitions).
"""

from __future__ import annotations

from dataclasses import dataclass

from erie.claims.models import ClaimStatus

#: Permitted transitions. A claim may move only along listed edges;
#: ``from -> set(to)`` is the reachable set from ``from``.
VALID_TRANSITIONS: dict[ClaimStatus, frozenset[ClaimStatus]] = {
    # unknown is the initial state; can become anything.
    ClaimStatus.UNKNOWN: frozenset(
        {
            ClaimStatus.POSSIBLE,
            ClaimStatus.LIKELY,
            ClaimStatus.SUPPORTED,
            ClaimStatus.CONFIRMED,
            ClaimStatus.DISPUTED,
            ClaimStatus.CONTRADICTED,
            ClaimStatus.UNKNOWN,
        }
    ),
    # Weaker epistemic states may strengthen forward only.
    ClaimStatus.POSSIBLE: frozenset(
        {
            ClaimStatus.POSSIBLE,
            ClaimStatus.LIKELY,
            ClaimStatus.SUPPORTED,
            ClaimStatus.CONFIRMED,
            ClaimStatus.DISPUTED,
            ClaimStatus.CONTRADICTED,
        }
    ),
    ClaimStatus.LIKELY: frozenset(
        {
            ClaimStatus.LIKELY,
            ClaimStatus.SUPPORTED,
            ClaimStatus.CONFIRMED,
            ClaimStatus.DISPUTED,
            ClaimStatus.CONTRADICTED,
        }
    ),
    ClaimStatus.SUPPORTED: frozenset(
        {
            ClaimStatus.SUPPORTED,
            ClaimStatus.CONFIRMED,
            ClaimStatus.DISPUTED,
            ClaimStatus.CONTRADICTED,
        }
    ),
    ClaimStatus.CONFIRMED: frozenset(
        {ClaimStatus.CONFIRMED, ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED}
    ),
    # Negative states are terminal: once disputed/contradicted, a claim may
    # only recover via explicit reclassification recorded as a revision.
    ClaimStatus.DISPUTED: frozenset({ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED}),
    ClaimStatus.CONTRADICTED: frozenset({ClaimStatus.CONTRADICTED}),
}

#: Positive (epistemically strong) statuses.
POSITIVE_STATUSES: frozenset[ClaimStatus] = frozenset(
    {ClaimStatus.POSSIBLE, ClaimStatus.LIKELY, ClaimStatus.SUPPORTED, ClaimStatus.CONFIRMED}
)

#: Negative (epistemically weak/terminal) statuses.
NEGATIVE_STATUSES: frozenset[ClaimStatus] = frozenset(
    {ClaimStatus.DISPUTED, ClaimStatus.CONTRADICTED, ClaimStatus.UNKNOWN}
)


@dataclass(frozen=True)
class TransitionResult:
    """Outcome of a transition attempt."""

    allowed: bool
    reason: str = ""


def can_transition(current: ClaimStatus, target: ClaimStatus) -> bool:
    """True iff ``current -> target`` is an allowed claim status transition."""
    if not isinstance(current, ClaimStatus) or not isinstance(target, ClaimStatus):
        return False
    if current == target:
        return True
    return target in VALID_TRANSITIONS.get(current, frozenset())


def check_transition(current: ClaimStatus, target: ClaimStatus) -> TransitionResult:
    """Validate a claim status transition; raises :class:`TransitionError` if illegal."""
    if not isinstance(current, ClaimStatus) or not isinstance(target, ClaimStatus):
        raise ValueError("current and target must be ClaimStatus values.")
    result = TransitionResult(
        allowed=can_transition(current, target),
        reason=f"{current.value} -> {target.value}",
    )
    if not result.allowed:
        raise TransitionError(current, target)
    return result


class TransitionError(ValueError):
    """Raised when a claim status transition is illegal."""

    def __init__(self, current: ClaimStatus, target: ClaimStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(
            f"Illegal claim status transition: {current.value} -> {target.value}"
        )
