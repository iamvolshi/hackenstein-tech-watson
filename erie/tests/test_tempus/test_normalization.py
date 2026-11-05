"""Tests for timestamp normalization."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from erie.tempus.exceptions import TimelineValidationError
from erie.tempus.lifecycle import normalize_timestamp
from erie.tempus.models import (
    EventTimestamp,
    TemporalResolution,
    TimestampAuthority,
)


class TestNormalizeExactTimestamps:
    def test_from_datetime(self) -> None:
        dt = datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)
        ts = normalize_timestamp(dt)
        assert ts.epoch_millis == int(dt.timestamp() * 1000)
        assert ts.resolution == TemporalResolution.EXACT
        assert ts.authority == TimestampAuthority.L1

    def test_from_epoch_millis(self) -> None:
        ts = normalize_timestamp(1_700_000_000_000)
        assert ts.epoch_millis == 1_700_000_000_000
        assert ts.resolution == TemporalResolution.EXACT

    def test_from_iso_string(self) -> None:
        ts = normalize_timestamp("2024-01-15T10:30:00Z")
        assert ts.epoch_millis is not None
        assert ts.resolution == TemporalResolution.EXACT

    def test_from_iso_with_offset(self) -> None:
        ts = normalize_timestamp("2024-01-15T10:30:00+00:00")
        assert ts.epoch_millis is not None

    def test_from_iso_no_timezone(self) -> None:
        ts = normalize_timestamp("2024-01-15T10:30:00")
        assert ts.epoch_millis is not None

    def test_from_firestore_timestamp_obj(self) -> None:
        class FakeFireTimestamp:
            def __init__(self, ms: int) -> None:
                self._ms = ms

            def toMillis(self) -> int:
                return self._ms

        ts = normalize_timestamp(FakeFireTimestamp(1_700_000_000_000))
        assert ts.epoch_millis == 1_700_000_000_000

    def test_from_seconds_nanos_dict(self) -> None:
        ts = normalize_timestamp({"seconds": 1700000000, "nanoseconds": 0})
        assert ts.epoch_millis == 1_700_000_000_000

    def test_from_seconds_nanos_with_nanos(self) -> None:
        ts = normalize_timestamp({"seconds": 1700000000, "nanos": 500_000_000})
        assert ts.epoch_millis == 1_700_000_000_500


class TestNormalizeUnknown:
    def test_from_none(self) -> None:
        ts = normalize_timestamp(None)
        assert ts.epoch_millis is None
        assert ts.resolution == TemporalResolution.UNKNOWN

    def test_from_none_with_custom_authority(self) -> None:
        ts = normalize_timestamp(None, authority=TimestampAuthority.L2)
        assert ts.resolution == TemporalResolution.UNKNOWN
        assert ts.authority == TimestampAuthority.L2


class TestNormalizePartialDates:
    def test_year_only(self) -> None:
        ts = normalize_timestamp("2024")
        assert ts.epoch_millis is None
        assert ts.resolution == TemporalResolution.APPROXIMATE
        assert ts.partial_date == "2024"

    def test_year_month(self) -> None:
        ts = normalize_timestamp("January 2024")
        assert ts.epoch_millis is None
        assert ts.resolution == TemporalResolution.APPROXIMATE
        assert ts.partial_date == "January 2024"

    def test_month_day_year(self) -> None:
        ts = normalize_timestamp("2024-01")
        assert ts.epoch_millis is None
        assert ts.partial_date == "2024-01"


class TestNormalizePreservesEventTimestamp:
    def test_passthrough(self) -> None:
        original = EventTimestamp(
            epoch_millis=1_700_000_000_000,
            resolution=TemporalResolution.EXACT,
            authority=TimestampAuthority.L2,
        )
        result = normalize_timestamp(original)
        assert result is original


class TestNormalizeInvalid:
    def test_negative_number_raises(self) -> None:
        with pytest.raises(TimelineValidationError):
            normalize_timestamp(-1)

    @pytest.mark.parametrize(
        "millis", [True, float("nan"), float("inf"), "1700000000000", -1]
    )
    def test_invalid_firestore_to_millis_result_raises(
        self, millis: bool | float | str
    ) -> None:
        class FakeTimestamp:
            def toMillis(self) -> bool | float | str:
                return millis

        with pytest.raises(TimelineValidationError):
            normalize_timestamp(FakeTimestamp())

    @pytest.mark.parametrize(
        "raw", [True, False, float("nan"), float("inf"), float("-inf")]
    )
    def test_non_finite_or_boolean_number_raises(self, raw: bool | float) -> None:
        with pytest.raises(TimelineValidationError):
            normalize_timestamp(raw)

    def test_unsupported_type_raises(self) -> None:
        with pytest.raises(TimelineValidationError):
            normalize_timestamp(complex(1, 2))


class TestNormalizeMalformedFirestoreTimestamps:
    @pytest.mark.parametrize(
        "raw",
        [
            {"seconds": "1700000000", "nanoseconds": 0},
            {"seconds": True, "nanoseconds": 0},
            {"seconds": 1, "nanoseconds": "500000000"},
            {"seconds": 1, "nanoseconds": -1},
            {"seconds": 1, "nanoseconds": 1_000_000_000},
            {"seconds": -1, "nanoseconds": 0},
            {"seconds": -1, "nanoseconds": 500_000_000},
        ],
    )
    def test_rejects_malformed_seconds_and_nanoseconds(
        self, raw: dict[str, object]
    ) -> None:
        with pytest.raises(TimelineValidationError):
            normalize_timestamp(raw)
