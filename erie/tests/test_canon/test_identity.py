"""Tests for deterministic canon-event identity.

Identity is a pure function of event_type + description + normalized temporal_ref
— no UUIDs, no creation timestamps, no storage location, no Firestore ids
(OCME-012 §Identity).
"""

from __future__ import annotations

import hashlib

import pytest

from erie.canon.identity import (
    CANON_EVENT_PREFIX,
    EVENT_ID_PREFIX,
    IDENTITY_HASH_LENGTH,
    SEPARATOR,
    canonical_event_id,
    event_id,
    event_identity,
    is_canon_event_id,
    is_canonical_event_id,
    is_valid_canon_event_type,
    normalize_description,
    normalize_temporal_ref,
    register_canon_event_type,
)
from erie.canon.models import (
    CanonicalEventType,
    TemporalReference,
    TimePrecision,
)


def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _truncate(digest: str) -> str:
    return digest[:IDENTITY_HASH_LENGTH]


def _expected_event_id(
    event_type: str,
    description: str,
    ts: TemporalReference | None,
) -> str:
    payload = (
        f"{event_type}{SEPARATOR}"
        f"{normalize_description(description)}{SEPARATOR}"
        f"{normalize_temporal_ref(ts)}"
    )
    return f"{EVENT_ID_PREFIX}{_truncate(_sha256_hex(payload))}"


