# Phase 7 — Filer + first live cut: PEEP looks into the browser — check

**Date:** 2026-11-06. **Branch:** `assembly-phase-7`. **Exit: GREEN.**
**Suite at exit:** 103 passed, 0 failed (`python3 -m pytest`, verified by
the coordinator on the branch and re-run after the merge).

Darren's correction that drives this phase (2026-11-05, his words):
"You use peep to look into the browser. There's a browser cache when
you type in the boxes, there's also the event bus on the way back that
brings the reply, you can grab what we need from those places." Not
scraping, not automated copying from servers. The old LinkedIn /
WhatsApp acknowledgment gate was the wrong framing and is struck.

## What changed (two halves, one branch, in order)

- **`2313177` — day filing** (`scribe/curator_file.py`,
  `scribe/pipeline.py`, `scribe/derive.py`, `tests/test_day_filing.py`,
  `docs/assembly-phase-7-day-filing.md`): `file_chapter_summary` +
  `file_day_summary`, deterministic from the day's filed facts, filed
  as `judgment` labelled derived, hash-bound to the facts they read,
  idempotent; `ScribePipeline.close_day(date=None)` returns
  `{date, chapters, summaries, facts, appended, skipped}` and reads
  only the Curator file. Also on origin as its own branch,
  `assembly-phase-7-filing`.
- **`fc14336` — the extension observer** (`extension/content/observe.js`,
  new `extension/content/page-bus.js`, `extension/background.js`,
  `extension/gates.js`, `extension/popup/`, `demo/chat.html`,
  `demo/replies.json`, `scribe/peep_adapter.py`,
  `scribe/ratter_adapter.py`, `scribe/curator_file.py` capture
  threading, `tests/test_observer_capture.py`,
  `tests/node_observer_harness.js`,
  `docs/assembly-phase-7-observer-check.md`): typed-input capture in
  the composer boxes (primary for outbound); a MAIN-world page-bus
  hook wrapping fetch / XHR / WebSocket that observes replies as they
  arrive on the event bus (primary for inbound); the DOM message-list
  scan kept as fallback only, deduped by the seen-set; `ChatEvent.capture`
  (`"typed"` | `"bus"` | `"dom"`) carried into every filed fact and
  every RATTER entry; the ToS-acknowledgment gate struck from gates.js
  and the popup (old gate-pinning tests replaced, not kept).

## What was proven (measured by the coordinator, fresh temp dirs)

- **Node DOM-stub harness** (`node tests/node_observer_harness.js`,
  real bundles): `observer capture OK: 7 posts — 2 dom, 2 typed, 3 bus;
  redaction held on 2 fake tokens`. Exact bridge payload shape asserted
  per post; bus+DOM dedupe (same reply re-sighted adds no post).
- **End-to-end check** (`/tmp/phase7_e2e_check.py`, throwaway, real
  bridge on a temp dir, 9 fictional events across 2 chapters):
  **41/41 checks passed.** Typed 4, bus 3, dom 2 — every fact carries
  its capture place; PEEP 9, RATTER chain ok (9 entries), KATIE ok
  (10 entries), SHERLOCK 9, WATSON ok; derived judgments 6 == derive()
  count 6; Watson tellings 9, all labelled judgment; the fake token
  string is in no file in the data dir, `[REDACTED]` in 5 files;
  `close_day` → chapters 2, summaries 3, facts 9, appended 3; chapter
  counts 6 + 3 with senders Mara + Theo; second `close_day` appends 0,
  skips 3; `verify_all` green before and after the close; bridge clean
  shutdown (rc 0); temp dir removed.
- **Suite 103 passed, 0 failed** (85 baseline + 9 day-filing + 9 observer).

## Branch placement (fixed by the coordinator)

The two builders shared one working tree. The day-filing commit
`2313177` landed on the local `assembly-phase-7` branch instead of
its own branch, and its push never reached origin. Fixed without
touching either builder's work: `assembly-phase-7-filing` now points
at `2313177` on origin (fast-forward from `e794a6e`, no force-push),
and `assembly-phase-7` on origin is `e794a6e → 2313177 → fc14336` —
both halves, in order. No vendored tree touched in either half
(verified on the merge diff).

## What did not fit / what still needs Darren's browser

- **No literal Chrome run in this VM.** The JS was proven under the
  DOM stub and the pipeline end to end over HTTP. The literal
  extension run in Darren's browser is still the remaining check:
  start the bridge (`python3 -m scribe.run_bridge`, data dir `data`,
  port 8765), serve the demo (`python3 -m http.server 8000`, open
  `/demo/chat.html`), load the extension unpacked
  (`chrome://extensions` → Developer mode → Load unpacked →
  `extension/`), turn observing on in the popup, type in the composer
  and watch the reply come back — then check the record the same way
  the check script did (`verify_all()`, captures in the facts).
- **Closing the day has no CLI yet.** `close_day()` is a pipeline
  method only — `ScribePipeline("data").close_day()` from Python.
  A one-line command for it is a follow-up, not this phase.
- Typed capture needs the composer to exist at load or arrive later
  (re-wired on every DOM mutation); a box matching no known selector
  has DOM fallback only. WebSocket is best-effort (text frames only;
  sockets opened before injection aren't seen).
- `docs/assembly-phase-2-senses-check.md` keeps its old "gated on
  acknowledgment" wording as the Phase 2 record — not rewritten.
- No model providers, no keys; all content fictional.
