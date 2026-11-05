"""Deterministic canon-event ordering.

Ordering strategy mirrors SHERLOCK's decisionLedgerModel.js:274-277 and the
investigationTimelineModel.js:79-91 sort pattern:

  Primary sort key:   epoch millis (ascending by default).
  Missing/unknown timestamps sort to the END (post-knowledge).
  Conflicting timestamps (same epoch) are disambiguated by:
    1. Confidence (higher confidence sorts first).
    2. Event type source-order weight (lower weight first).
    3. event_id localeCompare (deterministic lexicographic tie-break).

Ordering NEVER depends on:
  - insertion order
  - runtime state
  - storage id
  - UUID

This makes ordering reproducible across re-ingestion, re-processing, and
cross-investigation reuse.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import cmp_to_key

from erie.canon.models import (
    CanonEvent,
    CanonicalCanonEvent,
    _format_type_value,
)

__all__ = [
    "OrderDirection",
    "OrderRelation",
    "OrderKey",
    "OrderingResult",
    "order_events",
    "sort_key_for_event",
    "compare_events",
    "sort_canon",
    "source_order_weight",
]


class OrderDirection(StrEnum):
    """Direction of temporal ordering."""

    ASCENDING = "ascending"
    DESCENDING = "descending"


class OrderRelation(StrEnum):
    """The deterministic relationship between two temporally-ordered events."""

    BEFORE = "before"
    AFTER = "after"
    SIMULTANEOUS = "simultaneous"
    UNKNOWN = "unknown"


_SOURCE_ORDER_WEIGHTS: dict[str, int] = {
    "decision": 0,
    "observation": 1,
    "interaction": 2,
    "transition": 3,
    "acquisition": 4,
    "reconstruction": 5,
    "system": 6,
    "unknown": 99,
}

#: Sentinel epoch for unknown timestamps — sorts last in BOTH directions.
_UNKNOWN_EPOCH = 2_000_000_000_000


def source_order_weight(event_type: str) -> int:
    """Return the deterministic source-order weight for an event type.

    Mirrors SHERLOCK's SOURCE_ORDER deterministic tie-break
    (decisionLedgerModel.js:60-61). Lower weight sorts first.
    """
    key = _format_type_value(event_type)
    if key in _SOURCE_ORDER_WEIGHTS:
        return _SOURCE_ORDER_WEIGHTS[key]
    return 99


@dataclass(frozen=True)
class OrderKey:
    """A single deterministic sort key for a canon event.

    Components (in priority order):
      1. ``is_unknown`` — missing timestamps sort last in both directions.
      2. ``epoch_millis`` — primary chronological position for known times.
      3. ``confidence_desc`` — inverted confidence so higher confidence sorts first.
      4. ``source_weight`` — event-type source-order weight (lower first).
      5. ``event_id`` — lexicographic tie-break.

    ``epoch_millis`` carries the sentinel ``_UNKNOWN_EPOCH`` for unknown
    times as a display/sort fallback, but ``is_unknown`` — not the sentinel
    value — controls ordering, so a genuine event at the sentinel instant
    is never misclassified as unknown.
    """

    epoch_millis: int
    confidence_desc: float
    source_weight: int
    event_id: str
    is_unknown: bool = False


@dataclass(frozen=True)
class OrderingResult:
    """Outcome of ordering a set of canon events.

    ``ordered_ids`` gives the event_ids in sorted order. ``conflicts`` reports
    events that share the same epoch millis and required tie-breaking to
    resolve.
    """

    ordered_ids: tuple[str, ...]
    conflicts: tuple[tuple[str, ...], ...] = ()


def _epoch_and_unknown(
    event: CanonEvent | CanonicalCanonEvent,
) -> tuple[int, bool]:
    """Return ``(epoch_millis, is_unknown)`` for an event.

    The sentinel value is never compared directly: ``is_unknown`` records
    whether the timestamp was actually missing, so a genuine event at the
    sentinel instant keeps its chronological position.
    """
    ts = event.temporal_ref
    if ts is not None:
        primary = ts.primary_epoch_millis
        if primary is not None:
            return primary, False
    if event.time_span is not None and event.time_span.start is not None:
        start = event.time_span.start.primary_epoch_millis
        if start is not None:
            return start, False
    return _UNKNOWN_EPOCH, True


def _epoch_or_inf(event: CanonEvent | CanonicalCanonEvent) -> int:
    """Return epoch millis, or a large sentinel if unknown (sorts last)."""
    return _epoch_and_unknown(event)[0]


def sort_key_for_event(event: CanonEvent | CanonicalCanonEvent) -> OrderKey:
    """Compute the deterministic :class:`OrderKey` for a single event."""
    epoch, is_unknown = _epoch_and_unknown(event)
    conf = 1.0
    if event.confidence is not None:
        conf = event.confidence.occurrence
    conf_desc = 1.0 - conf
    weight = source_order_weight(event.event_type)
    return OrderKey(
        epoch_millis=epoch,
        confidence_desc=conf_desc,
        source_weight=weight,
        event_id=event.event_id,
        is_unknown=is_unknown,
    )


def _compare_keys(
    a: OrderKey,
    b: OrderKey,
    direction: OrderDirection,
) -> int:
    """Compare two OrderKeys deterministically. Returns -1, 0, or 1.

    Unknown timestamps sort last regardless of ordering direction.
    """
    a_unknown = a.is_unknown
    b_unknown = b.is_unknown
    if a_unknown != b_unknown:
        return 1 if a_unknown else -1

    if a.epoch_millis != b.epoch_millis:
        diff = float(a.epoch_millis - b.epoch_millis)
        if direction == OrderDirection.DESCENDING:
            diff = -diff
        return -1 if diff < 0 else 1

    if a.confidence_desc != b.confidence_desc:
        diff = a.confidence_desc - b.confidence_desc
        return -1 if diff < 0 else 1

    if a.source_weight != b.source_weight:
        diff = float(a.source_weight - b.source_weight)
        return -1 if diff < 0 else 1

    if a.event_id != b.event_id:
        diff = float((a.event_id > b.event_id) - (a.event_id < b.event_id))
        return -1 if diff < 0 else 1

    return 0


def compare_events(
    a: CanonEvent | CanonicalCanonEvent,
    b: CanonEvent | CanonicalCanonEvent,
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
) -> OrderRelation:
    """Determine the ordering relation between two events.

    Returns ``OrderRelation.BEFORE``, ``OrderRelation.AFTER``,
    ``OrderRelation.SIMULTANEOUS``, or ``OrderRelation.UNKNOWN``.

    SIMULTANEOUS is returned when both events share the same primary epoch
    millis (or both are unknown). UNKNOWN is returned when either event has no
    resolvable temporal reference at all.
    """
    a_epoch, a_unknown = _epoch_and_unknown(a)
    b_epoch, b_unknown = _epoch_and_unknown(b)

    if a_unknown and b_unknown:
        return OrderRelation.UNKNOWN
    if a_unknown or b_unknown:
        return OrderRelation.UNKNOWN

    if a_epoch == b_epoch:
        return OrderRelation.SIMULTANEOUS
    if direction == OrderDirection.ASCENDING:
        return OrderRelation.BEFORE if a_epoch < b_epoch else OrderRelation.AFTER
    return OrderRelation.AFTER if a_epoch < b_epoch else OrderRelation.BEFORE


def order_events(
    events: list[CanonEvent | CanonicalCanonEvent],
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
    detect_conflicts: bool = True,
) -> OrderingResult:
    """Order canon events deterministically.

    Ordering strategy (documented at module level):
      Primary: epoch millis (ascending or descending per ``direction``).
      Missing/unknown timestamps sort to the END.
      Same-epoch tie-break: higher confidence first, then source-order weight,
      then event_id lexicographic.

    ``detect_conflicts`` — if True, events sharing the same epoch millis are
    grouped into ``conflicts``.

    Never depends on insertion order, runtime state, storage id, or UUID.
    """
    keyed = [(sort_key_for_event(e), e) for e in events]

    def _cmp(
        a: tuple[OrderKey, CanonEvent | CanonicalCanonEvent],
        b: tuple[OrderKey, CanonEvent | CanonicalCanonEvent],
    ) -> int:
        return _compare_keys(a[0], b[0], direction)

    keyed.sort(key=cmp_to_key(_cmp))

    ordered_ids = tuple(e.event_id for _, e in keyed)

    conflicts: list[tuple[str, ...]] = []
    if detect_conflicts:
        epoch_groups: dict[int, list[str]] = {}
        for key, event in keyed:
            if key.is_unknown:
                continue
            if key.epoch_millis in epoch_groups:
                epoch_groups[key.epoch_millis].append(event.event_id)
            else:
                epoch_groups[key.epoch_millis] = [event.event_id]
        for group in epoch_groups.values():
            if len(group) > 1:
                conflicts.append(tuple(group))

    return OrderingResult(ordered_ids=ordered_ids, conflicts=tuple(conflicts))


def sort_canon(
    events: list[CanonEvent | CanonicalCanonEvent],
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
) -> list[CanonEvent | CanonicalCanonEvent]:
    """Return a new list of events in deterministic order (immutable sort).

    Delegates to :mod:`erie.canon.ordering`. See the ordering module
    docstring for the full strategy.
    """
    keyed = [(sort_key_for_event(e), e) for e in events]

    def _cmp(
        a: tuple[OrderKey, CanonEvent | CanonicalCanonEvent],
        b: tuple[OrderKey, CanonEvent | CanonicalCanonEvent],
    ) -> int:
        return _compare_keys(a[0], b[0], direction)

    keyed.sort(key=cmp_to_key(_cmp))
    return [e for _, e in keyed]
