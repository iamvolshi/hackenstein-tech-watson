# Scribe Assembly Plan — v1.1

**Ordered by Darren, 2026-11-05. Revised 2026-11-06, in the "Plan a serious project" thread.**
**Status: Phases 1–7 green on main (`021ca73`). Phase 8 design initiated 2026-11-06.**
**Rule above all: keep it all modular.**

## Revision v1.1 — what changed, and what this plan is NOT

- **Scribe is the Python assembly.** We are in Scribe, assembling all of Darren's
  working Python engines. That is this project, in this thread, in this folder.
- **N-10T / "entity" is NOT this project.** N-10T is a separate project, a
  separate repo (`iamvolshi/n-10t`), where the Rust machinery is being built —
  TEMPE first, then KATIE, ERIE, and the rest, one by one. Side chats about
  N-10T / entity are side chats; they do not move Scribe's plan, and Scribe
  does not wait on Rust. The Python engines are used now, while Rust is
  built out; Rust versions swap in later as a module swap, not a redesign.
- **Goal, in Darren's words, plainly (Nov 4–6):** assemble all of the things
  built over the last nine months and snap them together — not just the
  engines, but the apps too: Sherlock, Watson, Curator, TEMPE, PEEP, RATR,
  everything. The shape is a cognitive OS: for the PC, just a layer;
  eventually, a full boot OS for embodied (actual androids, not Android
  phones). Product name on the box is N-10T, spoken "entity" — that name
  belongs to the N-10T project, not to Scribe.
- **Different jobs, different engines (Darren, Nov 6).** Nothing blurred,
  nothing merged. Each piece stays its own module, integrated through
  ports/seams. Curator files forward, Sherlock digs backward — a pair with
  a seam, not a merge.
- **Curator (Darren, Nov 6):** the real-time cataloger, curating as it
  happens, chapter by chapter.
- **Sherlock (Darren, Nov 6):** the deep researcher, after the fact. He
  assembles the bounds by which retrieval needs to cohere to comply — he
  takes a simple query and makes it exhaustive. An enterprise problem
  going back 15–20 years through data takes time to assemble the correct
  story. He consumes ERIE to do it. Once he finds that story he delivers
  it to Watson.
- **Watson (Darren, Oct 26 + Nov 6):** takes Sherlock's verified
  information and creates human-readable prose from it. Machine gets
  Sherlock alone, clinical. Human gets Sherlock → Watson.
- **PEEP + RATR (Darren, Nov 4):** the bridge between ARCHE and the
  browser. PEEP sees what's going on in a chat with a model like Muse
  or GPT; RATR keeps the independent record. PEEP looks into the
  browser — what is typed into the boxes lives in the browser, and the
  reply comes back on the event bus — not scraping, not automated
  copying from servers.
- **Sherlock KID seam, still open:** Sherlock currently uses ERIE
  evidence ids, not KIDs — it needs a rebind to the K-record before it
  plugs cleanly into the KATIE machine. Curator already reads the
  K-record directly. Do not invent this as done.
- No KT neuron mechanism, no KTN-LLM, no trifecta-loop / monitoring-layer
  mechanism is in this plan. Those are dark / stealth (Oct 24 order).

## Goal

Assemble the family in Scribe into one working machine: one local environment
where a chat is seen, independently recorded, investigated, told, and filed —
with time and the K-record underneath, ARCHE directing, and hands that only
move with approval. Modular throughout: every piece stays its own thing,
adapters between them, nothing blurred into one thing.

## Ground rules (standing)

1. **Modular, always.** No merging engines. Adapters at every boundary.
   Nothing blurred.
2. **The K-record is the single source of truth.** Append-only. Never
   rewritten. Derived is labelled derived, facts are labelled facts.
3. **No secrets in the record.** Redaction happens before the bridge.
4. **RATTER's log stands over the model's account.** If they disagree,
   the log wins.
5. **ERIE:** evidence first, generation last; cannot-answer over guessing.
   **ELLE:** gossip stays gray until a judge or Darren says otherwise.
6. **No god files (~500 lines).** One concept per module.
7. **Vendored code is never edited.** Provenance for every tree.
8. **Tests green at the end of every phase.** The Scribe suite is the gate.
9. **Darren's decisions only.** The process stops at a decision gate and
   reports — it never decides for him, and never pushes past a gate.

## Phases

### Phase 0 — Plan (this file)

Write the plan, commit it to main. Done when it is on main.

### Phase 1 — Floor: TEMPE + KATIE

Verify the floor already in `scribe/engines/`: boot births or reloads the
kernel KID, the K-record chain verifies, TEMPE stamps every event, the
record reads back.

