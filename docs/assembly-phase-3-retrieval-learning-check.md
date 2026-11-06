# Phase 3 — Retrieval + learning: real ERIE + ELLE — retrieval-learning check

**Date:** 2026-11-05. **Branch:** `assembly-phase-3`. **Exit: GREEN.**
**Suite at exit:** 65 passed, 0 failed (`python3 -m pytest`).

## What was proven (measured, fresh temp data dir, 2026-11-05)

Run: `python3 /tmp/phase3_retrieval_learning_check.py` from the repo root
(throwaway script, not committed — the procedure is below so it can
be re-run). 15/15 checks passed:

6 fictional demo-style chat events (Mara/Theo, endpoint "Harbour Café
— chat with Theo (Scribe demo)", same style as `demo/chat.html`)
were filed through `ScribePipeline.observe` first, so ERIE and ELLE
worked on a real filed record, not a hand-built pool:

1. Mara: "Coffee tomorrow at the Harbour Café?"
2. Theo: "Meet Tuesday at 3 at the Harbour Café, I'll bring the pastries"
3. Mara: "I love harbour coffee, the dark roast is the best"
4. Theo: "Harbour mornings are the best, the light on the water"
5. Mara: "I'll bring the notebook, the harbour one with the blue cover"
6. Theo: "See you Tuesday at 3 then"

Fresh boot minted KID `AAAAAAAAAAAAAAAAau0ZzVX6Ybap19DZ`. The ERIE pool
was the recorded K-record itself (`loop._pool()`, 6 turns).

### ERIE happy path

Question asked: **"When do we meet Tuesday?"**

- Readiness packet: `READY`; render: `ANSWERED`.
- Hit, with bound evidence: `[day 20763, tick 1] Theo —
  "Meet Tuesday at 3 at the Harbour Café, I'll bring the pastries"`,
  KID `AAAAAAAAAAAAAAAAau0ZzVX6Ybap19DZ`,
  event id `01a1ae2c-cb1d-7333-8cce-f499096b76a1`.
  (Day 20763, not 20762 as in Phases 1/2: TEMPE stamps by UTC and
  this run was 19:03 EST = 00:03 UTC on Nov 6. Same day count the
  live loop reports; the date rolled under it.)

### ERIE cannot-answer path (mandatory, exercised, not just the happy path)

Question asked: **"What is the name of Theo's dog?"** — no dog is
mentioned anywhere in the record.

- Readiness packet: `BLOCKED_INSUFFICIENT_EVIDENCE`;
  render: `CANNOT_ANSWER`; adapter `found=False`, `hits=[]`.
- No guessed answer. The outcome, verbatim from the gate:
  `readiness=BLOCKED_INSUFFICIENT_EVIDENCE render=CANNOT_ANSWER`.
  (The readiness packet carries no separate `blocker` string —
  `blocker=None` on the packet; the state itself is the answer.)

### ELLE learning

Driven through the real `SlowPathCoordinator` via the adapter, over
the recorded pool, by the pipeline itself (it runs `elle.derive`
after every observed event). Two lessons derived and filed:

1. `Mara loves harbour coffee, the dark roast is the best`
   (`source: derived:preference` — formed on first sight, event 3).
2. `'harbour' comes up often — a recurring topic`
   (`source: derived:repetition` — formed when the coordinator
   measured the third distinct turn carrying "harbour", event 4).

Both filed in `engines/elle-lessons.jsonl` as separate lines,
`kind: derived`, `source: derived:<rule>`. The K-record holds turns
only (6 entries, all `subject: turn`) — no lesson entry rewrote it,
and no lesson text was appended to the K-record. A fresh adapter
re-deriving over the recorded pool alone produced the exact same two
lessons, in the same order.

**Gossip stays gray.** Both theses sit in the coordinator as
`GossipState.GRAY`. A direct progression turn through a bare
`SlowPathCoordinator` (no CognitiveProvider) returned
`rule=None`, `cognitive_response=None`, `gossip_state=GRAY`.
No Rule ever forms — that socket stays a socket; no provider was
wired, no model, no key.

### Chains and read-back

- `verify_all()` green before shutdown: peep 6, RATTER
  `chain ok: 6 entries`, KATIE `6 entries, chain intact`, WATSON
  `watson sdk ok`, SHERLOCK 6 evidence, Curator 15 entries.
- Record reads back verbatim, in order: all 6 turns.
- Reboot reloads the same KID, same 6 turns, chains still green
  (KATIE `7 entries, chain intact` — the exit-append added one,
  same designed behaviour as Phases 1/2), lessons reloaded from
  the log (2, deduped — no copies on restart).
- Temp data dir removed afterwards (`/tmp` is a 512 MB tmpfs).

## How to re-run

```python
# 1. Boot a pipeline on a FRESH temp data dir (never the repo's data/):
from scribe.pipeline import ScribePipeline
from scribe.peep_adapter import ChatEvent
pipe = ScribePipeline("/tmp/phase3/data")

# 2. File fictional events through it:
pipe.observe(ChatEvent(source="demo",
    endpoint="Harbour Café — chat with Theo (Scribe demo)",
    sender="Mara", text="Coffee tomorrow at the Harbour Café?",
    when="2026-11-05T14:02:00Z", kind="message",
    observer="extension", when_source="platform"))
# ... (the other 5 events, same shape; see above)

# 3. ERIE over the recorded pool:
from scribe.engines.erie import ErieRetriever
pool = pipe.loop._pool()
ErieRetriever().retrieve(pool=pool, query="When do we meet Tuesday?")
# -> found=True, hit [day, tick] Theo "Meet Tuesday at 3 ..."
ErieRetriever().retrieve(pool=pool, query="What is the name of Theo's dog?")
# -> found=False, hits=[] (readiness BLOCKED_INSUFFICIENT_EVIDENCE,
#    render CANNOT_ANSWER)

# 4. ELLE lessons are already in pipe.loop.elle.lessons(), filed at
#    data/engines/elle-lessons.jsonl with kind "derived":
pipe.loop.elle.lessons()
# -> ['Mara loves harbour coffee, the dark roast is the best',
#     "'harbour' comes up often — a recurring topic"]

# 5. Verify and shut down:
pipe.verify_all()   # peep 6, ratter ok, katie ok, watson ok
pipe.shutdown()     # exit-append
```

Or run the throwaway script that does all of the above and asserts
every number: `python3 /tmp/phase3_retrieval_learning_check.py`
(the script was not committed; the procedure above is the durable
record).

## What did not fit / follow-ups

- **One check failed on the first run, and it was my script, not
  the engine.** I hardcoded the expected day as 20762 (the Phase
  1/2 number); the run stamped 20763 because TEMPE works in UTC
  and it was past midnight UTC. The hit was correct in every
  field — only my expectation was stale. Fixed the script to
  compare against the recorded turn's own day and re-ran: 15/15.
- **The cannot-answer packet carries no `blocker` string.**
  `readiness.blocker` is `None`; the gate outcome is carried by
  the state names alone (`BLOCKED_INSUFFICIENT_EVIDENCE` /
  `CANNOT_ANSWER`). That is ERIE's own shape, not a gap in the
  check — but anyone re-running this should expect the state,
  not a message.
- **ERIE reads the pool before the asking turn is appended**
  (by design in `EngineLoop.run` — a turn never retrieves
  itself). The happy-path question here was asked directly
  against the adapter over the already-filed pool, so it is a
  check of the adapter + engine, not of the loop's per-message
  retrieval timing. The loop's own per-message ERIE pass ran on
  every filed event and never errored.
- **ELLE's repetition lesson keys on the word, not the meaning.**
  "harbour" recurs across "Harbour Café", "harbour coffee",
  "Harbour mornings", "the harbour one" — four different senses
  of the same word in one café chat. The lesson is honest about
  what it measured (a recurring word), and it is labelled
  derived, not fact. Whether a repetition lesson should need a
  shared sense as well as a shared word is a follow-up for
  Darren, not a change made here (vendored code is never edited).
- **No live observation, no model.** All 6 events are fictional
  demo content. No CognitiveProvider is wired for ELLE and none
  was added; no WATSON model call either (deterministic telling
  only). Live observation stays gated on Darren's acknowledgment
  (ASSEMBLY-PLAN.md Phase 2 gate).
- **No defect found, no code changed in this phase.** The only
  commit is this note.
