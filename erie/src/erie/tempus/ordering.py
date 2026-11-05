"""Deterministic temporal ordering.

Ordering strategy (mirrors SHERLOCK's decisionLedgerModel.js:274-277 and
investigationObservatoryModel.js:125):

  Primary sort key:   epoch millis (ascending by default).
  Missing/unknown timestamps sort to the END (post-knowledge).
  Conflicting timestamps (same epoch) are disambiguated by:
    1. Temporal confidence (higher confidence sorts first for same-epoch).
    2. Source-order weight (event_type priority — lower weight first).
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

from erie.tempus.identity import source_order_weight
from erie.tempus.models import (
    TemporalResolution,
    TimelineEvent,
)

__all__ = [
    "OrderDirection",
    "OrderKey",
    "OrderingResult",
    "normalize_events",
    "order_events",
    "sort_key_for_event",
]


class OrderDirection(StrEnum):
    """Direction of temporal ordering."""

    ASCENDING = "ascending"
    DESCENDING = "descending"


#: Display/sort fallback for unknown timestamps; ``is_unknown`` controls ordering.
_UNKNOWN_EPOCH = 2_000_000_000_000


@dataclass(frozen=True)
class OrderKey:
    """A single deterministic sort key for a timeline event.

    Components (in priority order):
      1. ``is_unknown`` — missing timestamps sort last in both directions.
      2. ``epoch_millis`` — primary chronological position for known times.
      3. ``confidence_desc`` — inverted confidence so higher confidence sorts first.
      4. ``source_weight`` — event-type source-order weight (lower first).
      5. ``event_id`` — lexicographic tie-break (localeCompare).
    """

    epoch_millis: int
    confidence_desc: float
    source_weight: int
    event_id: str
    is_unknown: bool = False


@dataclass(frozen=True)
class OrderingResult:
    """Outcome of ordering a set of timeline events.

    ``ordered_ids`` gives the event_ids in sorted order. ``conflicts``
    reports events that share the same epoch millis and required
    tie-breaking to resolve.
    """

    ordered_ids: tuple[str, ...]
    conflicts: tuple[tuple[str, ...], ...] = ()


def _epoch_and_unknown(event: TimelineEvent) -> tuple[int, bool]:
    """Return the ordering epoch and whether it represents a missing time."""
    primary = event.timestamp.primary_epoch_millis
    if primary is not None:
        return primary, False
    if event.timestamp.resolution == TemporalResolution.UNKNOWN:
        return _UNKNOWN_EPOCH, True
    if event.interval is not None:
        start = event.interval.start.primary_epoch_millis
        if start is not None:
            return start, False
    return _UNKNOWN_EPOCH, True


def _epoch_or_inf(event: TimelineEvent) -> int:
    """Return epoch millis, or a large sentinel if unknown (sorts last)."""
    return _epoch_and_unknown(event)[0]


def sort_key_for_event(event: TimelineEvent) -> OrderKey:
    """Compute the deterministic :class:`OrderKey` for a single event."""
    epoch, is_unknown = _epoch_and_unknown(event)
    conf = 1.0
    if event.temporal_confidence is not None:
        conf = event.temporal_confidence.level
    conf_desc = 1.0 - conf
    weight = source_order_weight(event.event_type)
    return OrderKey(
        epoch_millis=epoch,
        confidence_desc=conf_desc,
        source_weight=weight,
        event_id=event.event_id,
        is_unknown=is_unknown,
    )


def _compare_keys(a: OrderKey, b: OrderKey, direction: OrderDirection) -> int:
    """Compare two OrderKeys deterministically. Returns -1, 0, or 1.

    Unknown timestamps sort last regardless of ordering direction.
    """
    # Unknown timestamps sort last in both directions.
    a_unknown = a.is_unknown
    b_unknown = b.is_unknown
    if a_unknown != b_unknown:
        return 1 if a_unknown else -1

    # Epoch millis: ascending by default, reverse for descending.
    if a.epoch_millis != b.epoch_millis:
        if direction == OrderDirection.DESCENDING:
            return -1 if a.epoch_millis > b.epoch_millis else 1
        return -1 if a.epoch_millis < b.epoch_millis else 1

    # Confidence: higher confidence sorts first (regardless of direction).
    if a.confidence_desc != b.confidence_desc:
        diff = a.confidence_desc - b.confidence_desc
        return -1 if diff < 0 else 1

    # Source-order weight: lower first (regardless of direction).
    if a.source_weight != b.source_weight:
        diff = float(a.source_weight - b.source_weight)
        return -1 if diff < 0 else 1

    # Event ID: lexicographic tie-break via localeCompare.
    # Python str comparison mirrors JS localeCompare for ASCII identifiers.
    if a.event_id != b.event_id:
        return -1 if a.event_id < b.event_id else 1

    return 0


def normalize_events(events: list[TimelineEvent]) -> list[OrderKey]:
    """Compute sort keys for all events, returning them in parallel."""
    return [sort_key_for_event(e) for e in events]


def order_events(
    events: list[TimelineEvent],
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
    detect_conflicts: bool = True,
) -> OrderingResult:
    """Order timeline events deterministically.

    Ordering strategy (documented at module level):
      Primary: epoch millis (ascending or descending per ``direction``).
      Missing/unknown timestamps sort to the END.
      Same-epoch tie-break: higher confidence first, then source-order weight,
      then event_id lexicographic.

    ``detect_conflicts`` — if True, events sharing the same epoch millis
    are grouped into ``conflicts``.

    Never depends on insertion order.
    """
    try:
        direction = OrderDirection(direction)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"direction must be 'ascending' or 'descending', got {direction!r}."
        ) from exc

    keyed = [(sort_key_for_event(e), e) for e in events]

    def _cmp(a: tuple[OrderKey, TimelineEvent], b: tuple[OrderKey, TimelineEvent]) -> int:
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
