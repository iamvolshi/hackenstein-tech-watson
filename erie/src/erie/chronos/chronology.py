"""Chronos chronological views built on TEMPUS.

Chronos does not perform time math itself. It asks TEMPUS to normalize time,
then groups known events into readable calendar layers. Unknown time remains
unresolved. Partial calendar dates are grouped only at levels the source
actually supports; Chronos never invents missing precision.

The built-in calendar stack is:

    moment -> day -> week -> month -> calendar quarter -> year

Fiscal calendars are intentionally absent. They are organization-owned
configuration and must be supplied explicitly by a consuming application.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from erie.chronos.models import Event
from erie.chronos.temporal import timestamp_for_event
from erie.tempus import EventTimestamp, TemporalResolution

_YEAR_RE = re.compile(r"^(\d{4})$")
_MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")
_DAY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


class ChronologyLevel(StrEnum):
    """Built-in calendar levels Chronos may derive without organization policy."""

    MOMENT = "moment"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    CALENDAR_QUARTER = "calendar_quarter"
    YEAR = "year"


@dataclass(frozen=True)
class ChronologyBucket:
    """One immutable chronological grouping of known Chronos events."""

    level: ChronologyLevel
    key: str
    event_ids: tuple[str, ...]
    subject_ids: tuple[str, ...] = ()
    object_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChronologyView:
    """Stacked calendar views plus events whose time cannot be resolved."""

    buckets: tuple[ChronologyBucket, ...]
    unresolved_event_ids: tuple[str, ...] = ()

    def at(self, level: ChronologyLevel) -> tuple[ChronologyBucket, ...]:
        """Return buckets for one level in deterministic key order."""
        return tuple(bucket for bucket in self.buckets if bucket.level == level)


def _keys_for_exact(timestamp: EventTimestamp) -> tuple[tuple[ChronologyLevel, str], ...]:
    if timestamp.primary_epoch_millis is None:
        return ()
    try:
        dt = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(
            milliseconds=timestamp.primary_epoch_millis
        )
    except (OverflowError, ValueError):
        return ()
    iso_year, iso_week, _ = dt.isocalendar()
    quarter = ((dt.month - 1) // 3) + 1
    return (
        (ChronologyLevel.MOMENT, dt.isoformat(timespec="milliseconds")),
        (ChronologyLevel.DAY, dt.strftime("%Y-%m-%d")),
        (ChronologyLevel.WEEK, f"{iso_year}-W{iso_week:02d}"),
        (ChronologyLevel.MONTH, dt.strftime("%Y-%m")),
        (ChronologyLevel.CALENDAR_QUARTER, f"{dt.year}-Q{quarter}"),
        (ChronologyLevel.YEAR, str(dt.year)),
    )


def _keys_for_partial(partial: str) -> tuple[tuple[ChronologyLevel, str], ...]:
    day_match = _DAY_RE.fullmatch(partial)
    if day_match:
        year, month, day = (int(value) for value in day_match.groups())
        try:
            dt = datetime(year, month, day, tzinfo=UTC)
        except ValueError:
            return ()
        iso_year, iso_week, _ = dt.isocalendar()
        quarter = ((month - 1) // 3) + 1
        return (
            (ChronologyLevel.DAY, partial),
            (ChronologyLevel.WEEK, f"{iso_year}-W{iso_week:02d}"),
            (ChronologyLevel.MONTH, f"{year:04d}-{month:02d}"),
            (ChronologyLevel.CALENDAR_QUARTER, f"{year:04d}-Q{quarter}"),
            (ChronologyLevel.YEAR, f"{year:04d}"),
        )

    month_match = _MONTH_RE.fullmatch(partial)
    if month_match:
        year, month = (int(value) for value in month_match.groups())
        if month < 1 or month > 12:
            return ()
        quarter = ((month - 1) // 3) + 1
        return (
            (ChronologyLevel.MONTH, f"{year:04d}-{month:02d}"),
            (ChronologyLevel.CALENDAR_QUARTER, f"{year:04d}-Q{quarter}"),
            (ChronologyLevel.YEAR, f"{year:04d}"),
        )

    year_match = _YEAR_RE.fullmatch(partial)
    if year_match:
        return ((ChronologyLevel.YEAR, year_match.group(1)),)

    return ()


def _keys_for_timestamp(timestamp: EventTimestamp) -> tuple[tuple[ChronologyLevel, str], ...]:
    if timestamp.resolution == TemporalResolution.UNKNOWN:
        return ()
    if timestamp.primary_epoch_millis is not None:
        return _keys_for_exact(timestamp)
    if timestamp.partial_date:
        return _keys_for_partial(timestamp.partial_date)
    return ()


def build_chronology(events: tuple[Event, ...] | list[Event]) -> ChronologyView:
    """Build stacked chronological views from Chronos events.

    TEMPUS owns timestamp normalization. Chronos groups only the precision the
    source actually provides. A year-only source enters the year view only; a
    month enters month/quarter/year; a day enters day/week/month/quarter/year;
    an exact instant enters the full stack including moment.
    """

    grouped: dict[tuple[ChronologyLevel, str], list[Event]] = {}
    unresolved: list[str] = []

    for event in sorted(events, key=lambda item: item.event_id):
        timestamp = timestamp_for_event(event)
        keys = _keys_for_timestamp(timestamp)
        if not keys:
            unresolved.append(event.event_id)
            continue

        for level, key in keys:
            grouped.setdefault((level, key), []).append(event)

    buckets: list[ChronologyBucket] = []
    level_order = {level: index for index, level in enumerate(ChronologyLevel)}
    for (level, key), members in sorted(
        grouped.items(), key=lambda item: (level_order[item[0][0]], item[0][1])
    ):
        event_ids = tuple(sorted(event.event_id for event in members))
        subject_ids = tuple(sorted({event.subject_id for event in members}))
        object_ids = tuple(sorted({event.object_id for event in members}))
        buckets.append(
            ChronologyBucket(
                level=level,
                key=key,
                event_ids=event_ids,
                subject_ids=subject_ids,
                object_ids=object_ids,
            )
        )

    return ChronologyView(
        buckets=tuple(buckets),
        unresolved_event_ids=tuple(sorted(unresolved)),
    )


__all__ = [
    "ChronologyBucket",
    "ChronologyLevel",
    "ChronologyView",
    "build_chronology",
]
