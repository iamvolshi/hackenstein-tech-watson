# Phase 5 — Director: ARCHEE — director check

**Date:** 2026-11-05. **Branch:** `assembly-phase-5`. **Exit: GREEN.**
**Suite at exit:** 72 passed, 0 failed (`python3 -m pytest`; baseline 65 + 7 new).

**Gate resolved 2026-11-05 — Darren's ruling:** "Get the Archie engine
to boot up Katie and Ellie and Erie because those things weren't
around when I built Archie. Archie was the first build." ARCHEE's
boot is the ONE boot path. The loop's boot is retired as a live path
— `scribe/arche_boot.py` is now a thin delegate to the unified boot,
kept only so old call sites keep their shape.

## What changed (Scribe glue only — `archee/` untouched)

- **`scribe/archee_adapter.py` — the unified boot.** `ArcheeEngine`
  now takes a data dir and boots in order: `ARCHEngine().boot()`
  (cartridge registry, session store — it touches no engine), then
  `EngineLoop.boot()` on the data dir (KID birth/reload, chain
  verify, record read-back). A tampered chain raises `KatieError`
  out of the constructor: the ARCHEE boot refuses, fail closed.
  `ArcheeEngine()` with no data dir still boots ARCHEE alone, with
  no loop and no K-record — the engine on its own, for tests of the
  engine itself.
- **Turns carry the loop's context.** `turn()` runs the loop first
  (TEMPE stamp, ERIE retrieval from the durable pool, KATIE
  registration), then runs the ARCHEE turn with the engine-context
  block appended to the request's system-prompt slot — the
  system-message slot the loop's own `EngineContext.to_text()` is
  designed for — via a small provider wrapper
  (`_ContextCarryingProvider`) in the adapter. The reply is then
  recorded in the K-record (`record_reply`, ELLE deriving over the
  pool). **The K-record is the single source of truth:** turns run
  through ARCHEE are recorded in it; ARCHEE's session turns are the
  engine's own session record, not a second truth. If they ever
  disagreed, the K-record wins.
- **Session stamped at creation.** `new_session()` writes
  `scribe_kid` and `scribe_boot_day` into session metadata —
  ARCHEE's own seam, set here because ARCHEE copy-protects metadata
  read-only after creation.
- **`scribe/arche_boot.py` — thin delegate.** `boot()` now builds
  `ArcheeEngine(data_dir)` and returns its loop + resume. Same shape
  in, same shape out; one live path underneath.
- **`scribe/pipeline.py` — boots through the unified boot.**
  `self.archee = ArcheeEngine(self.data_dir / "engines")`;
  `self.loop` / `self.resume` come from it; shutdown goes through
  `self.archee.shutdown()`. `run_bridge.py` needed no change — it
  boots through the pipeline.

## Why the context rides a provider wrapper (not session metadata)

Two ARCHEE seams were examined and one was measured shut:

- **Session metadata does not reach the provider on the production
  path.** `run_session_turn()` → `run_enhanced_turn()` builds its
  provider request with `session_metadata={}` — empty. Only the
  deprecated `assemble_session_request()` shim passes session
  metadata into the prompt, and the task forbids building on it.
  Metadata is still used — for the KID/day stamp at session
  creation — but it cannot carry a per-turn context.
- **The provider request is the seam that does.** The wrapper
  appends the context block after the cartridge's own system prompt
  (kept, never replaced) and forwards the request otherwise
  unchanged; the response passes through untouched. The forwarded
  request is kept as `last_request`, so the check shows exactly what
  the provider received.

## What was proven (measured, fresh temp data dir, 2026-11-05)

Run: `python3 /tmp/phase5_director_check.py` from the repo root
(throwaway script, not committed — the procedure is below so it can
be re-run). **45/45 checks passed.**

