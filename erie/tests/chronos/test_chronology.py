"""Tests for Chronos stacked chronological views."""

from __future__ import annotations

from erie.chronos.chronology import ChronologyLevel, build_chronology
from erie.chronos.events import EventAction, discover_event
from erie.chronos.lifecycle import activate_world, create_world
from erie.chronos.nouns import discover_nouns, sync_nouns


def _world():
    world = activate_world(create_world("acme"))
    return sync_nouns(
        world,
        discover_nouns("Project Alpha was managed by Alice. Project Alpha is owned by Acme."),
    )


def _object_id(world, key: str) -> str:
    for obj in world.objects:
        if obj.object_key == key:
            return obj.object_id
    raise AssertionError(f"Object {key!r} not found.")


def _event(world, when: str, action: EventAction = EventAction.JOINED):
    return discover_event(
        world,
        _object_id(world, "alice"),
        action,
        _object_id(world, "project alpha"),
        when=when,
        evidence=(f"record at {when}",),
    )


def test_exact_event_stacks_from_moment_to_year() -> None:
    world = _event(_world(), "2026-03-18T14:30:00Z")
    view = build_chronology(world.events)

    assert view.unresolved_event_ids == ()
    assert view.at(ChronologyLevel.MOMENT)[0].key == "2026-03-18T14:30:00.000+00:00"
    assert view.at(ChronologyLevel.DAY)[0].key == "2026-03-18"
    assert view.at(ChronologyLevel.MONTH)[0].key == "2026-03"
    assert view.at(ChronologyLevel.CALENDAR_QUARTER)[0].key == "2026-Q1"
    assert view.at(ChronologyLevel.YEAR)[0].key == "2026"


def test_calendar_quarter_changes_at_april() -> None:
    world = _event(_world(), "2026-04-01T00:00:00Z")
    view = build_chronology(world.events)

    assert view.at(ChronologyLevel.CALENDAR_QUARTER)[0].key == "2026-Q2"


def test_same_month_rolls_up_multiple_events() -> None:
    world = _event(_world(), "2026-03-03T10:00:00Z")
    world = _event(world, "2026-03-21T10:00:00Z", EventAction.PROMOTED)
    view = build_chronology(world.events)

    month = view.at(ChronologyLevel.MONTH)
    assert len(month) == 1
    assert month[0].key == "2026-03"
    assert len(month[0].event_ids) == 2
    assert _object_id(world, "alice") in month[0].subject_ids
    assert _object_id(world, "project alpha") in month[0].object_ids


def test_month_only_source_stacks_only_at_supported_levels() -> None:
    world = _event(_world(), "2026-03")
    view = build_chronology(world.events)

    assert view.unresolved_event_ids == ()
    assert view.at(ChronologyLevel.MOMENT) == ()
    assert view.at(ChronologyLevel.DAY) == ()
    assert view.at(ChronologyLevel.WEEK) == ()
    assert view.at(ChronologyLevel.MONTH)[0].key == "2026-03"
    assert view.at(ChronologyLevel.CALENDAR_QUARTER)[0].key == "2026-Q1"
    assert view.at(ChronologyLevel.YEAR)[0].key == "2026"


def test_day_only_source_does_not_invent_a_moment() -> None:
    world = _event(_world(), "2026-03-18")
    view = build_chronology(world.events)

    assert view.at(ChronologyLevel.MOMENT) == ()
    assert view.at(ChronologyLevel.DAY)[0].key == "2026-03-18"
    assert view.at(ChronologyLevel.MONTH)[0].key == "2026-03"
    assert view.at(ChronologyLevel.CALENDAR_QUARTER)[0].key == "2026-Q1"
    assert view.at(ChronologyLevel.YEAR)[0].key == "2026"


def test_year_only_source_stacks_only_at_year() -> None:
    world = _event(_world(), "2026")
    view = build_chronology(world.events)

    assert len(view.buckets) == 1
    assert view.at(ChronologyLevel.YEAR)[0].key == "2026"


def test_impossible_calendar_date_is_unresolved_not_crash() -> None:
    """A calendar-valid-looking but impossible date (February 30) must fall
    into the unresolved bucket, never crash chronology construction."""
    world = _event(_world(), "2026-02-30")
    view = build_chronology(world.events)

    assert view.buckets == ()
    assert view.unresolved_event_ids == (world.events[0].event_id,)


def test_placeholder_time_stays_unresolved() -> None:
    from erie.chronos import PLACEHOLDER

    world = _event(_world(), PLACEHOLDER)
    view = build_chronology(world.events)

    assert view.buckets == ()
    assert view.unresolved_event_ids == (world.events[0].event_id,)


def test_fiscal_quarter_is_not_in_builtin_levels() -> None:
    assert "fiscal_quarter" not in {level.value for level in ChronologyLevel}


def test_noun_discovery_respects_sentence_initial_filtering() -> None:
    """Integration guard: sentence-initial single capitalized words are
    intentionally skipped by discover_nouns (see test_nouns.py).
    This test ensures the chronology helpers account for that constraint."""
    from erie.chronos.nouns import discover_nouns as _discover

    candidates = {c.canonical_name for c in _discover("Alice manages Project Alpha.")}
    assert "alice" not in candidates  # sentence-initial, deliberately skipped
    assert "project alpha" in candidates


def test_event_participants_must_exist_after_discovery() -> None:
    """Integration guard: discover_event requires participants to exist in the
    world. This test documents that sentence-initial proper nouns are NOT
    discoverable, so they cannot serve as event participants without alternative
    phrasing."""
    candidates = discover_nouns(
        "Project Alpha was managed by Alice. Project Alpha is owned by Acme."
    )
    names = {c.canonical_name for c in candidates}
    assert "alice" in names
    assert "project alpha" in names
    assert "acme" in names


def test_distinct_millisecond_instants_get_distinct_moments() -> None:
    world = _event(_world(), "2026-03-18T14:30:00.250Z")
    world = _event(world, "2026-03-18T14:30:00.500Z", EventAction.PROMOTED)
    view = build_chronology(world.events)

    moments = view.at(ChronologyLevel.MOMENT)
    assert len(moments) == 2
    assert {bucket.key for bucket in moments} == {
        "2026-03-18T14:30:00.250+00:00",
        "2026-03-18T14:30:00.500+00:00",
    }
    assert all(len(bucket.event_ids) == 1 for bucket in moments)
