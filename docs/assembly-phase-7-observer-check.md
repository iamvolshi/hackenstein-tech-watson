# Phase 7 — Observer: PEEP looks into the browser — observer check

**Date:** 2026-11-05. **Branch:** `assembly-phase-7`. **Exit: GREEN.**
**Suite at exit:** 103 passed, 0 failed (`python3 -m pytest`).

## The correction this phase implements

Darren, 2026-11-05: "You use peep to look into the browser.
There's a browser cache when you type in the boxes, there's also
the event bus on the way back that brings the reply, you can grab
what we need from those places."

Observation is PEEP looking into the browser on Darren's own
machine — what is typed into the boxes, and the reply coming back
on the event bus. NOT scraping. NOT automated copying from
servers. The old per-site "observation acknowledgment" gate
(LinkedIn/WhatsApp ToS quotes, checkbox blessing a ban risk) was
the wrong framing and is struck — in `extension/gates.js`, the
popup, `extension/README.md`, the root `README.md`, and
`scribe/snapshot.py`. The old tests pinning the ToS quotes and
the ack checkbox were REPLACED, not kept
(`tests/test_extension_gates.py` says so in its header).

What remains is a plain per-host on/off toggle — the user
chooses where to observe — plus the protective pins: the
manifest has no chat-host permissions, no content_scripts, no
webRequest/cookies/history/debugger permissions; both content
scripts stay read-only (no click/type/send, no
cookies/localStorage).

## What was proven (measured, 2026-11-05)

### Node DOM-stub harness (no real browser in this VM)

`node tests/node_observer_harness.js` — fake DOM + chrome +
window + fetch/XHR/WebSocket, the REAL bundles loaded in
injection order (redaction, page-bus, observe.js):

```
observer capture OK: 7 posts — 2 dom, 2 typed, 3 bus; redaction held on 2 fake tokens
```

- 2 DOM rows filed at load (capture "dom", the fallback).
- Typed input captured at send, twice: Enter in the composer
  and the send-button click — exact bridge payload shape
  (`source`/`endpoint`/`sender`/`text`/`when`/`kind`/`observer`/
  `when_source`/`capture`), sender Mara from the box's
  `data-scribe-self`, capture "typed".
- Event bus captured the reply from the `replies.json` fetch
  response (capture "bus", `when_source` "platform"), and the
  fetch still returned its payload untouched to the page.
- The same reply arriving in the DOM afterwards filed once
  (seen-set dedupe on sender + redacted text).
- XHR and WebSocket chat-shaped responses also forwarded
  (capture "bus").
- Redaction ran before send on both places: `api_key:
  sk-live-12345` (typed) and `api_key: sk-live-99999` (bus)
  arrived as `api_key: [REDACTED]`; neither fake token appears
  in any post.

### Python suite: 103 passed, 0 failed

New `tests/test_observer_capture.py` (8 tests): the harness
run, page-bus MAIN-world/read-only pins, background injection
order, demo composer + simulated bus, and the capture field end
to end — `ChatEvent` default "dom", validation, PEEP payload
round-trip (pre-capture stored events read back as "dom"),
pipeline filing `capture` into the Curator fact's `what`,
snapshots keeping "dom", and the RATTER refile path keeping
capture.

Updated pins: `test_peep_observation.py` (PeepEvent payload now
carries `"capture": "dom"`), `test_devsnitcher_wiring.py`
(`redactObserved(obs.text)`; background test now finds the
isolated-world injection among the two `files:` lists).

### End-to-end bridge check (throwaway script, not committed)

`python3 /tmp/phase7_observer_check.py` — the real bridge on a
fresh temp data dir, driven over HTTP exactly as the extension
does (one typed, one bus, one dom POST to `/observe`):

- 3 events accepted (202). Bridge exit rc 0.
- `verify_all()`: peep 3, ratter ok ("chain ok: 3 entries"),
  katie ok ("4 entries, chain intact"), sherlock 3, watson ok,
  curator 8 entries.
- Capture provenance in every layer: PEEP `["typed", "bus",
  "dom"]`, RATTER `["typed", "bus", "dom"]`, Curator facts
  `["typed", "bus", "dom"]`.
- Refile from RATTER idempotent: appended 0, skipped 3.
- Temp data dir removed afterwards.

## Design decisions (recorded)

- **file_observation gained an additive keyword-only param**
  (`capture: str = "dom"`), filed into the fact's `what`. No
  collision with the other builder's day-summary work in
  `scribe/curator_file.py` — that work is untouched; the param
  defaults so every existing caller is unaffected. Snapshots
  keep "dom" via the default (they were never captured live).
- **RATTER carries capture too**: `RatterEntry` gained a
  `capture` field (default "dom", read from the envelope
  payload), so the `refile_from_ratter` path files it as well.
  Every filed fact shows its capture, whichever path filed it.
- **Typed sender is "you"** unless the box names the local user
  (`data-scribe-self`; the demo names Mara). Typed capture
  listens in the capture phase so the box is read before the
  page's own send handler clears it.
- **The bus hook never touches a request or a response**: it
  reads `response.clone()` (fetch), the `load` event's
  `responseText` (XHR), and text frames (WebSocket, best
  effort). A non-chat response forwards nothing; any hook
  failure leaves the page working as if the hook were absent.

## What did not fit / follow-ups

- **No literal Chrome run in this phase.** The JS was proven
  under the DOM stub and the Python pipeline end to end over
  HTTP. The literal extension click-through on the demo page in
  Darren's browser is still the remaining check — nothing here
  claims a Chrome session happened.
- **Typed capture needs the composer to exist when the script
  loads, or to arrive later.** `watchComposer()` runs at load
  and again on every DOM mutation, so late-rendering chat apps
  are covered once the box appears; a box that never matches
  the known selectors has no typed capture (DOM fallback only,
  never a guess).
- **WebSocket is best-effort.** The wrap observes text frames;
  binary frames and sockets opened before injection are not
  seen. Fetch/XHR carry the demo and the known hosts.
- **Historical phase docs keep their old wording.**
  `docs/assembly-phase-2-senses-check.md` still says live
  observation "stays gated on Darren's acknowledgment" — that
  is the Phase 2 record as it stood, not a live gate. Not
  rewritten.