6 fictional demo-style chat events (Mara/Theo, endpoint "Harbour Café
— chat with Theo (Scribe demo)", same style as Phase 3) were filed
through `ScribePipeline.observe` first, so the ARCHEE turns worked
on a real filed record, not a hand-built pool:

1. Mara: "Coffee tomorrow at the Harbour Café?"
2. Theo: "Meet Tuesday at 3 at the Harbour Café, I'll bring the pastries"
3. Mara: "I love harbour coffee, the dark roast is the best"
4. Theo: "Harbour mornings are the best, the light on the water"
5. Mara: "I'll bring the notebook, the harbour one with the blue cover"
6. Theo: "See you Tuesday at 3 then"

Fresh boot minted KID `AAAAAAAAAAAAAAAAau0nbxJoyZ3u8bIc` (a second run
minted `AAAAAAAAAAAAAAAAau0naTh4t_bzaj5b` — a fresh KID per fresh dir,
as designed). Day 20763 (TEMPE stamps by UTC; same day count the live
loop reports).

### The unified boot

- Pipeline boots through `ArcheeEngine` (`isinstance` proven at
  runtime); ARCHEE booted; cartridges `('brunel',)`; 32-char KID;
  fresh chain `0 entries, chain intact`.
- All four engines up under the one boot: TEMPE stamps every turn on
  day 20763 with advancing ticks; KATIE chain intact after filing
  (`6 entries, chain intact`); ERIE retrievable from the pool (hit
  `[day 20763, tick 1] Theo — "Meet Tuesday at 3 at the Harbour
  Café, I'll bring the pastries"`); ELLE deriving — 2 lessons (below).

### The turn, with the loop's context in the provider request

Session booted on `brunel`, stamped at creation with
`scribe_kid` = the loop KID and `scribe_boot_day` = 20763. One turn,
question "When do we meet Tuesday?", through a recording provider
that captures the exact request and answers like Mock:

- Reply: the Mock reply, `Hello! I am Brunel. How can I help you
  today?` — the wrapper changes the request, never the response.
- The provider-side request's system prompt carries, verbatim: the
  KID; `absolute day 20763` and the tick; the ERIE evidence
  ("Meet Tuesday at 3 at the Harbour Café"); both ELLE lessons.
- The adapter kept the identical context block
  (`last_context_text == last_context.to_text()`); the session
  recorded the turn; the K-record holds the ARCHEE user turn and
  the reply as its last two turns.

### ERIE happy path AND cannot-answer through the ARCHEE turn

- Happy path: `erie.found=True`, hit bound to the Tuesday meeting
  evidence above.
- Cannot-answer path: "What is the name of Theo's dog?" —
  `erie.found=False`, `hits=[]`; the context and the provider
  request both carry `no record of this in the K-record. Say so if
  asked — do not invent one.`; the word "dog" appears nowhere in
  the provider request's system prompt. No guessed answer.

### ELLE learning

Two lessons derived and filed by the pipeline, before any ARCHEE turn:

1. `Mara loves harbour coffee, the dark roast is the best`
   (`source: derived:preference`).
2. `'harbour' comes up often — a recurring topic`
   (`source: derived:repetition`).

Both filed in `engines/elle-lessons.jsonl` with `kind: derived`.
The K-record holds turns only — no lesson text in it. **Gossip
stays gray:** a bare-coordinator progression turn (no
CognitiveProvider) returned `rule=None`,
`cognitive_response=None`, `gossip_state=GRAY`. No Rule ever forms.

One honest extra: the ARCHEE turns themselves derived a third
lesson on the reply pass — `'tuesday' comes up often — a recurring
topic` — because the Tuesday question joined the pool and "tuesday"
then sat in three distinct user turns. That is the engine working
as designed, not a defect; the reboot check asserts the earlier
lessons are kept and the log has no duplicates, not an exact list.

### Chains and read-back

- `verify_all()` green after the turns: peep 6, RATTER
  `chain ok: 6 entries`, KATIE `10 entries, chain intact`, WATSON
  `watson sdk ok`, SHERLOCK 6 evidence, Curator 15 entries.
- K-record holds all 10 turns: 6 filed events + 2 ARCHEE user turns
  + 2 ARCHEE replies.
- Reboot reloads the same KID, same 10 turns, chain
  `11 entries, chain intact` (the exit-append added one, same
  designed behaviour as Phases 1–4), lessons reloaded deduped (3,
  the two above plus the Tuesday one).
- Tamper fails closed: on a *copy* of the data dir (never the real
  one), flipping `k_start` 0 → 1 on line 0 made the unified boot
  refuse: `k-record line 0: k_start 1 breaks contiguity
  (expected 0)`. The real dir still boots afterwards, same KID.

### One boot path

- `pipeline.py` contains `ArcheeEngine(` and no mention of
  `arche_boot`; `arche_boot.py` contains `ArcheeEngine(data_dir)`.
- Only `archee_adapter.py` constructs `EngineLoop` anywhere under
  `scribe/*.py` (grep-proven in the check).
- The delegate boots the same way at runtime: `arche_boot.boot()`
  on a fresh dir mints a KID with a clean chain, and a unified boot
  on the same dir reloads that same KID.

## How to re-run

```python
# 1. Boot a pipeline on a FRESH temp data dir (never the repo's data/):
from scribe.pipeline import ScribePipeline
from scribe.peep_adapter import ChatEvent
pipe = ScribePipeline("/tmp/phase5/data")
pipe.archee           # -> ArcheeEngine: the one boot
pipe.resume.kid       # -> 32-char KID

# 2. File fictional events through it (the 6 above, same shape):
pipe.observe(ChatEvent(source="demo",
    endpoint="Harbour Café — chat with Theo (Scribe demo)",
    sender="Mara", text="Coffee tomorrow at the Harbour Café?",
    when="2026-11-05T14:02:00Z", kind="message",
    observer="extension", when_source="platform"))
# ... (the other 5 events; see above)

# 3. A session on brunel, a turn through ARCHEE with loop context:
session_id = pipe.archee.new_session()   # metadata: scribe_kid, scribe_boot_day
reply = pipe.archee.turn(session_id, "When do we meet Tuesday?",
                         channel_id=channel_id_for(
                             "Harbour Café — chat with Theo (Scribe demo)"),
                         author_name="Mara")
pipe.archee.last_context_text   # -> the engine-context block sent
pipe.archee.last_request.system_prompt  # -> what the provider received

# 4. The cannot-answer path:
pipe.archee.turn(session_id, "What is the name of Theo's dog?")
pipe.archee.last_context.erie.found   # -> False

# 5. Verify and shut down:
pipe.verify_all()   # peep 6, ratter ok, katie ok, watson ok
pipe.shutdown()     # exit-append
```

Or run the throwaway script that does all of the above and asserts
every number: `python3 /tmp/phase5_director_check.py`
(the script was not committed; the procedure above is the durable
record). It prints `45/45 checks passed`.

## What did not fit / follow-ups

- **Two checks failed on the first run, and both were my
  expectations, not the engine.** (1) The reboot test expected
  `turns_total` to grow by one across shutdown + reboot; the
  exit-append is a session record, not a turn, so the turn count is
  unchanged while the chain grows by one entry (14 turns, 14 → 15
  entries). The test was corrected to assert exactly that. (2) The
  check script expected the lesson list to be exactly the two
  pre-turn lessons after reboot; the ARCHEE turns derived a third
  (`'tuesday' comes up often`). Corrected to subset + deduped.
  Anyone re-running should expect the lesson list to grow when new
  user turns join the pool — that is ELLE deriving, not drift.
- **Session metadata cannot carry a per-turn context, by ARCHEE's
  own shape.** The production path builds its provider request with
  empty session metadata, and metadata is read-only after creation.
  The KID/day stamp at creation is the most metadata can do; the
  per-turn context rides the provider wrapper. If ARCHEE ever plumbs
  session metadata into `run_enhanced_turn`, the stamp is already
  there to use — but nothing in this phase depends on that.
- **`ArcheeEngine()` with no data dir boots ARCHEE alone.** That is
  deliberate (tests of the engine itself), not a second boot path:
  no loop is constructed, no K-record exists, and `loop` raises if
  touched. The pipeline always passes a data dir.
- **No live observation, no model.** All 6 events are fictional
  demo content; all turns ran on the MockProvider. No
  CognitiveProvider is wired for ELLE and none was added; live
  observation stays gated on Darren's acknowledgment
  (ASSEMBLY-PLAN.md Phase 2 gate).
- **No defect found in the vendored trees.** Nothing under
  `archee/` (or any other vendored tree) was edited; the only
  changed files are `scribe/archee_adapter.py`,
  `scribe/arche_boot.py`, `scribe/pipeline.py`, plus the new test
  file and this note.
