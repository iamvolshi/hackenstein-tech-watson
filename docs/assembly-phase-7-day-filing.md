# Phase 7 — Day filing: chapter + day summaries — check

**Date:** 2026-11-05. **Branch:** `assembly-phase-7-filing`. **Exit: GREEN (with a note).**
**Suite at exit:** 89 passed, 5 failed (`python3 -m pytest`; baseline on clean
main is 85 passed — 9 new day-filing tests, all passing). The 5 failures are
NOT this phase: they fail with this phase's changes stashed too, and pass on
clean main — they come from the observer-half builder's uncommitted work in
`extension/` + `demo/` + `scribe/peep_adapter.py` sitting in the same working
tree, and the count drifted 3 → 5 while that builder was actively editing
during this run. See "What did not fit" below.

## What changed (Scribe glue + tests + docs only — vendored trees untouched)

- **`scribe/curator_file.py` — day close.** `file_chapter_summary(endpoint, date)`
  and `file_day_summary(date)`, plus `day_facts(date)` (facts for a date,
  grouped by chapter) and `check_summary_date(date)` (YYYY-MM-DD or refuse).
  Both summaries are built deterministically from the day's already-filed
  facts — message count, distinct senders, first/last time, derived-kind
  counts (re-derived from fact text with the same `derive()` patterns as
  the live loop, so the summary depends on the filed facts alone), and the
  latest Watson telling confidence for the chapter. Both are filed as
  `judgment` labelled derived, never as facts; each names the facts it read
  (`reads_fact_hashes`) and is hash-bound to the fact hashes + date +
  endpoint, so re-closing a day appends nothing. An empty day files nothing.
  Malformed date / endpoint is refused with `ValueError`, like the rest of
  the file.
- **`scribe/derive.py` — one line.** `DERIVED_KINDS` (the fixed kind order),
  exported so the day close counts the same kinds the live loop files.
- **`scribe/pipeline.py` — `ScribePipeline.close_day(date=None)`.** Date
  defaults to today UTC (same clock as `today_date`). Builds chapter
  summaries for every endpoint with facts that day, then one day summary.
  Returns `{date, chapters, summaries, facts, appended, skipped}`. It reads
  only the Curator file — no re-observation, no re-derivation through the
  live loop, no engine calls, no PEEP/RATTER writes (a test asserts
  PEEP count 0 and an empty RATTER log after a close).
- **`tests/test_day_filing.py` — new, 9 tests.** Two endpoints → two chapter
  summaries + one day summary; summary numbers match the filed facts exactly
  (counts, senders, first/last, derived counts, fact hashes); summaries are
  judgments, never facts; latest Watson telling confidence per chapter (and
  no leak into the other chapter); idempotency (second close appends
  nothing); empty day files nothing; append-only (existing lines
  byte-identical); malformed refusal. All content fictional, temp dirs only.

## Two design calls worth recording

- **Telling → chapter attribution.** A filed Watson telling carries no
  endpoint, so the close attributes it to the chapter of the nearest
  preceding fact in file order — the pipeline files fact, derived, telling
  in that order per observation, and a telling's `when` is its triggering
  observation's `when`. This is exact where pool-hash reconstruction would
  not be (a duplicate text observed twice would break the pool hash).
- **Derived counts are re-derived, not read off filed judgments.** The
  summary is built from the filed facts alone, so it stays correct even
  when facts were filed without derived judgments alongside them.

## What was proven (measured, fresh temp dirs, 2026-11-05)

- `python3 -m pytest tests/test_day_filing.py -q` — **9 passed**.
- Affected-area run — `tests/test_day_filing.py tests/test_curator_filing.py
  tests/test_pipeline.py tests/test_derive.py tests/test_sherlock_watson.py
  tests/test_ratter.py tests/test_snapshot.py` — **40 passed**.
- Full suite — **89 passed, 5 failed** (see below).

## What did not fit

- **5 failures belong to the observer half, not this phase.**
  `test_observe_calls_redaction_before_send`,
  `test_background_injects_redaction_bundle_first`,
  `test_gates_name_whatsapp_and_linkedin_gated`,
  `test_popup_requires_explicit_acknowledgment`,
  `test_chat_event_round_trips_through_real_peep_event` fail with this
  phase's changes stashed and pass on clean main — they track the other
  builder's uncommitted changes to `demo/`, `extension/background.js`,
  `extension/content/observe.js`, `extension/content/page-bus.js` (new),
  `extension/gates.js`, `extension/popup/`, `scribe/peep_adapter.py`,
  `scribe/ratter_adapter.py` in the same working tree. The count drifted
  3 → 5 while that builder was actively editing during this run. I touched
  none of those files and left them exactly as found.
  `peep_adapter.py`'s `ChatEvent` shape was not edited, per the brief.
- **No live-browser check was done** — none is needed: the day close reads
  and appends a local JSONL file only.
