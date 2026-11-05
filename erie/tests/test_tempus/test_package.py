"""Tests for the tempus domain package import surface."""

from __future__ import annotations

import erie.tempus.lifecycle as lifecycle
from erie.tempus import (
    CanonicalTimelineEvent,
    EventTimestamp,
    TimelineEvent,
    TimelineRepository,
    canonical_event_id,
    compute_temporal_confidence,
    create_event,
    event_from_identity,
    event_id,
    normalize_timestamp,
    order_events,
    validate_timeline_event,
)
from erie.tempus.models import TemporalEventType, TemporalResolution


def test_all_exports_present() -> None:
    assert all(
        name is not None
        for name in [
            CanonicalTimelineEvent,
            EventTimestamp,
            TimelineEvent,
            create_event,
            event_id,
            event_from_identity,
            canonical_event_id,
            order_events,
            normalize_timestamp,
            compute_temporal_confidence,
            validate_timeline_event,
            TimelineRepository,
        ]
    )


def test_basic_event_creation() -> None:
    ts = EventTimestamp(epoch_millis=1_700_000_000_000, resolution=TemporalResolution.EXACT)
    event = create_event(TemporalEventType.FINDING, "src_a", ts)
    assert event.event_id.startswith("event_")
    assert validate_timeline_event(event).valid

def test_timestamp_attachment_is_in_lifecycle_exports() -> None:
    assert "attach_timestamp" in lifecycle.__all__
