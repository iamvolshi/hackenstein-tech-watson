"""Tests for the CHRONOS-to-TEMPUS temporal boundary."""

from __future__ import annotations

from erie.chronos.models import (
    PLACEHOLDER,
    Event,
    EventAction,
    EventEvidence,
)
from erie.chronos.temporal import gap_between_events, timestamp_for_event
from erie.tempus import TemporalResolution
from erie.tempus.metrics import TemporalRelation


def _event(event_id: str, when: str) -> Event:
    return Event(
        event_id=event_id,
        subject_id="object_project_alpha",
        action=EventAction.HIRED,
        object_id="object_project_alpha_owner",
        when=when,
        evidence=(
            EventEvidence(
                evidence_id=f"evidence_{event_id}",
                reference=f"source:{event_id}",
            ),
        ),
    )


class TestTimestampBridge:
    def test_calendar_date_stays_partial(self) -> None:
        timestamp = timestamp_for_event(_event("event_a", "2026-03-01"))
        assert timestamp.resolution == TemporalResolution.APPROXIMATE
        assert timestamp.partial_date == "2026-03-01"
        assert timestamp.epoch_millis is None

    def test_placeholder_stays_unknown(self) -> None:
        timestamp = timestamp_for_event(_event("event_a", PLACEHOLDER))
        assert timestamp.resolution == TemporalResolution.UNKNOWN
        assert timestamp.epoch_millis is None

    def test_exact_clock_time_delegates_to_tempus(self) -> None:
        timestamp = timestamp_for_event(
            _event("event_a", "2026-03-01T00:00:00+00:00")
        )
        assert timestamp.resolution == TemporalResolution.EXACT
        assert timestamp.epoch_millis is not None


class TestEventGaps:
    def test_exact_gap_is_measured_by_tempus(self) -> None:
        first = _event("event_a", "2026-03-01T00:00:00+00:00")
        second = _event("event_b", "2026-06-01T00:00:00+00:00")
        gap = gap_between_events(first, second)
        assert gap.relation == TemporalRelation.BEFORE
        assert gap.minimum_ms == 92 * 24 * 60 * 60 * 1000
        assert gap.maximum_ms == gap.minimum_ms

    def test_calendar_precision_returns_a_range(self) -> None:
        first = _event("event_a", "2026-03")
        second = _event("event_b", "2026-06")
        gap = gap_between_events(first, second)
        assert gap.relation == TemporalRelation.BEFORE
        assert gap.minimum_ms is not None
        assert gap.maximum_ms is not None
        assert gap.maximum_ms > gap.minimum_ms

    def test_unknown_time_does_not_get_invented(self) -> None:
        first = _event("event_a", PLACEHOLDER)
        second = _event("event_b", "2026-06-01")
        gap = gap_between_events(first, second)
        assert gap.relation == TemporalRelation.INDETERMINATE
        assert gap.minimum_ms is None
        assert gap.maximum_ms is None
