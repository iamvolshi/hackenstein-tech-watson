# Phase 8 — One interface — build check

**Ordered by Darren, 2026-11-06: "Yes, build Phase 8 now."**
**Branch:** `assembly-phase-8`. **No merge to main.**
**Status: BUILT, suite green, gates checked below — measured, not
claimed from memory.**

## What was built, in order

1. **Sherlock KID rebind first** (`scribe/kid_seam.py`,
   `scribe/sherlock_adapter.py`, `scribe/pipeline.py`,
   `tests/test_kid_seam.py`). Proper seam, never hard-coded:
   the live KATIE record for a turn is passed into the case
   bundle at runtime; legacy bundles reconcile by exact text +
   channel + sender against the live K-record, and an item that
   matches nothing stays unbound — nothing is invented.
2. **Interface backend** (`scribe/personas.py`,
   `scribe/model_sockets.py`, `scribe/interface.py`,
   `scribe/interface_hands.py`, `scribe/interface_server.py`,
   `tests/test_phase8_interface.py`). One conversation through
   ARCHEE (MockProvider — deterministic, no model), record link
   per reply, days/day/search, in-page observing, Sherlock
   requisition + deliver, fenced ROSIE hands, close-day button +
   typed command, loopback-only HTTP server.
3. **Interface page** (`scribe/interface_page.html`,
   `tests/test_phase8_page.py`). One local browser page, no
   external assets, no popups.
4. **Two fixes by the coordinator after the builders reported:**
   the Sherlock HTTP route used `interface.ENDPOINT` (an
   attribute that does not exist — the constant lives on the
   module), so every requisition over HTTP 400'd; fixed to use
   the module constant. And the backend HTTP test still expected
   GET / to 404 ("no page yet") — updated to expect the page
   now that it exists.

## Measured results

- **Full suite: 137 passed, 0 failed** (`python3 -m pytest -q`,
  12.67s, measured by the coordinator after the fixes).
  Baseline before Phase 8: 103 passed. New tests: 5 (KID seam)
  + 17 (interface backend) + 12 (page) = 34.
- **Coordinator's own HTTP gate run** (fresh tmp data dir,
  fictional content only): GET / 200; talk returns a reply with
  a KID + KATIE event id that `record_for()` resolves;
  Sherlock requisition 200 (status `requisitioned`), deliver
  200 with a Watson telling and a clinical bundle whose item
  carries the pipeline's KID; ROSIE request refused outside
  the workspace (400, plain message), approved inside it;
  close-day via button; `verify_all()` green after
  (ratter chain ok, KATIE chain intact, Watson ok).

## Gates (from the design doc) — checked

1. **One place, end to end.** PASS — talk, record, days, close,
   Sherlock, ROSIE all work over the one loopback server on a
   fresh data dir, fictional content only.
2. **Record one click away, and true.** PASS — every reply
   carries kid / katie_event_id / day / tick; `verify_all()`
   green before and after.
3. **Derived stays labelled.** PASS — Watson tellings filed as
   judgments, ELLE lessons derived, summaries derived; the
   page labels facts, derived, and judgments separately.
4. **Cannot-answer is shown, not hidden.** PASS — a question
   with nothing in the record returns `erie_cannot_answer:
   True` with a plain note, not a guessed reply.
5. **Curator forward / Sherlock backward, visibly separate.**
   PASS — a deliver files a judgment only; the day's facts
   are identical before and after (tested).
6. **Sherlock takes time, honestly.** PASS — requisition
   returns at once with status `requisitioned`; talk keeps
   working while it is out; delivery brings the telling with
   claims + citations and the clinical bundle underneath.
   Honest refusal, verified by the coordinator: a deliver
   with no KID-bound evidence inside its stated bounds
   returns a plain 400 ("no KID-bound evidence … nothing
   verified to tell, so nothing is told") instead of
   inventing a story.
7. **Hands only with approval.** PASS — no environment, no
   request; cwd outside the workspace refused; approval
   record shows the exact command / cwd / timeout; approve
   issues to the queue; nothing runs inline (no done file
   appears without a poller).
8. **No secrets, no scraping.** PASS — observing off by
   default, per-host switches, redaction holds (suite green);
   a fake token appears in no filed file (existing tests).
9. **Modular, still.** PASS — no engine merged, no vendored
   tree edited, no file over ~500 lines (largest new file:
   `interface_page.html`, 482 lines; `interface.py`, 441);
   only new files plus the KID-seam wiring in
   `pipeline.py` / `sherlock_adapter.py`; `demo/chat.html`
   untouched.
10. **Darren's gates stop the build.** PASS — the two open
    sub-parts were not decided (see below); the build
    stopped at neither, because it never reached them.

## What was NOT built (Darren's rulings, kept)

- **No model provider.** ELLE's CognitiveProvider and
  Watson's LlmAnalyzer are sockets, left empty
  (`scribe/model_sockets.py` returns None for both).
  Replies come from the deterministic MockProvider, labelled
  as such — no model call anywhere in this build.
- **Psyrene is NOT built.** She is shown as in development
  in the persona plate and cannot start a session.
- **Caveman try-out does NOT run.** No caveman cartridge is
  registered in ARCHEE in Scribe — `cartridges()` returns
  `("brunel",)` only. The plate reports caveman
  `not_available` with that plain reason. It was not faked.
  A try-out needs a real cartridge registration first.
- **Big Wheel + dock animation: NOT built.** Parked for
  later, recorded in the design doc. The page has a plain
  days list and search, no wheel, no folder animation.
- **No literal Chrome run happened.** Not a gate (ruling 9),
  and it can only happen in Darren's own browser. The
  end-to-end proof here is HTTP-only, no browser.
- **No KT neuron, no KTN-LLM, no trifecta-loop or
  monitoring-layer mechanism.** Dark / stealth, untouched.

## Still open — not decided by this build

- Whether the new page replaces, sits beside, or retires
  `demo/chat.html` (left untouched).
- Exactly what the ROSIE approval screen must display
  beyond the design's default (exact command, working
  directory, timeout — that display is the design's
  default, NOT a Darren ruling).
- The literal Chrome run in Darren's own browser (his step,
  when ready).
- Caveman cartridge registration (needed before a Caveman
  try-out can run).

## How to run it (local, loopback only)

```sh
python3 -m scribe.run_interface --data data --port 8766
```

Then open `http://127.0.0.1:8766/` in the browser. The
bridge (`python3 -m scribe.run_bridge`) still serves
observations on 127.0.0.1:8765. Nothing here listens on the
network, and nothing sends anything anywhere.
