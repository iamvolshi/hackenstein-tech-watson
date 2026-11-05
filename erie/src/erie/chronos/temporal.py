"""CHRONOS temporal bridge.

CHRONOS owns chronological understanding. TEMPUS owns the time math beneath
it. This module is the explicit boundary between those responsibilities.
"""

from __future__ import annotations

import re

from erie.chronos.models import Event, is_placeholder
from erie.tempus import EventTimestamp, TemporalResolution, normalize_timestamp
from erie.tempus.metrics import TemporalGap, elapsed_between

_CALENDAR_DATE_RE = re.compile(r"^\d{4}(?:-\d{2})?(?:-\d{2})?$")


def timestamp_for_event(event: Event) -> EventTimestamp:
    """Translate a CHRONOS event's recorded time into a TEMPUS timestamp.

    CHRONOS does not improve source precision here. Calendar-only values stay
    partial dates. Unknown values stay unknown. Exact clock times are delegated
    to TEMPUS normalization.
    """
    raw = str(event.when or "").strip()
    if not raw or is_placeholder(raw):
        return EventTimestamp(resolution=TemporalResolution.UNKNOWN)

    if _CALENDAR_DATE_RE.fullmatch(raw):
        return EventTimestamp(
            resolution=TemporalResolution.APPROXIMATE,
            partial_date=raw,
        )

    return normalize_timestamp(raw)


def gap_between_events(left: Event, right: Event) -> TemporalGap:
    """Measure the temporal gap between two CHRONOS events through TEMPUS.

    The result is measurement only. CHRONOS may retain the gap as chronological
    structure, but neither CHRONOS nor TEMPUS assigns a reason to it.
    """
    return elapsed_between(timestamp_for_event(left), timestamp_for_event(right))
