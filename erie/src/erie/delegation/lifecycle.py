"""Delegation-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no LLMs, no orchestration,
no scheduling, no agent invocation.

Delegations consume the Runtime. They assign responsibility only — they never
execute work, never invoke agents, never orchestrate, and never schedule work.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.delegation.exceptions import (
    DelegationCompositionError,
    DelegationValidationError,
)
from erie.delegation.identity import (
    canonical_delegation_id as _canonical_delegation_id,
)
from erie.delegation.identity import (
    is_participant_id,
)
from erie.delegation.models import (
    Delegation,
    DelegationAssignment,
    DelegationChain,
    DelegationIdentity,
    DelegationPolicy,
    DelegationState,
    DelegationSummary,
)
from erie.delegation.validation import (
    compute_summary,
    validate_delegation,
    validate_delegation_assignment,
    validate_delegation_chain,
    validate_delegation_identity,
    validate_delegation_summary,
)

__all__ = [
    "create_delegation",
    "create_identity",
    "accept",
    "decline",
    "withdraw",
    "complete",
    "append_chain",
    "derive_summary",
    "validate",
]

TERMINAL_STATES = frozenset(
    {
        DelegationState.DECLINED,
        DelegationState.WITHDRAWN,
        DelegationState.COMPLETED,
        DelegationState.CANCELLED,
    }
)

_ACCEPTABLE_FROM = frozenset(
    {DelegationState.CREATED, DelegationState.OFFERED}
)
_DECLINABLE_FROM = frozenset(
    {DelegationState.CREATED, DelegationState.OFFERED}
)
_WITHDRAWABLE_FROM = frozenset(
    {DelegationState.CREATED, DelegationState.OFFERED, DelegationState.ACCEPTED}
)
_COMPLETABLE_FROM = frozenset({DelegationState.ACCEPTED})
_EXTENDABLE_FROM = frozenset(
    {DelegationState.CREATED, DelegationState.OFFERED, DelegationState.ACCEPTED}
)


def create_identity(
    source_id: str,
    target_id: str,
    assignment_reference: str,
    *,
    schema_version: int = 1,
) -> str:
    """Compute the deterministic delegation_id.

    Raises :class:`DelegationIdentityError` if the inputs are not stable.
    """
    return _canonical_delegation_id(
        source_id,
        target_id,
        assignment_reference,
        schema_version=schema_version,
    )


def _rebuild_delegation(delegation: Delegation, **overrides: Any) -> Delegation:
    """Return a new Delegation with selected fields overridden (immutable)."""
    return Delegation(
        delegation_id=overrides.get("delegation_id", delegation.delegation_id),
        source_id=overrides.get("source_id", delegation.source_id),
        target_id=overrides.get("target_id", delegation.target_id),
        assignment=overrides.get("assignment", delegation.assignment),
        policy=overrides.get("policy", delegation.policy),
        state=overrides.get("state", delegation.state),
        chain=overrides.get("chain", delegation.chain),
        summary=overrides.get("summary", delegation.summary),
        metadata=deepcopy(overrides.get("metadata", delegation.metadata)),
        schema_version=overrides.get("schema_version", delegation.schema_version),
    )


def _finalize(delegation: Delegation) -> Delegation:
    """Rebuild a delegation with its derived summary and validate it."""
    rebuilt = _rebuild_delegation(delegation, summary=compute_summary(delegation))

    result = validate_delegation(rebuilt)
    if not result.valid:
        raise DelegationValidationError("; ".join(i.message for i in result.issues))
    return rebuilt


def create_delegation(
    source_id: str,
    target_id: str,
    assignment: DelegationAssignment,
    *,
    policy: DelegationPolicy = DelegationPolicy.ALLOWED,
    state: DelegationState = DelegationState.CREATED,
    metadata: dict[str, Any] | None = None,
    schema_version: int = 1,
) -> Delegation:
    """Create a deterministic :class:`Delegation` transferring responsibility.

    The delegation starts in ``created`` state. It assigns responsibility only.
    """
    if not is_participant_id(source_id):
        raise DelegationCompositionError(
            "A delegation requires an assigning Agent or Specialist."
        )
    if not is_participant_id(target_id):
        raise DelegationCompositionError(
            "A delegation requires a receiving Agent or Specialist."
        )
    if source_id == target_id:
        raise DelegationCompositionError(
            "A delegation cannot reference the same participant twice."
        )
    if assignment is None:
        raise DelegationCompositionError("A delegated assignment is required.")
    if not isinstance(policy, DelegationPolicy):
        raise DelegationCompositionError(f"Invalid policy {policy!r}.")
    if not isinstance(state, DelegationState):
        raise DelegationCompositionError(f"Invalid state {state!r}.")

    assignment_result = validate_delegation_assignment(assignment)
    if not assignment_result.valid:
        raise DelegationCompositionError(
            "; ".join(i.message for i in assignment_result.issues)
        )

    delegation_id = _canonical_delegation_id(
        source_id,
        target_id,
        assignment.reference,
        schema_version=schema_version,
    )

    delegation = Delegation(
        delegation_id=delegation_id,
        source_id=source_id,
        target_id=target_id,
        assignment=assignment,
        policy=policy,
        state=state,
        chain=DelegationChain(origin=source_id, current_owner=target_id),
        summary=DelegationSummary(),
        metadata=deepcopy(metadata or {}),
        schema_version=schema_version,
    )

    return _finalize(delegation)


def _transition(
    delegation: Delegation,
    new_state: DelegationState,
    allowed_from: frozenset[DelegationState],
) -> Delegation:
    """Return a new delegation in ``new_state`` if the transition is legal."""
    if delegation is None:
        raise DelegationCompositionError("Cannot transition a None delegation.")
    if delegation.state in TERMINAL_STATES:
        raise DelegationCompositionError(
            f"Cannot transition from terminal state {delegation.state.value!r}."
        )
    if delegation.state not in allowed_from:
        raise DelegationCompositionError(
            f"Cannot transition from {delegation.state.value!r} to {new_state.value!r}."
        )
    return _finalize(_rebuild_delegation(delegation, state=new_state))


def accept(delegation: Delegation) -> Delegation:
    """Return a new :class:`Delegation` accepted by the target."""
    return _transition(delegation, DelegationState.ACCEPTED, _ACCEPTABLE_FROM)


def decline(delegation: Delegation) -> Delegation:
    """Return a new :class:`Delegation` declined by the target.

    ``declined`` is a terminal state and is never regressed.
    """
    return _transition(delegation, DelegationState.DECLINED, _DECLINABLE_FROM)


def withdraw(delegation: Delegation) -> Delegation:
    """Return a new :class:`Delegation` withdrawn by the source.

    ``withdrawn`` is a terminal state and is never regressed.
    """
    return _transition(delegation, DelegationState.WITHDRAWN, _WITHDRAWABLE_FROM)


def complete(delegation: Delegation) -> Delegation:
    """Return a new :class:`Delegation` completed by the target.

    ``completed`` is a terminal state and is never regressed.
    """
    return _transition(delegation, DelegationState.COMPLETED, _COMPLETABLE_FROM)


def append_chain(delegation: Delegation, new_owner: str) -> Delegation:
    """Return a new :class:`Delegation` where the current owner delegates onward.

    The current owner becomes the new source, ``new_owner`` becomes the new
    target, and the chain is extended immutably — history is never rewritten.
    Because the target changes, the delegation receives a new deterministic id.
    """
    if delegation is None:
        raise DelegationCompositionError("Cannot append to a None delegation.")
    if delegation.state in TERMINAL_STATES:
        raise DelegationCompositionError(
            f"Cannot append to a delegation in terminal state {delegation.state.value!r}."
        )
    if delegation.state not in _EXTENDABLE_FROM:
        raise DelegationCompositionError(
            f"Cannot append to a delegation in state {delegation.state.value!r}."
        )
    if not is_participant_id(new_owner):
        raise DelegationCompositionError(
            "A delegated owner must be an Agent or Specialist."
        )
    if delegation.chain is None:
        raise DelegationCompositionError("Cannot append to a delegation without a chain.")
    if new_owner == delegation.chain.current_owner:
        raise DelegationCompositionError(
            "A delegation cannot be passed to its current owner."
        )

    new_source = delegation.chain.current_owner
    new_chain = DelegationChain(
        origin=delegation.chain.origin,
        current_owner=new_owner,
        previous_owners=delegation.chain.previous_owners
        + (delegation.chain.current_owner,),
    )
    new_id = _canonical_delegation_id(
        new_source,
        new_owner,
        delegation.assignment.reference,
        schema_version=delegation.schema_version,
    )

    return _finalize(
        _rebuild_delegation(
            delegation,
            delegation_id=new_id,
            source_id=new_source,
            target_id=new_owner,
            state=DelegationState.CREATED,
            chain=new_chain,
        )
    )


def derive_summary(delegation: Delegation) -> DelegationSummary:
    """Derive the immutable :class:`DelegationSummary` for a delegation.

    Summary is derived only.
    """
    if delegation is None:
        raise DelegationCompositionError("Cannot derive a summary for None.")
    return compute_summary(delegation)


def validate(
    obj: (
        Delegation
        | DelegationAssignment
        | DelegationChain
        | DelegationSummary
        | DelegationIdentity
        | None
    ),
) -> Any:
    """Validate a delegation object (convenience wrapper).

    Returns :class:`ValidationResult`.
    """
    from erie.delegation.validation import (
        ValidationIssue,
        ValidationResult,
    )

    if obj is None:
        return ValidationResult.fail(
            ValidationIssue(code="missing_object", message="Object must not be null.")
        )
    if isinstance(obj, Delegation):
        return validate_delegation(obj)
    if isinstance(obj, DelegationAssignment):
        return validate_delegation_assignment(obj)
    if isinstance(obj, DelegationChain):
        return validate_delegation_chain(obj)
    if isinstance(obj, DelegationSummary):
        return validate_delegation_summary(obj)
    if isinstance(obj, DelegationIdentity):
        return validate_delegation_identity(obj)
    return ValidationResult.ok()
