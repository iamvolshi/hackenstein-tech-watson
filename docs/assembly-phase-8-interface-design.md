# Phase 8 — One interface — design

**Date:** 2026-11-06. **Branch:** `assembly-phase-8`. **Status: DESIGN ONLY.**
**Plan:** `ASSEMBLY-PLAN.md` v1.1, main `3577966`. **No code in this phase.
No build. No merge to main.**

This is a written design, not a working interface. Nothing here is built,
live, or green. A build only starts when Darren orders it, phase by phase,
the same way Phases 1–7 did.

## Where this design starts from

Phases 1–7 are green on main (`021ca73`, Phase 7 suite 103 passed,
0 failed). What is already proven, in plain words:

- **Phase 1 — Floor:** boot births or reloads one KID, TEMPE stamps every
  turn, the K-record chain verifies, tamper fails closed.
- **Phase 2 — Senses:** PEEP sees, RATTER records, Curator files — 12
  fictional events end to end, redaction before the bridge.
- **Phase 3 — Retrieval + learning:** real ERIE answers with bound
  evidence, or says cannot-answer instead of guessing; ELLE derives
  lessons filed as derived, gossip stays gray.
- **Phase 4 — Investigation:** Sherlock case bundle builds from the filed
  record; Watson tells it, deterministically, filed as judgment, never fact.
- **Phase 5 — Director:** ARCHEE's boot is the one boot. It boots KATIE,
  ELLE, and ERIE; TEMPE rides along because KATIE's birth takes its tick.
  One boot path, never two.
- **Phase 6 — Hands:** ROSIE queue round-trip proven, approval policy
  default ask, one command through, result verified.
- **Phase 7 — Filer + first live cut:** PEEP looks into the browser —
  what is typed into the boxes, and the reply coming back on the event
  bus. Day filing: chapter summaries + day summary, deterministic,
  idempotent, filed as derived.

What is still open from Phase 7, carried into this design as facts, not
as things this design fixes: no literal Chrome run has happened in
Darren's own browser yet (the extension was proven under a DOM stub and
over HTTP, not in a live Chrome session), and `close_day()` is a
pipeline method only — there is no one-line command for it yet.

## What already exists, as interface surfaces today

These are the pieces the one interface has to replace or gather up.
Described only, not changed:

- **`demo/chat.html`** — a fictional demo chat page (Mara / Theo,
  "Harbour Café"). A composer box to type in, a message list, replies
  fetched from `replies.json`. It is a demo, not the interface.
- **`extension/popup/`** — the Scribe Observer popup. Shows whether the
  bridge is up, a Start observing / pause toggle, a SNITCH button to
  capture this chat now, a Stop button, and a per-host on/off switch
  for where PEEP may look. Observing is read-only: the extension never
  clicks, types, sends, or changes the page.
- **`scribe/run_bridge.py`** — starts the whole loop on loopback only
  (`127.0.0.1:8765`, nothing on the network, nothing sent anywhere),
  prints the KID and the data dir, serves the bridge. Started today
  from a terminal, not from an interface.
- **`scribe/pipeline.py`** — the loop itself: one observed event goes
  PEEP → RATTER → engines (TEMPE stamp, ERIE retrieval, KATIE
  registration, ELLE deriving) → Sherlock case bundle → Watson telling
  → Curator filing. Plus `close_day()` and `verify_all()`, both
  callable from Python only today.

So today Darren has three separate places: a terminal to start the
bridge, a browser popup to start observing, and a demo page to type
in. The one interface is meant to be one place instead of three.

## What the one interface is for

Darren sits down and talks. The whole machine answers through that
one place.

One conversation, one screen. He types or speaks one thing in, and
the answer that comes back is the whole machine's answer — not one
engine's answer, and not a different window per engine. He does not
open a terminal, start a service, open a popup, and then open a demo
page. The interface starts the loop, shows the conversation, shows
the record underneath, and shows the hands — all in the same place.

It is the PC layer of the cognitive OS, in the shape Darren set on
Nov 4: for the PC, just a layer. It is not the embodied boot OS, and
it is not the N-10T Rust project. Scribe is the Python assembly;
N-10T / "entity" is a separate Rust project in a separate repo, and
this interface is for the Scribe assembly only. Rust versions swap
in later as a module swap, not a redesign.

## What it shows

In plain words, one screen with five things visible:

1. **The conversation.** The main pane. Darren talks, the machine
   replies. Every reply in this pane is a turn that has already been
   filed in the K-record — the conversation is the record being
   written, not a chat that gets filed later.
2. **The K-record, one click away.** Underneath every answer, a way to
   see what was believed, when, and why. Not a second app, not a
   dump of files: one click from an answer to the entries behind it
   — the TEMPE day and tick, the KID, the source event, the RATTER
   sequence. Facts are labelled facts. Derived things are labelled
   derived. A Watson telling is labelled a judgment, never a fact.
