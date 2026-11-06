"""Day close: a day's chats filed as a K-record — chapters and summaries.

The per-event filing already exists (one fact per observation, plus
derived judgments and Watson tellings). The day close builds, from
those filed facts alone, one chapter summary per endpoint and one
day summary — deterministically, no model, no invented prose.
Summaries are judgments labelled derived, never facts, hash-bound
to the facts they read, and idempotent: closing the same day twice
appends nothing. An empty day files nothing, and the lines already
on disk are byte-identical afterwards.

All content here is fictional; all files live under tmp_path.
"""
import pytest

from scribe.curator_file import CuratorFile, hash_text
from scribe.pipeline import ScribePipeline

DATE = "2026-11-05"
OTHER_DATE = "2026-11-06"


def _file_day(store):
    """Two fictional chapters on DATE, plus one fact on another day."""
    store.file_observation(
        when="2026-11-05T14:03:00Z", source="demo", endpoint="Harbour Café",
        sender="Mara", text="Meet Tuesday at 3 at the Harbour Café?",
        ratter_seq=1,
    )
    store.file_observation(
        when="2026-11-05T14:20:00Z", source="demo", endpoint="Harbour Café",
        sender="Theo", text="I'll bring the slides for the reading group.",
        ratter_seq=2,
    )
    store.file_observation(
        when="2026-11-05T15:00:00Z", source="demo", endpoint="Harbour Café",
        sender="Mara", text="Would you like to come along to the reading group?",
        ratter_seq=3,
    )
    store.file_observation(
        when="2026-11-05T09:00:00Z", source="demo", endpoint="Book Club",
        sender="June", text="See you Tuesday.",
        ratter_seq=4,
    )
    store.file_observation(
        when="2026-11-06T09:00:00Z", source="demo", endpoint="Harbour Café",
        sender="Mara", text="A message on another day.",
        ratter_seq=5,
    )


