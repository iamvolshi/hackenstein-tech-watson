# Scribe Assembly Plan — v1.0

**Ordered by Darren, 2026-11-05. Status: in progress.**
**Rule above all: keep it all modular.**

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

**Gate:** the first real cut on Darren's own chats needs his observation
acknowledgment for LinkedIn / WhatsApp. STOP and ask. That is his account
at risk, not a step to take for him.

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

Curator filing end to end from a real observed chat. Needs the Phase 2
gate first.

Exit: a day's chats filed as a K-record — chapters and summaries,
nothing entered manually.

### Phase 8 — One interface

The single place Darren sits down and talks to the whole machine.
Design only, no build, until Darren orders it. Out of scope until
Phases 1–7 are green.

## What is NOT in scope

- Live LinkedIn / WhatsApp observation (gated — Darren's acknowledgment).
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