3. **Curator, filing forward.** Curator's chapters and day summaries,
   as they are filed, readable in the same screen. Today is filing
   as it happens, chapter by chapter; the day closes into a day
   summary. The interface shows today's chapters and lets Darren
   open an earlier day the same way. It never rewrites a chapter
   after filing.
4. **Sherlock, digging backward, told by Watson.** A separate place
   on the same screen for investigations. Sherlock takes a simple
   query and makes it exhaustive — he assembles the bounds the
   retrieval has to cohere to, goes back through ERIE, and takes
   the time a deep investigation takes. An enterprise problem going
   back 15–20 years through data is not a chat turn, and the
   interface must show that honestly: that an investigation is
   running, what bounds it is working inside, and that it is not
   finished yet. When Sherlock finds the story, he delivers it to
   Watson, and Watson turns that verified information into
   human-readable prose. The machine gets Sherlock alone, clinical.
   The human gets Sherlock → Watson. The interface shows both the
   clinical bundle and the telling, and keeps them visibly separate.
5. **ROSIE hands, with approval visible before anything moves.**
   Nothing the machine does out in the world happens silently.
   Before a hand moves, the interface shows exactly what is about
   to be done, and waits. Approval is a visible step, default ask.
   After it runs, the result is shown, verified, and filed.

What it does not need to show as a separate thing: PEEP and RATTER.
They are the bridge between ARCHE and the browser, working in the
background. The interface shows their health — bridge up or down,
observing on or off, where PEEP may look — and it shows their
provenance on every filed fact (capture: typed, bus, or dom), but it
does not give PEEP or RATTER their own conversation pane. They see
and record; they do not talk.

## The seams between pieces in the interface

Different jobs, different engines. The interface is one screen, not
one merged thing. Each seam is a visible boundary, not a hidden one:

- **Conversation ↔ record.** A reply and its K-record entries are
  linked, but they are not the same object. The reply is what was
  said; the record is what was believed, when, and why. Clicking
  through must never edit either one.
- **Curator ↔ Sherlock.** Curator files forward, in real time, as it
  happens. Sherlock digs backward, after the fact, through ERIE.
  They are a pair with a seam, not a merge. Curator's chapters are
  not Sherlock's case bundles, and a Sherlock finding never rewrites
  a Curator chapter. A finding can be filed as a new, derived entry;
  it cannot go back and change a filed fact.
- **Sherlock ↔ ERIE.** Sherlock consumes ERIE through stable
  interfaces. He does not own retrieval; ERIE does. In the
  interface, a Sherlock investigation shows its ERIE evidence with
  its chain of custody — every item with provenance, or it is not
  shown as evidence.
- **Sherlock ↔ Watson.** Sherlock's clinical bundle is the source of
  truth underneath the prose. Watson translates, never invents. The
  interface shows the telling with its claims and citations, and
  the bundle underneath it, so Darren can always check the prose
  against the bundle.
- **ARCHE ↔ everything.** ARCHE directs. The interface talks through
  ARCHEE's one boot: KATIE, ELLE, ERIE, and TEMPE up under it. The
  interface never boots a second loop, never bypasses ARCHE to call
  an engine directly, and never presents an engine's output as if
  it came from ARCHE.
- **Interface ↔ browser.** PEEP looks into the browser: what is typed
  into the boxes, and the reply coming back on the event bus. The
  interface shows observing on/off and per-host switches, carried
  over from the popup. It never scrapes, never copies automatically
  from a server. The record it shows is Darren's own data, on his
  own machine, passing through his own browser.
- **Interface ↔ hands.** The ROSIE queue is the only way a hand
  moves. The interface shows a pending command, waits for approval,
  then shows the done result. It never runs a command inline, never
  hides a command's exact text, and never treats a result as verified
  until the queue says done and the result is checked.

## What it never does

- Never merges engines. One screen, separate engines, visible seams.
- Never rewrites the record. The K-record is append-only. A correction
  is a new entry citing the old one; the old entry stays.
- Never presents derived as fact. Derived is labelled derived. A
  Watson telling is labelled a judgment. A lesson is labelled a
  lesson. Gossip stays gray until a judge or Darren says otherwise.
- Never guesses where ERIE says cannot-answer. Cannot-answer is a
  first-class answer, shown as such, not papered over with a smooth
  reply. Evidence first, generation last.
- Never scrapes. Observation is PEEP looking into the browser, on
  Darren's own machine. No automated copying from servers.
- Never moves a hand without approval. Default ask. No silent runs,
  no pre-approved shortcuts smuggled into the interface.
- Never puts a secret in the record. Redaction happens before the
  bridge, and the interface never shows a redacted secret back.
- Never claims a Rust engine is running here. This is the Python
  assembly. Rust versions swap in later as a module swap.
