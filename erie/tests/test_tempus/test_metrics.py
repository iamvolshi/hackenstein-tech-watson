"""Tests for TEMPUS elapsed-time, overlap, and gap mechanics."""

from __future__ import annotations

from erie.tempus.metrics import (
    TemporalRelation,
    elapsed_between,
    interval_duration,
    overlaps,
    temporal_relation,
    timestamp_bounds,
)
from erie.tempus.models import (
    EventInterval,
    EventTimestamp,
    TemporalResolution,
)


class TestBounds:
    def test_exact_timestamp_has_exact_bounds(self) -> None:
        timestamp = EventTimestamp(epoch_millis=1000)
        bounds = timestamp_bounds(timestamp)
        assert bounds.earliest_ms == 1000
        assert bounds.latest_ms == 1000
        assert bounds.complete

    def test_range_preserves_range(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=2000,
        )
        bounds = timestamp_bounds(timestamp)
        assert bounds.earliest_ms == 1000
        assert bounds.latest_ms == 2000

    def test_iso_month_becomes_bounded_month(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.APPROXIMATE,
            partial_date="2026-02",
        )
        bounds = timestamp_bounds(timestamp)
        assert bounds.complete
        assert bounds.latest_ms is not None
        assert bounds.earliest_ms is not None
        assert bounds.latest_ms > bounds.earliest_ms

    def test_unknown_timestamp_stays_unknown(self) -> None:
        timestamp = EventTimestamp(resolution=TemporalResolution.UNKNOWN)
        bounds = timestamp_bounds(timestamp)
        assert not bounds.complete

    def test_year_zero_is_indeterminate(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.APPROXIMATE,
            partial_date="0000",
        )

        bounds = timestamp_bounds(timestamp)

        assert not bounds.complete

    def test_ancient_year_bounds_use_exact_integer_epoch_math(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.APPROXIMATE,
            partial_date="0001",
        )

        bounds = timestamp_bounds(timestamp)

        assert bounds.earliest_ms == -62_135_596_800_000
        assert bounds.latest_ms == -62_104_060_800_001
        assert bounds.latest_ms - bounds.earliest_ms == 365 * 86_400_000 - 1

    def test_non_string_partial_date_is_indeterminate(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.APPROXIMATE,
            partial_date=2024,  # type: ignore[arg-type]
        )

        bounds = timestamp_bounds(timestamp)

        assert not bounds.complete

    def test_non_iso_partial_date_is_not_guessed(self) -> None:
        timestamp = EventTimestamp(
            resolution=TemporalResolution.APPROXIMATE,
            partial_date="sometime in spring",
        )
        bounds = timestamp_bounds(timestamp)
        assert not bounds.complete


class TestRelations:
    def test_before(self) -> None:
        left = EventTimestamp(epoch_millis=1000)
        right = EventTimestamp(epoch_millis=2000)
        assert temporal_relation(left, right) == TemporalRelation.BEFORE

    def test_after(self) -> None:
        left = EventTimestamp(epoch_millis=2000)
        right = EventTimestamp(epoch_millis=1000)
        assert temporal_relation(left, right) == TemporalRelation.AFTER

    def test_overlap(self) -> None:
        left = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=3000,
        )
        right = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=2000,
            end_epoch_millis=4000,
        )
        assert temporal_relation(left, right) == TemporalRelation.OVERLAPS
        assert overlaps(left, right)

    def test_indeterminate_when_time_is_missing(self) -> None:
        left = EventTimestamp(resolution=TemporalResolution.UNKNOWN)
        right = EventTimestamp(epoch_millis=2000)
        assert temporal_relation(left, right) == TemporalRelation.INDETERMINATE


class TestElapsedDistance:
    def test_exact_gap_is_exact(self) -> None:
        left = EventTimestamp(epoch_millis=1000)
        right = EventTimestamp(epoch_millis=4000)
        gap = elapsed_between(left, right)
        assert gap.relation == TemporalRelation.BEFORE
        assert gap.minimum_ms == 3000
        assert gap.maximum_ms == 3000
        assert gap.exact

    def test_range_gap_returns_minimum_and_maximum(self) -> None:
        left = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=2000,
        )
        right = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=5000,
            end_epoch_millis=7000,
        )
        gap = elapsed_between(left, right)
        assert gap.minimum_ms == 3000
        assert gap.maximum_ms == 6000
        assert not gap.exact

    def test_overlap_has_zero_minimum(self) -> None:
        left = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=3000,
        )
        right = EventTimestamp(epoch_millis=2000)
        gap = elapsed_between(left, right)
        assert gap.minimum_ms == 0
        assert gap.maximum_ms == 1000

    def test_unknown_gap_stays_unknown(self) -> None:
        left = EventTimestamp(resolution=TemporalResolution.UNKNOWN)
        right = EventTimestamp(epoch_millis=2000)
        gap = elapsed_between(left, right)
        assert gap.minimum_ms is None
        assert gap.maximum_ms is None
        assert not gap.exact

    def test_interval_duration_uses_same_mechanics(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis=1000),
            end=EventTimestamp(epoch_millis=9000),
            duration_ms=8000,
        )
        duration = interval_duration(interval)
        assert duration.minimum_ms == 8000
        assert duration.maximum_ms == 8000