class TestEventId:
    def test_deterministic_event_id(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid1 = event_id("observation", "Subject entered room", ts)
        eid2 = event_id("observation", "Subject entered room", ts)
        assert eid1 == eid2

    def test_different_descriptions_different_ids(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid1 = event_id("observation", "Subject entered room", ts)
        eid2 = event_id("observation", "Subject exited room", ts)
        assert eid1 != eid2

    def test_different_types_different_ids(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid1 = event_id("observation", "Subject entered room", ts)
        eid2 = event_id("interaction", "Subject entered room", ts)
        assert eid1 != eid2

    def test_different_timestamps_different_ids(self) -> None:
        ts1 = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        ts2 = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000 + 1)
        eid1 = event_id("observation", "Event A", ts1)
        eid2 = event_id("observation", "Event A", ts2)
        assert eid1 != eid2

    def test_description_normalization_affects_identity(self) -> None:
        """Same semantic description with different casing/trimming yields same id."""
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid1 = event_id("observation", "Subject entered room", ts)
        eid2 = event_id("observation", "SUBJECT ENTERED ROOM", ts)
        eid3 = event_id("observation", "  subject entered room  ", ts)
        assert eid1 == eid2 == eid3

    def test_no_uuids_in_id(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid = event_id("observation", "Event", ts)
        assert "-" not in eid[6:]  # No UUID-style hyphens in the hash portion

    def test_id_format(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid = event_id("observation", "Event", ts)
        assert eid.startswith(EVENT_ID_PREFIX)
        assert len(eid) == len(EVENT_ID_PREFIX) + IDENTITY_HASH_LENGTH

    def test_empty_description(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid = event_id("observation", "", ts)
        assert eid.startswith(EVENT_ID_PREFIX)

    def test_none_temporal_ref(self) -> None:
        eid = event_id("observation", "Event with unknown time", None)
        assert eid.startswith(EVENT_ID_PREFIX)

    def test_unknown_temporal_ref(self) -> None:
        ts = TemporalReference(precision=TimePrecision.UNKNOWN)
        eid = event_id("observation", "Unknown timed event", ts)
        assert eid.startswith(EVENT_ID_PREFIX)

    def test_range_temporal_ref(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000000000,
            range_end=1700000001000,
        )
        eid = event_id("observation", "Range timed event", ts)
        assert eid.startswith(EVENT_ID_PREFIX)

    def test_invalid_type_raises(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        with pytest.raises(ValueError, match="Unknown canon event type"):
            event_id("nonexistent_type", "Event", ts)

    def test_registered_type_works(self) -> None:
        ext_type = register_canon_event_type("custom_audit")
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid = event_id(ext_type, "Custom event", ts)
        assert eid.startswith(EVENT_ID_PREFIX)


class TestCanonicalEventId:
    def test_canonical_id_differs_from_event_id_prefix(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        cid = canonical_event_id("observation", "Subject entered room", ts)
        assert cid.startswith(CANON_EVENT_PREFIX)

    def test_canonical_id_deterministic(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        cid1 = canonical_event_id("observation", "Subject entered room", ts)
        cid2 = canonical_event_id("observation", "Subject entered room", ts)
        assert cid1 == cid2

    def test_dedup_by_identity(self) -> None:
        """Identical content canonicalizes to one id regardless of source."""
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        cid1 = canonical_event_id("observation", "Subject entered room", ts)
        cid2 = canonical_event_id("observation", "SUBJECT ENTERED ROOM", ts)
        assert cid1 == cid2

    def test_canonical_id_matches_expected(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        expected = _expected_event_id("observation", "Subject entered room", ts).replace(
            EVENT_ID_PREFIX, CANON_EVENT_PREFIX, 1
        )
        actual = canonical_event_id("observation", "Subject entered room", ts)
        assert actual == expected


class TestEventIdentity:
    def test_identity_bundle(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        identity = event_identity("observation", "Subject entered room", ts)
        assert identity.event_id == event_id("observation", "Subject entered room", ts)
        assert identity.canonical_id == canonical_event_id(
            "observation", "Subject entered room", ts
        )
        assert identity.event_type == "observation"
        assert identity.description == "subject entered room"
        assert identity.timestamp_key == str(1700000000000)


class TestNormalization:
    def test_normalize_description_lowercase(self) -> None:
        assert normalize_description("HELLO") == "hello"

    def test_normalize_description_trim(self) -> None:
        assert normalize_description("  hello  ") == "hello"

    def test_normalize_description_collapse_whitespace(self) -> None:
        assert normalize_description("hello   world") == "hello world"

    def test_normalize_description_empty(self) -> None:
        assert normalize_description("") == ""

    def test_normalize_description_none(self) -> None:
        assert normalize_description(None) == ""

    def test_normalize_temporal_ref_none(self) -> None:
        assert normalize_temporal_ref(None) == "unknown"

    def test_normalize_temporal_ref_exact(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        assert normalize_temporal_ref(ts) == "1700000000000"

    def test_normalize_temporal_ref_unknown(self) -> None:
        ts = TemporalReference(precision=TimePrecision.UNKNOWN)
        assert normalize_temporal_ref(ts) == "unknown"

    def test_normalize_temporal_ref_range(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000000000,
            range_end=1700000000001000,
        )
        assert normalize_temporal_ref(ts) == "range:1700000000000|1700000000001000"

    def test_normalize_temporal_ref_date_only(self) -> None:
        ts = TemporalReference(precision=TimePrecision.DATE_ONLY, date_only="2024-01")
        assert normalize_temporal_ref(ts) == "date:2024-01"

    def test_normalize_temporal_ref_inferred_preserves_partial_date(self) -> None:
        # INFERRED/ESTIMATED with only a partial date must keep that date in the
        # fingerprint so distinct partial dates do not collapse to one identity
        # (or collide with a truly UNKNOWN event).
        a = TemporalReference(
            precision=TimePrecision.INFERRED, date_only="2024-01-15"
        )
        b = TemporalReference(
            precision=TimePrecision.ESTIMATED, date_only="2024-06-30"
        )
        unknown = TemporalReference(precision=TimePrecision.UNKNOWN)
        assert normalize_temporal_ref(a) == "date:2024-01-15"
        assert normalize_temporal_ref(b) == "date:2024-06-30"
        assert event_id("decision", "Sign contract", a) != event_id(
            "decision", "Sign contract", b
        )
        assert event_id("decision", "Sign contract", a) != event_id(
            "decision", "Sign contract", unknown
        )


class TestEventTypeRegistration:
    def test_builtin_types_valid(self) -> None:
        for t in CanonicalEventType:
            assert is_valid_canon_event_type(t.value)

    def test_unknown_type_invalid(self) -> None:
        assert not is_valid_canon_event_type("nonexistent")

    def test_register_returns_normalized(self) -> None:
        result = register_canon_event_type("  Custom Type  ")
        assert result == "custom type"
        assert is_valid_canon_event_type(result)

    def test_empty_name_raises(self) -> None:
        with pytest.raises(ValueError, match="must be non-empty"):
            register_canon_event_type("")

    def test_idempotent_registration(self) -> None:
        t1 = register_canon_event_type("audit_trail")
        t2 = register_canon_event_type("audit_trail")
        assert t1 == t2
        assert is_valid_canon_event_type(t1)


class TestIdPrefixChecks:
    def test_is_event_id_valid(self) -> None:
        assert is_canon_event_id("event_abc123def456abcd")

    def test_is_event_id_invalid_prefix(self) -> None:
        assert not is_canon_event_id("abc_1234")

    def test_is_event_id_none(self) -> None:
        assert not is_canon_event_id(None)

    def test_is_canonical_event_id_valid(self) -> None:
        assert is_canonical_event_id("canon_abc123def456abcd")

    def test_is_canonical_event_id_invalid_prefix(self) -> None:
        assert not is_canonical_event_id("abc_1234")

    def test_is_canonical_event_id_none(self) -> None:
        assert not is_canonical_event_id(None)