def test_two_endpoints_two_chapter_summaries_plus_day_summary(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    assert store.file_chapter_summary(endpoint="Harbour Café", date=DATE) is not None
    assert store.file_chapter_summary(endpoint="Book Club", date=DATE) is not None
    assert store.file_day_summary(date=DATE) is not None
    entries = store.read_all()
    chapters = [e for e in entries if e["what"].get("kind") == "scribe-chapter-summary"]
    days = [e for e in entries if e["what"].get("kind") == "scribe-day-summary"]
    assert len(chapters) == 2
    assert len(days) == 1
    assert days[0]["what"]["total_facts"] == 4
    assert days[0]["what"]["chapters"] == [
        {"endpoint": "Book Club", "message_count": 1},
        {"endpoint": "Harbour Café", "message_count": 3},
    ]


def test_summary_numbers_match_the_filed_facts_exactly(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    summary = store.file_chapter_summary(endpoint="Harbour Café", date=DATE)
    what = summary["what"]
    assert what["message_count"] == 3
    assert what["senders"] == ["Mara", "Theo"]
    assert what["first_when"] == "2026-11-05T14:03:00Z"
    assert what["last_when"] == "2026-11-05T15:00:00Z"
    assert what["derived_counts"] == {
        "appointment": 1, "invitation": 1, "commitment": 1,
    }
    # The other day's fact is not in this chapter's summary.
    assert what["reads_fact_hashes"] == [
        hash_text("Meet Tuesday at 3 at the Harbour Café?"),
        hash_text("I'll bring the slides for the reading group."),
        hash_text("Would you like to come along to the reading group?"),
    ]
    day = store.file_day_summary(date=DATE)
    assert day["what"]["total_facts"] == 4
    assert day["what"]["derived_counts"] == {
        "appointment": 1, "invitation": 1, "commitment": 1,
    }
    assert len(day["what"]["reads_fact_hashes"]) == 4


def test_summaries_are_derived_judgments_never_facts(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    store.file_chapter_summary(endpoint="Harbour Café", date=DATE)
    store.file_day_summary(date=DATE)
    entries = store.read_all()
    facts = [e for e in entries if e["label"] == "fact"]
    assert len(facts) == 5, "closing the day must not add facts"
    summaries = [e for e in entries if "summary" in e["what"].get("kind", "")]
    assert len(summaries) == 2
    assert all(e["label"] == "judgment" for e in summaries)
    assert all(e["what"]["source"] == "scribe-day-close" for e in summaries)


def test_latest_watson_telling_confidence_per_chapter(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    store.file_observation(
        when="2026-11-05T14:03:00Z", source="demo", endpoint="Harbour Café",
        sender="Mara", text="Meet Tuesday at 3 at the Harbour Café?",
        ratter_seq=1,
    )
    store.file_watson_telling(
        when="2026-11-05T14:03:00Z", summary="They plan to meet Tuesday at 3.",
        confidence=0.8, claims=[], citations=[],
        investigation_id="inv-first", source_hash=hash_text("pool-one"),
    )
    store.file_watson_telling(
        when="2026-11-05T14:03:00Z", summary="They plan to meet Tuesday at 3.",
        confidence=0.6, claims=[], citations=[],
        investigation_id="inv-second", source_hash=hash_text("pool-two"),
    )
    store.file_observation(
        when="2026-11-05T09:00:00Z", source="demo", endpoint="Book Club",
        sender="June", text="See you Tuesday.",
        ratter_seq=2,
    )
    harbour = store.file_chapter_summary(endpoint="Harbour Café", date=DATE)
    assert harbour["what"]["watson_confidence"] == 0.6, "latest telling wins"
    assert harbour["what"]["reads_telling_hash"] == hash_text(
        "inv-second|" + hash_text("pool-two")
    )
    book_club = store.file_chapter_summary(endpoint="Book Club", date=DATE)
    assert book_club["what"]["watson_confidence"] is None
    assert "reads_telling_hash" not in book_club["what"]


def test_idempotent_second_close_appends_nothing(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    store.file_chapter_summary(endpoint="Harbour Café", date=DATE)
    store.file_chapter_summary(endpoint="Book Club", date=DATE)
    store.file_day_summary(date=DATE)
    before = (tmp_path / "k-record.jsonl").read_bytes()
    assert store.file_chapter_summary(endpoint="Harbour Café", date=DATE) is None
    assert store.file_chapter_summary(endpoint="Book Club", date=DATE) is None
    assert store.file_day_summary(date=DATE) is None
    assert (tmp_path / "k-record.jsonl").read_bytes() == before


def test_empty_day_files_nothing(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    before = (tmp_path / "k-record.jsonl").read_bytes()
    assert store.file_chapter_summary(endpoint="Harbour Café", date="2026-11-07") is None
    assert store.file_day_summary(date="2026-11-07") is None
    assert (tmp_path / "k-record.jsonl").read_bytes() == before


def test_close_is_append_only(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    before = (tmp_path / "k-record.jsonl").read_bytes()
    store.file_chapter_summary(endpoint="Harbour Café", date=DATE)
    store.file_day_summary(date=DATE)
    after = (tmp_path / "k-record.jsonl").read_bytes()
    assert after.startswith(before), "existing lines must be byte-identical"
    assert len(after) > len(before)


def test_malformed_summary_input_is_refused(tmp_path):
    store = CuratorFile(tmp_path / "k-record.jsonl")
    _file_day(store)
    with pytest.raises(ValueError, match="date must be YYYY-MM-DD"):
        store.file_chapter_summary(endpoint="Harbour Café", date="not-a-date")
    with pytest.raises(ValueError, match="date must be YYYY-MM-DD"):
        store.file_chapter_summary(endpoint="Harbour Café", date="2026-13-40")
    with pytest.raises(ValueError, match="date must be YYYY-MM-DD"):
        store.file_day_summary(date="2026-11-5")
    with pytest.raises(ValueError, match="endpoint must be a non-empty string"):
        store.file_chapter_summary(endpoint="", date=DATE)
    with pytest.raises(ValueError, match="endpoint must be a non-empty string"):
        store.file_chapter_summary(endpoint=None, date=DATE)
    assert len(store.read_all()) == 5, "refusals must not file anything"


def test_pipeline_close_day_counts_and_wiring(tmp_path):
    pipe = ScribePipeline(tmp_path / "data")
    try:
        store = pipe.curator
        _file_day(store)
        result = pipe.close_day(DATE)
        assert result == {
            "date": DATE, "chapters": 2, "summaries": 3,
            "facts": 4, "appended": 3, "skipped": 0,
        }
        # The close reads the Curator file only: PEEP and RATTER untouched.
        assert pipe.peep.count() == 0
        assert pipe.ratter.read_all() == []
        # Second close: same day, nothing appended.
        assert pipe.close_day(DATE) == {
            "date": DATE, "chapters": 2, "summaries": 3,
            "facts": 4, "appended": 0, "skipped": 3,
        }
        # Empty day: nothing filed, zero counts.
        before = (tmp_path / "data" / "k-record.jsonl").read_bytes()
        assert pipe.close_day("2026-11-07") == {
            "date": "2026-11-07", "chapters": 0, "summaries": 0,
            "facts": 0, "appended": 0, "skipped": 0,
        }
        assert (tmp_path / "data" / "k-record.jsonl").read_bytes() == before
        with pytest.raises(ValueError, match="date must be YYYY-MM-DD"):
            pipe.close_day("tomorrow")
    finally:
        pipe.shutdown()
