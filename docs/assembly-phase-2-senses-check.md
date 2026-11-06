# Phase 2 — Senses: PEEP + RATTER + DEVSnitcher — senses check

**Date:** 2026-11-05. **Branch:** `assembly-phase-2`. **Exit: GREEN.**
**Suite at exit:** 65 passed, 0 failed (`python3 -m pytest`).

## What was proven (measured, fresh temp data dir, 2026-11-05)

Run: `python3 /tmp/phase2_senses_check.py` from the repo root
(throwaway script, not committed — the procedure is below so it can
be re-run). 28/28 checks passed:

The bridge (`python3 -m scribe.run_bridge --data <temp> --port 8765`)
was driven over HTTP on 127.0.0.1:8765 exactly as the Scribe Observer
extension does — same endpoint (`POST /observe`), same payload shape
(`source`/`endpoint`/`sender`/`text`/`when`/`kind`/`observer`/
`when_source`), same redaction step before sending. 12 fictional
demo-style chat events (the 5 messages from `demo/chat.html`, plus 7
invented continuations in the same fictional Mara/Theo style, all
under the demo endpoint "Harbour Café — chat with Theo (Scribe
demo)").

1. **Redaction runs the real DEVSnitcher code.** Each text passed
   through the real bundle (`extension/content/devsnitcher-redaction.js`,
   via node) before sending — the same `redactText` the extension's
   `redactObserved()` calls. The other 11 texts passed through
   verbatim.
2. **Bridge starts.** `GET /health` answered on 127.0.0.1:8765;
   fresh boot minted KID `AAAAAAAAAAAAAAAAau0ZDlhr0Ww-8zNw`, 0 turns.
3. **12 events accepted over HTTP.** All 12 POSTs answered 202.
4. **PEEP store event count 12.** Read-only SQLite count on
   `peep.sqlite3`: 12 chat events (`chat.message`/`chat.reply`).
5. **RATTER chain verified.** `verify()` ok: `chain ok: 12 entries`.
6. **KATIE chain verified.** `13 entries, chain intact` on the
   second boot (12 turns + the exit-append from the bridge shutdown).
7. **Curator filed 30 entries: 12 facts + 18 derived.**
   12 `scribe-observation` facts (one per event), 6
   `scribe-derived` judgments (2 appointment, 2 invitation,
   2 commitment — measured per message, see below), 12
   `scribe-watson-telling` entries (one deterministic telling per
   newly filed event).
8. **SHERLOCK case bundle grew to 12 evidence items** for the chat.
9. **WATSON health ok** (`watson sdk ok`).
10. **`verify_all()` all green on the second boot** — peep 12,
    ratter ok, katie ok, watson ok, sherlock 12, curator 30.
11. **Restart re-reads the record.** Third boot: same KID, peep
    still 12, ratter still ok, katie still ok, curator still 30,
    turns preserved at 12. (KATIE chain grew 13 → 14 entries
    across the third boot's own exit-append — same designed
    behaviour as Phase 1: the exit-append consumes a chain entry,
    not a turn.)
12. **DEVSnitcher redaction proven end to end.** Event 8 carried
    an obviously FAKE token string, `api_key:
    sk-test-fake-token-12345` (fake — no real credential anywhere).
    It arrived in the record as `api_key: [REDACTED]`. The literal
    string `sk-test-fake-token-12345` appears in NO file in the
    whole temp data dir (PEEP payloads, `ratter.jsonl`,
    `k-record.jsonl`, engine files — all checked), while
    `[REDACTED]` is present in each.
13. **Clean shutdown.** SIGINT → exit-append, bridge exited rc 0.
14. **Temp data dir removed afterwards** (`/tmp` is a 512 MB tmpfs).

Derived judgments, measured per message (`scribe.derive.derive`):

- event 1 "coffee tomorrow" → appointment
- event 2 "Meet Tuesday" → appointment
- event 3 "I'll bring" → commitment
- event 4 "Would you like to join" → invitation
- event 6 "I'll book" → commitment
- event 11 "Would you like to join" → invitation

## How to re-run

```python
# 1. Start the bridge on a FRESH temp data dir (never the repo's data/):
python3 -m scribe.run_bridge --data /tmp/phase2/data --port 8765

# 2. Redact each text through the real DEVSnitcher bundle first
#    (node; extension/content/devsnitcher-redaction.js), then POST
#    exactly as extension/content/observe.js does:
#    POST http://127.0.0.1:8765/observe
#    {"source": "demo", "endpoint": "Harbour Café — chat with Theo (Scribe demo)",
#     "sender": "Mara", "text": "<redacted>", "when": "2026-11-05T14:02:00Z",
#     "kind": "message", "observer": "extension", "when_source": "platform"}

# 3. Ctrl-C (exit-append), then boot a pipeline on the same dir:
from scribe.pipeline import ScribePipeline
pipe = ScribePipeline("/tmp/phase2/data")
pipe.verify_all()   # peep_events, ratter_ok, katie_ok, watson_ok,
                    # sherlock_evidence, curator_entries — all green
pipe.shutdown()
```

Or run the throwaway script that does all of the above and asserts
every number: `python3 /tmp/phase2_senses_check.py` (the script was
not committed; the procedure above is the durable record).

## What did not fit / follow-ups

- **No literal Chrome click-through in this phase.** The bridge
  was driven over HTTP exactly as the extension does; the literal
  extension click-through on the demo page was proven in v0.1 and
  is covered by `tests/test_extension_gates.py` (plus
  `tests/test_devsnitcher_wiring.py` pinning that observe.js calls
  the real redaction bundle before sending). Nothing here claims a
  Chrome session happened.
- **A bare `sk-...` string is NOT redacted by the real DEVSnitcher
  patterns.** `devsnitcher/redaction/tokens.ts` catches Bearer /
  Basic / `key: value` forms only — a token with no key label
  passes through verbatim. The fake-token event here used the
  `api_key:` form, which is what the extension actually catches.
  Whether bare-token patterns belong in DEVSnitcher is a follow-up
  for Darren, not a change made here (vendored code is never
  edited, and the redaction rules are DEVSnitcher's to set).
- **Redaction happens client-side, before the bridge.** The bridge
  stores verbatim what it receives — that is by design (the
  extension redacts before text leaves the page). A caller that
  POSTs to `/observe` directly bypasses redaction; the bridge
  cannot tell a raw POST from an extension POST. That is the
  standing architecture, recorded here, not a defect found in
  this phase.
- **KATIE chain count grows by one per shutdown.** 13 entries on
  boot 2, 14 on boot 3 — the exit-append adds an entry each time.
  Turns stay 12. Same note as Phase 1; not a turn count.
- **No live observation.** All 12 events are fictional demo
  content. Live LinkedIn / WhatsApp observation stays gated on
  Darren's acknowledgment (ASSEMBLY-PLAN.md Phase 2 gate).
- **No defect found, no code changed in this phase.** The only
  commit is this note.
