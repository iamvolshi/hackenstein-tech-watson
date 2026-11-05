"""Deterministic temporal measurements for TEMPUS.

This module owns time math only. It measures order, overlap, duration, and the
distance between temporal records. It never interprets what a gap or pattern
means.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from erie.tempus.models import EventInterval, EventTimestamp, TemporalResolution

_YEAR_RE = re.compile(r"^(?P<year>\d{4})$")
_MONTH_RE = re.compile(r"^(?P<year>\d{4})-(?P<month>\d{2})$")
_DAY_RE = re.compile(r"^(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})$")


class TemporalRelation(StrEnum):
    """Relationship between two temporal records."""

    BEFORE = "before"
    AFTER = "after"
    OVERLAPS = "overlaps"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class TemporalBounds:
    """Deterministic earliest/latest bounds in epoch milliseconds."""

    earliest_ms: int | None
    latest_ms: int | None

    @property
    def complete(self) -> bool:
        """True when both temporal bounds are known."""
        return self.earliest_ms is not None and self.latest_ms is not None


@dataclass(frozen=True)
class TemporalGap:
    """Measured distance between two temporal records.

    For exact timestamps, ``minimum_ms`` and ``maximum_ms`` are identical.
    Coarser source dates produce a range. Unknown or unsupported partial dates
    remain indeterminate rather than being guessed.
    """

    relation: TemporalRelation
    minimum_ms: int | None
    maximum_ms: int | None

    @property
    def exact(self) -> bool:
        """True when the gap resolves to one exact duration."""
        return (
            self.minimum_ms is not None
            and self.minimum_ms == self.maximum_ms
        )


def _epoch_ms(value: datetime) -> int:
    delta = value - datetime(1970, 1, 1, tzinfo=UTC)
    return (
        delta.days * 86_400_000
        + delta.seconds * 1_000
        + delta.microseconds // 1_000
    )


def _partial_date_bounds(value: str) -> TemporalBounds:
    """Resolve ISO year/month/day partial dates without guessing.

    Non-ISO human phrases remain unresolved. TEMPUS does not infer a calendar
    meaning from arbitrary text.
    """
    raw = value.strip()

    match = _YEAR_RE.fullmatch(raw)
    if match:
        year = int(match.group("year"))
        try:
            start = datetime(year, 1, 1, tzinfo=UTC)
            end = datetime(year, 12, 31, 23, 59, 59, 999000, tzinfo=UTC)
        except ValueError:
            return TemporalBounds(None, None)
        return TemporalBounds(_epoch_ms(start), _epoch_ms(end))

    match = _MONTH_RE.fullmatch(raw)
    if match:
        year = int(match.group("year"))
        month = int(match.group("month"))
        try:
            last_day = calendar.monthrange(year, month)[1]
            start = datetime(year, month, 1, tzinfo=UTC)
            end = datetime(
                year,
                month,
                last_day,
                23,
                59,
                59,
                999000,
                tzinfo=UTC,
            )
        except ValueError:
            return TemporalBounds(None, None)
        return TemporalBounds(_epoch_ms(start), _epoch_ms(end))

    match = _DAY_RE.fullmatch(raw)
    if match:
        try:
            start = datetime(
                int(match.group("year")),
                int(match.group("month")),
                int(match.group("day")),
                tzinfo=UTC,
            )
        except ValueError:
            return TemporalBounds(None, None)
        end = start.replace(hour=23, minute=59, second=59, microsecond=999000)
        return TemporalBounds(_epoch_ms(start), _epoch_ms(end))

    return TemporalBounds(None, None)


def timestamp_bounds(timestamp: EventTimestamp) -> TemporalBounds:
    """Return computable bounds for an :class:`EventTimestamp`."""
    if timestamp.resolution == TemporalResolution.UNKNOWN:
        return TemporalBounds(None, None)

    if timestamp.resolution == TemporalResolution.RANGE:
        return TemporalBounds(
            timestamp.start_epoch_millis,
            timestamp.end_epoch_millis,
        )

    if timestamp.epoch_millis is not None:
        return TemporalBounds(timestamp.epoch_millis, timestamp.epoch_millis)

    if timestamp.partial_date:
        if not isinstance(timestamp.partial_date, str):
            return TemporalBounds(None, None)
        return _partial_date_bounds(timestamp.partial_date)

    return TemporalBounds(None, None)


def temporal_relation(
    left: EventTimestamp,
    right: EventTimestamp,
) -> TemporalRelation:
    """Establish before/after/overlap without inventing missing time."""
    left_bounds = timestamp_bounds(left)
    right_bounds = timestamp_bounds(right)

    if not left_bounds.complete or not right_bounds.complete:
        return TemporalRelation.INDETERMINATE

    assert left_bounds.latest_ms is not None
    assert left_bounds.earliest_ms is not None
    assert right_bounds.latest_ms is not None
    assert right_bounds.earliest_ms is not None

    if left_bounds.latest_ms < right_bounds.earliest_ms:
        return TemporalRelation.BEFORE
    if left_bounds.earliest_ms > right_bounds.latest_ms:
        return TemporalRelation.AFTER
    return TemporalRelation.OVERLAPS


def elapsed_between(
    left: EventTimestamp,
    right: EventTimestamp,
) -> TemporalGap:
    """Measure the possible elapsed distance between two temporal records."""
    relation = temporal_relation(left, right)
    if relation == TemporalRelation.INDETERMINATE:
        return TemporalGap(relation, None, None)

    left_bounds = timestamp_bounds(left)
    right_bounds = timestamp_bounds(right)

    assert left_bounds.earliest_ms is not None
    assert left_bounds.latest_ms is not None
    assert right_bounds.earliest_ms is not None
    assert right_bounds.latest_ms is not None

    if relation == TemporalRelation.BEFORE:
        minimum = right_bounds.earliest_ms - left_bounds.latest_ms
        maximum = right_bounds.latest_ms - left_bounds.earliest_ms
    elif relation == TemporalRelation.AFTER:
        minimum = left_bounds.earliest_ms - right_bounds.latest_ms
        maximum = left_bounds.latest_ms - right_bounds.earliest_ms
    else:
        minimum = 0
        maximum = max(
            left_bounds.latest_ms - right_bounds.earliest_ms,
            right_bounds.latest_ms - left_bounds.earliest_ms,
            0,
        )

    return TemporalGap(relation, minimum, maximum)


def overlaps(left: EventTimestamp, right: EventTimestamp) -> bool:
    """True only when the computable temporal envelopes overlap."""
    return temporal_relation(left, right) == TemporalRelation.OVERLAPS


def interval_duration(interval: EventInterval) -> TemporalGap:
    """Measure an interval without promoting uncertain endpoints to facts."""
    return elapsed_between(interval.start, interval.end)
