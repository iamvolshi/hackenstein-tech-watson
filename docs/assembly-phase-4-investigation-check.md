# Phase 4 — Investigation: SHERLOCK + WATSON — investigation check

**Date:** 2026-11-05. **Branch:** `assembly-phase-4`. **Exit: GREEN.**
**Suite at exit:** 65 passed, 0 failed (`python3 -m pytest`).

## What was proven (measured, fresh temp data dir, 2026-11-05)

Run: `python3 /tmp/phase4_investigation_check.py` from the repo root
(throwaway script, not committed — the procedure is below so it can
be re-run). 39/39 checks passed:

7 fictional chat events (Nadia/Owen, endpoint "Riverside Book Club —
chat with Owen (Scribe demo)", same demo style as Phases 2/3) were
filed through `ScribePipeline.observe` first, so the case bundle and
the telling worked on a real filed record, not a hand-built pool:

1. Nadia: "Meet Thursday at 4 at the Riverside Library?"
2. Owen: "I'll bring the reading list."
3. Nadia: "Would you like to join us for the book club launch?"
4. Owen: "Yes, I'll come along on Saturday."
5. Nadia: "When do we start the new chapter?"
6. Owen: "Let's meet Friday at 6?"
7. Nadia: "See you Friday then, I'll bring the snacks"

### SHERLOCK case bundle

One case, `scribe-685a199d0089`, built from the filed record in
`sherlock-case.json`:

- **7 canonical evidence items**, one per filed observation, each
  carrying the shape Sherlock's own ingestion tests use: source id
  (`id` = the observation's event id), file name (the endpoint),
  case id, uploaded time (`uploadedAt` = the observation's `when`),
  plus source, sender, text, content hash, and `ratter_seq`.
- **7 sources** with exactly `id` / `fileName` / `caseId` /
  `uploadedAt`.
- **Every evidence item traces to a filed observation:** each item's
  `id` is an event id in the RATTER log, each `ratter_seq` is a seq
  in the RATTER log, and each text is a filed `scribe-observation`
  fact in the K-record.
- **6 derived judgments attached**, labelled `derived: true`, each
  reading a filed evidence hash: `appointment`, `commitment`,
  `invitation`, `invitation` (+ `commitment` on the same message —
  "Yes, I'll come along on Saturday." is both an invitation and a
  commitment), `appointment`, `commitment`. The unlabelled message
  (event 5) carries no judgment — no label is invented for it.

### Open questions — known unknowns

3, in evidence order, exactly as the deterministic rules predict:

1. "commitment named, but no time given" — Owen's "I'll bring the
   reading list." (no time named).
2. "message filed with no event label" — Nadia's "When do we start
   the new chapter?" — the genuinely open question in the
   conversation, still unanswered at the end of the case.
3. "appointment named, but no place given" — Owen's "Let's meet
   Friday at 6?" (no place named).

The other two appointments name a place ("at the Riverside
Library") and the other commitments name a time, so no further
questions open. The case says what it does not know.

### WATSON telling

The telling runs over the channel's filed evidence (the 7 recorded
turns) through the vendored Watson SDK's deterministic
`EvidenceAnalyzer` — one supported claim per evidence item, prose
summary built from the claims, confidence from the claim count.

Final telling (over all 7 turns), verbatim:

> "The available evidence supports the claims that meet Thursday at
> 4 at the Riverside Library?, i'll bring the reading list, would you
> like to join us for the book club launch?, yes, I'll come along on
> Saturday, when do we start the new chapter?, let's meet Friday at
> 6?, and see you Friday then, I'll bring the snacks."

- Confidence **0.9** (7 claims — the 3+ band), **7 claims**, all
  `supported`, **7 citations**, every citation resolving inside its
  own run to a claim and to that claim's supporting evidence.

**Determinism, as measured:** two tellings run back to back over
the same filed evidence return the identical summary, the identical
confidence (0.9), the identical claim substance (text / status /
confidence / cited offsets), and the identical citation offsets.
What differs between runs is only the SDK-minted run-scoped ids:
`investigation_id` (`inv_…`, a fresh uuid each run) and the
`clm_…` / `ev_…` ids. The telling's content is deterministic; its
handles are minted fresh per run. That is Watson's own shape, not a
Scribe defect — and it is why the check compares substance, not raw
ids (see "What did not fit" for the first-run failure that found
this).

### Telling filed as derived

**7 tellings filed** into `k-record.jsonl` (one per observation, the
telling growing with the conversation), every one labelled
`judgment`, kind `scribe-watson-telling`, with `reads_fact_hash`
naming the evidence pool it read, `confidence`, `claims`,
`citations`, and `investigation_id`. The last telling's confidence
(0.9) matches the direct run. **No telling is labelled `fact`.**
The K-record's 7 facts are observations only — no telling text was
appended to the K-record as fact, and no lesson text either.

### Chains and read-back

- `verify_all()` green before shutdown: peep 7, RATTER
  `chain ok: 7 entries`, KATIE `7 entries, chain intact`, WATSON
  `watson sdk ok`, SHERLOCK 7 evidence, Curator 20 entries
  (7 facts + 6 derived judgments + 7 tellings).
- Record reads back verbatim, in order: all 7 turns.
- Reboot reloads the same KID, same 7 turns, same case bundle
  (7 evidence), chains still green (KATIE `8 entries, chain
  intact` — the exit-append added one, same designed behaviour as
  Phases 1–3), Curator still 20 entries.
- Temp data dir removed afterwards (`/tmp` is a 512 MB tmpfs).

## How to re-run

```python
# 1. Boot a pipeline on a FRESH temp data dir (never the repo's data/):
from scribe.pipeline import ScribePipeline
from scribe.peep_adapter import ChatEvent
pipe = ScribePipeline("/tmp/phase4/data")

# 2. File fictional events through it:
pipe.observe(ChatEvent(source="demo",
    endpoint="Riverside Book Club — chat with Owen (Scribe demo)",
    sender="Nadia", text="Meet Thursday at 4 at the Riverside Library?",
    when="2026-11-05T15:02:00Z", kind="message",
    observer="extension", when_source="platform"))
# ... (the other 6 events, same shape; see above)

# 3. The case bundle is already built — one case per endpoint:
import json
bundle = json.loads(open("/tmp/phase4/data/sherlock-case.json").read())
case = list(bundle["cases"].values())[0]
len(case["evidence"])        # -> 7
len(case["judgments"])       # -> 6
case["open_questions"]       # -> 3 known unknowns

# 4. The telling, run twice over the filed pool, is deterministic
#    in substance (summary / confidence / claims / citations):
from scribe import watson_adapter
from scribe.pipeline import channel_id_for
pool = pipe.loop.katie.turns(channel_id_for(
    "Riverside Book Club — chat with Owen (Scribe demo)"))
evidence = [{"source": f"Riverside Book Club — chat with Owen (Scribe demo) / {t.author_name}",
             "content": t.content} for t in pool]
watson_adapter.tell(evidence)["summary"]   # -> the telling, quoted above

# 5. The telling is filed as a judgment in k-record.jsonl:
[e for e in pipe.curator.read_all()
 if e["what"].get("kind") == "scribe-watson-telling"]
# -> 7 entries, all label "judgment", never "fact"

# 6. Verify and shut down:
pipe.verify_all()   # peep 7, ratter ok, katie ok, watson ok
pipe.shutdown()     # exit-append
```

Or run the throwaway script that does all of the above and asserts
every number: `python3 /tmp/phase4_investigation_check.py`
(the script was not committed; the procedure above is the durable
record).

## What did not fit / follow-ups

- **SHERLOCK itself did not run here — the case bundle only.**
  SHERLOCK's running system is a Firebase web app and does not run
  headless inside Scribe. What this phase proves is the thing
  SHERLOCK ingests: the case bundle builds from the filed record,
  every item tracing to a filed observation, with derived judgments
  and known unknowns attached. The investigating itself happens in
  SHERLOCK when the case is taken there. Do not overclaim this as a
  live SHERLOCK run.
- **One check failed on the first run, and it was my check, not
  the engine.** I compared the two tellings' raw `claims` and
  `citations` dicts for equality; they differ, because Watson's SDK
  mints fresh random ids per investigation (`inv_…`, `clm_…`,
  `ev_…`). The substance — summary, confidence, claim texts,
  statuses, confidences, cited offsets — is identical across runs,
  and every citation resolves inside its own run. The check was
  corrected to compare substance plus in-run id integrity, and
  re-ran 39/39. Anyone re-running determinism should expect fresh
  ids per run, not identical ones.
- **WATSON's model-backed `LlmAnalyzer` stays a socket.** The
  telling here is the deterministic `EvidenceAnalyzer` only. No
  provider was wired, no model, no key — same standing as ELLE's
  CognitiveProvider socket.
- **The telling repeats the evidence verbatim.** Watson's
  deterministic summary is the claims joined into a sentence — it
  restates what was said, it does not interpret it. That is the
  honest shape of a deterministic telling: evidence first, no
  inference beyond one claim per item. Any richer telling would
  need the model-backed analyzer, which is out of scope until
  Darren picks a provider.
- **No live observation, no model.** All 7 events are fictional
  demo content. Live observation stays gated on Darren's
  acknowledgment (ASSEMBLY-PLAN.md Phase 2 gate).
- **No defect found, no code changed in this phase.** The only
  commit is this note.