Exit: loop boot green, plus a short written floor check of what was proven.
Note: the Rust versions swap in later as a module swap, not a redesign.

### Phase 2 — Senses: PEEP + RATTER + DEVSnitcher

Re-prove the loop end to end on the demo page (proven before — prove it
again on main): observed events → PEEP store → RATTER JSONL chain
verified → Curator-format file.

Exit: 10+ observed events filed end to end, chain verified.

**Gate struck 2026-11-05 — Darren's correction:** the observation is
PEEP looking into the browser, not scraping. What is typed into the
boxes lives in the browser, and the reply comes back on the event bus
— grab what we need from those places. His own computer, his own
browser, his own data passing through. The old LinkedIn / WhatsApp
acknowledgment gate was the wrong framing and is struck.

### Phase 3 — Retrieval + learning: real ERIE + ELLE

Verify the loop actually drives the real engines vendored in v0.4:
a question goes to ERIE and comes back as a readiness packet or an
explicit cannot-answer (exercise the cannot-answer path, not just the
happy path); ELLE derives a lesson and files it as derived, gossip
staying gray.

Exit: one question answered-or-cannot-answered on the record; one ELLE
lesson filed as derived.

### Phase 4 — Investigation: SHERLOCK + WATSON

A case bundle builds from the filed record; WATSON's telling runs
deterministically and files into Curator as derived.

Exit: one full case — observation → bundle → telling → filed.

### Phase 5 — Director: ARCHEE

**Gate resolved 2026-11-05 — Darren's ruling:** ARCHEE's boot is the
one boot. The Archie engine boots up KATIE, ELLE, and ERIE — those
engines weren't around when he built Archie; Archie was the first
build. TEMPE rides along because KATIE's birth takes its tick.
One boot path, through ARCHEE. The vendored `archee/` tree is never
edited — the wiring lives in Scribe glue (`scribe/archee_adapter.py`
and friends). The loop's boot (`scribe/arche_boot.py`) is retired or
becomes a thin delegate to ARCHEE's boot — one path, never two.

Then wire the loop's engine context into ARCHEE's request assembly.

Exit: a session boots on a cartridge and runs a turn through ARCHEE
with the loop's context — KATIE, ELLE, ERIE, and TEMPE all up under
ARCHEE's boot.

### Phase 6 — Hands: ROSIE

Queue protocol live (already exercised in tests); runtime tools behind
the approval policy, default ask. A command issued through the queue
comes back through done/, approved and verified.

Exit: one command through the queue, result verified, approval policy
shown working. The agent path (strands / litellm / AWS) is deferred —
out of scope until those dependencies exist here.

### Phase 7 — Filer + first live cut

Curator filing end to end from a real observed chat, observed the
right way: PEEP looking into the browser — what is typed into the
boxes, and the reply coming back on the event bus. No scraping,
no automated copying from their servers.

Exit: a day's chats filed as a K-record — chapters and summaries,
nothing entered manually.

### Phase 8 — One interface

The single place Darren sits down and talks to the whole machine.
Design only, no build, until Darren orders it. Phases 1–7 are green
(main `021ca73`, Phase 7 suite 103 passed, 0 failed), so Phase 8
design is now initiated (2026-11-06, Darren: "revise it and then
initiate" — Scribe, not N-10T).

Design scope, Phase 8:
- One place, one conversation: Darren talks, the whole machine answers
  through that one place. No separate terminals / services to run.
- It shows the record, not just the reply: the K-record underneath,
  what was believed, when, and why, one click away.
- Curator's chapters / day summaries are filed forward and readable
  here; Sherlock's investigations are dug backward, through ERIE, and
  told here by Watson — different jobs, different engines, same screen.
- Hands (ROSIE) only move with approval, and the approval is visible
  here before anything moves.
- Design only: a written design doc on a branch, `docs/assembly-phase-8-interface-design.md`,
  with what the interface does, what it never does, and the decision
  gates for a build. No code, no build, no push to main, until Darren
  orders the build.

## What is NOT in scope

- Scraping LinkedIn / WhatsApp from their servers (never — observation
  is PEEP in the browser, on Darren's own machine).
- Model providers for ELLE's CognitiveProvider / WATSON's LlmAnalyzer
  (sockets stay sockets until Darren picks one).
- The ROSIE agent path (strands / litellm / AWS).
- The ARCHEE CHIMERA web app (does not run here).
- Merging the two ARCHE boots (Darren's decision).
- Any change to the frozen Curator copy or to any source repo.

## Done means

Every phase exits green on the Scribe suite, with a short written note
of what was proven and what did not fit. The process stops at a decision
gate and waits — it never pushes past one.