- Never invents a decision Darren has not made. Where this design
  needs his ruling, it stops and lists it as an open decision.

## Open decisions for Darren

Listed as questions. Not answered here. A build must not start past
any of these without his ruling:

1. Where does the interface live — a local page in the browser, a
   desktop window, or something else? And does it replace
   `demo/chat.html`, sit beside it, or retire the demo page?
2. One conversation at a time, or more than one chat / channel at
   once? If more than one, how does Darren switch, and does each
   channel keep its own record view?
3. Who is the voice in the reply — an ARCHE cartridge persona, or a
   neutral Scribe voice? Does the interface show which cartridge is
   running?
4. How does Darren start and stop observing from the interface — does
   the popup stay, does observing move into the interface, or do both
   stay and stay in step?
5. Sherlock investigations: on demand only, or can one run in the
   background while Darren keeps talking? How is progress shown on a
   long dig, and what does Darren see while it is still running?
6. ROSIE approval: what exactly must the approval show before Darren
   says yes — the exact command, the working directory, the timeout,
   anything else? And who can approve — Darren only?
7. Model providers for ELLE's CognitiveProvider and WATSON's
   LlmAnalyzer are sockets today, with no provider picked. Does the
   interface need a provider choice before it can be built, or do
   the sockets stay sockets in the first build?
8. Sherlock's KID seam is still open: Sherlock uses ERIE evidence
   ids, not KIDs. Does the rebind to the K-record have to happen
   before the Phase 8 build, or can the first build show Sherlock
   evidence with ERIE ids and rebind later?
9. The literal Chrome run in Darren's own browser is still pending
   from Phase 7. Is that run a gate for the Phase 8 build, or does
   the build go ahead and the Chrome run happen alongside it?
10. `close_day()` has no CLI yet. Should closing the day be a button
    in the interface, a command, or both?
11. Does the interface need to show more than today — earlier days,
    search across days, or a whole life file — or is today plus one
    click into the record enough for the first build?

## What a build would need to prove, as gates

These are the gates a Phase 8 build would have to pass before it
counts as green. They are design gates, not results — none of them
is proven by this document:

1. **One place, end to end.** Darren starts the loop from the
   interface, talks, and gets an answer through the interface — no
   terminal, no separate popup, no demo page needed for the same
   turn. Measured on a fresh data dir, fictional content only.
2. **Record one click away, and true.** Every answer shown links to
   the K-record entries behind it, and those entries verify:
   K-record chain intact, RATTER chain intact, TEMPE stamps present.
   `verify_all()` green before and after.
3. **Derived stays labelled.** Every derived entry, Watson telling,
   ELLE lesson, and chapter/day summary shown in the interface
   carries its derived / judgment label, and none is presented as
   a fact. A check that reads the interface's own data must find
   no unlabelled derived item.
4. **Cannot-answer is shown, not hidden.** A question ERIE cannot
   answer from the record is shown as cannot-answer in the
   interface, with the bounds that were searched, not replaced by a
   guessed reply.
5. **Curator forward, Sherlock backward, visibly separate.** A day's
   chapters and a Sherlock case bundle are shown as different
   things, from different directions, with different labels. No
   Sherlock finding rewrites a Curator chapter in the check.
6. **Sherlock takes time, honestly.** A long investigation shows as
   running, with its bounds visible, and does not return a finished
   story before it is finished. The telling, when it arrives, shows
   its claims with citations to the clinical bundle.
7. **Hands only with approval.** No command runs without a visible
   approval step in the interface, default ask. One command through
   the queue, result verified, approval shown working — the Phase 6
   shape, through the interface.
8. **No secrets, no scraping.** Redaction holds on a fake token end
   to end; the secret string appears in no filed file. Observation
   stays PEEP-looking-into-the-browser (typed / bus / dom capture),
   with per-host switches respected.
9. **Modular, still.** No engine merged, no vendored tree edited,
   no god file created, adapters at every boundary. The Scribe
   suite green at the end, with the new interface code covered by
   tests, not by hand-waving.
10. **Darren's gates stop the build.** If any open decision above is
    still unruled when the build reaches it, the build stops and
    reports — it never decides for him, and never pushes past a gate.

## What this design does not claim

- No interface is built, running, or live. This document is the
  design. A build is a separate order.
- No numbers here are new measurements. The counts quoted for
  Phases 1–7 (suite 103 passed at Phase 7, 13/13, 28/28, 15/15,
  39/39, 45/45, 44/44, 41/41 in the phase checks) are the phase
  coordinators' recorded results, repeated here as history, not
  re-measured in this phase.
- No N-10T / Rust work is planned here. No KT neuron, no KTN-LLM,
  no trifecta-loop or monitoring-layer mechanism is in this design.
  Those are dark / stealth.
