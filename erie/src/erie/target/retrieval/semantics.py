"""Shared semantic gates for the retrieval answer stack.

Single source of truth for the decisions that understanding, sufficiency,
and readiness must apply identically:

- whether a criterion is effectively satisfied (itself or via its
  alternative group);
- whether an alternative group is satisfied;
- required/blocking and required-temporal eligibility predicates.

These gates are deliberately shape-neutral: callers supply the criterion's
own identifiers/state plus a state lookup and the ids of the criteria
sharing its alternative group, so ``ActiveTarget``/evaluation and
``RetrievalUnderstandingSeed`` shapes can share one implementation.

This module is internal — it is not part of the package's public API and is
not exported through ``__init__``.  It defines no behavior beyond the gates
above: no summaries, rendering, serialization, IDs, planning, or execution.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from enum import StrEnum

from erie.target.models import CriterionKind

__all__ = [
    "SufficiencyState",
    "criterion_effectively_satisfied",
    "group_satisfied",
    "required_or_blocking",
    "required_temporal",
]

_TEMPORAL_KIND = CriterionKind.TEMPORAL.value


class SufficiencyState(StrEnum):
    """Per-criterion evaluation result."""

    SUFFICIENT = "sufficient"
    INSUFFICIENT = "insufficient"
    CONTRADICTORY = "contradictory"
    STALE = "stale"
    AMBIGUOUS = "ambiguous"
    MISSING_DISCRIMINATOR = "missing_discriminator"


def required_or_blocking(required: bool, blocking: bool) -> bool:
    """Whether a criterion gates answering (blocking implies required)."""
    return required or blocking


def required_temporal(required: bool, criterion_kind: str) -> bool:
    """Whether a criterion is a required temporal/currentness criterion."""
    return required and criterion_kind == _TEMPORAL_KIND


def group_satisfied(
    group_member_ids: Iterable[str],
    state_by_id: Mapping[str, SufficiencyState],
) -> bool:
    """Whether any criterion in an alternative group is SUFFICIENT."""
    return any(
        state_by_id.get(member_id) == SufficiencyState.SUFFICIENT
        for member_id in group_member_ids
    )


def criterion_effectively_satisfied(
    criterion_id: str,
    alternative_group: str,
    state_by_id: Mapping[str, SufficiencyState],
    group_member_ids: Iterable[str] = (),
) -> bool:
    """Whether a criterion or its alternative group is satisfied.

    For a standalone criterion (no ``alternative_group``): the criterion's
    own state must be SUFFICIENT.

    For a criterion in an alternative group: *any* member of the group
    being SUFFICIENT is enough — a contradictory, stale, ambiguous, or
    insufficient member does not defeat the group when another alternative
    is satisfied.  ``group_member_ids`` must include the criterion itself.
    """
    if not alternative_group:
        return state_by_id.get(criterion_id) == SufficiencyState.SUFFICIENT
    return group_satisfied(group_member_ids, state_by_id)
