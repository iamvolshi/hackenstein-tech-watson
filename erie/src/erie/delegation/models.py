"""Delegation-domain models.

The Delegation Domain models the semantic transfer of responsibility between
runtime participants. A Delegation answers one question:

  Which runtime participant is responsible for which semantic responsibility?

It references one assigning Agent or Specialist, one receiving Agent or
Specialist, and one delegated engine object. Delegation assigns responsibility
only — it never executes work, never schedules work, and never orchestrates
work. It owns references only.

Delegations reference the runtime and engine domains (runtime, agent,
specialist, session, objective, workflow, decision, strategy, capability) but
own none of them.

All models are frozen dataclasses with ``__post_init__`` bounds checking.
Identity never depends on UUIDs, timestamps, runtime state, or randomness.
States and policies are descriptive only — they never perform work and never
enforce runtime behavior. Terminal states are never regressed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class DelegationState(StrEnum):
    """Descriptive lifecycle state of a delegation.

    State is descriptive only — it never performs work. Terminal states are
    never regressed.
    """

    CREATED = "created"
    OFFERED = "offered"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DelegationPolicy(StrEnum):
    """Semantic delegation constraints.

    Policies describe delegation rules only — they never enforce runtime
    behavior.
    """

    ALLOWED = "allowed"
    RESTRICTED = "restricted"
    PROHIBITED = "prohibited"
    REQUIRED_APPROVAL = "required_approval"


class DelegationAssignmentKind(StrEnum):
    """Kind of engine object a delegation assignment references."""

    OBJECTIVE = "objective"
    WORKFLOW = "workflow"
    DECISION = "decision"
    STRATEGY = "strategy"
    SESSION = "session"


@dataclass(frozen=True)
class DelegationAssignment:
    """The delegated responsibility.

    References an engine object only — assignments never perform execution,
    never schedule work, and never orchestrate work.
    """

    assignment_id: str
    kind: DelegationAssignmentKind
    reference: str
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.assignment_id or not str(self.assignment_id).strip():
            raise ValueError("DelegationAssignment.assignment_id is required.")
        if not isinstance(self.kind, DelegationAssignmentKind):
            raise ValueError(
                f"DelegationAssignment.kind is invalid: {self.kind!r}."
            )
        if not self.reference or not str(self.reference).strip():
            raise ValueError("DelegationAssignment.reference is required.")


@dataclass(frozen=True)
class DelegationChain:
    """Immutable delegation lineage.

    Records the origin of the responsibility, the current owner, and the
    previous owners. A chain never rewrites history — each delegation record
    carries its own immutable chain snapshot.
    """

    origin: str
    current_owner: str
    previous_owners: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.origin or not str(self.origin).strip():
            raise ValueError("DelegationChain.origin is required.")
        if not self.current_owner or not str(self.current_owner).strip():
            raise ValueError("DelegationChain.current_owner is required.")

    @property
    def chain_depth(self) -> int:
        """Number of participants who have held the responsibility."""
        return len(self.previous_owners) + 2

    @property
    def delegation_count(self) -> int:
        """Number of delegation records in the lineage."""
        return len(self.previous_owners) + 1


@dataclass(frozen=True)
class DelegationSummary:
    """Immutable, derived summary of a delegation.

    Contains only derived delegation information.
    """

    delegation_id: str = ""
    source_id: str = ""
    target_id: str = ""
    assignment_id: str = ""
    assignment_kind: DelegationAssignmentKind | None = None
    policy: DelegationPolicy = DelegationPolicy.ALLOWED
    assignment_state: DelegationState = DelegationState.CREATED
    current_owner: str = ""
    chain_depth: int = 1
    delegation_count: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.assignment_kind is not None and self.assignment_kind not in (
            DelegationAssignmentKind
        ):
            raise ValueError(
                f"DelegationSummary.assignment_kind is invalid: {self.assignment_kind!r}."
            )
        if not isinstance(self.policy, DelegationPolicy):
            raise ValueError(
                f"DelegationSummary.policy is invalid: {self.policy!r}."
            )
        if not isinstance(self.assignment_state, DelegationState):
            raise ValueError(
                f"DelegationSummary.assignment_state is invalid: {self.assignment_state!r}."
            )
        for name in ("chain_depth", "delegation_count"):
            val = getattr(self, name)
            if val < 1:
                raise ValueError(
                    f"DelegationSummary.{name} must be positive, got {val}."
                )


@dataclass(frozen=True)
class DelegationIdentity:
    """The deterministic identity bundle for a delegation.

    ``delegation_id`` is derived from the source id + target id + assignment
    reference + schema version. Never a UUID, timestamp, runtime state, or
    randomness.
    """

    delegation_id: str
    source_id: str
    target_id: str
    assignment_reference: str
    schema_version: int = 1


@dataclass(frozen=True)
class Delegation:
    """A complete, immutable representation of one transfer of responsibility.

    References one assigning participant, one receiving participant, and one
    delegated engine object. A Delegation assigns responsibility only — it
    does not execute work, schedule work, or orchestrate work.
    """

    delegation_id: str
    source_id: str
    target_id: str
    assignment: DelegationAssignment
    policy: DelegationPolicy = DelegationPolicy.ALLOWED
    state: DelegationState = DelegationState.CREATED
    chain: DelegationChain | None = None
    summary: DelegationSummary = field(default_factory=DelegationSummary)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = 1

    def __str__(self) -> str:
        return self.delegation_id


__all__ = [
    "Delegation",
    "DelegationAssignment",
    "DelegationAssignmentKind",
    "DelegationChain",
    "DelegationIdentity",
    "DelegationPolicy",
    "DelegationState",
    "DelegationSummary",
]
