# SHERLOCK

**Stop guessing what happened. Rebuild it from the evidence.**

SHERLOCK is built for the mess that happens when important work gets spread across chats, files, documents, code, attachments, and long project timelines.

Instead of relying on memory, SHERLOCK ingests the history of the work, builds persistent deterministic state over it, and shows what the available evidence actually supports.

## The problem

Real projects leave trails everywhere.

A key decision might be buried in a chat from three months ago.

A file might prove when something changed.

An attachment might explain why a decision was made.

A code change might contradict what everyone remembers.

When the project gets big enough, nobody has the full picture in their head anymore.

SHERLOCK is designed to rebuild that picture.

## What SHERLOCK does

You bring in project history.

SHERLOCK works to:

- ingest files, chat exports, documents, and archives into canonical evidence
- populate deterministic cognition: nouns, events, relationships, known unknowns, contradictions, targets, commitments
- compress populated history into persistent temporal summaries (DAY → WEEK → MONTH → YEAR)
- investigate from the highest relevant summary, descending to events and evidence only when needed
- trigger existing agents from epistemic state — an unresolved unknown becomes a real investigative task
- check evidence integrity and preserve provenance
- separate what is supported from what is only assumed
- answer questions with sources you can inspect
- keep every WATSON report run as an immutable part of history

The goal is not to sound confident.

The goal is to show the work behind the answer.

## Why it is different

Most AI tools are designed to answer your question as quickly as possible.

SHERLOCK is designed to be careful about whether the answer is actually supported.

That means evidence comes first.

If the available material is weak or incomplete, SHERLOCK should say so instead of filling the gaps with a good-sounding story.

If a fact is not in a summary, SHERLOCK does not conclude the evidence lacks it — it descends or searches the evidence.

## Who it is for

SHERLOCK is useful anywhere a team needs to understand a complicated history after the fact.

That can include:

- AI-assisted development
- investigations
- project handoffs
- audits
- disputes about what was decided
- long-running research
- any work where the timeline and source material matter

## ERIE and Chronos underneath it

SHERLOCK is the application.

**ERIE — Epistemic Reasoning & Investigation Engine** — is the epistemic/cognitive architecture being prototyped inside SHERLOCK. ERIE manages evidence-backed epistemic state and purposeful investigation: what is known, unknown, conflicted, or incomplete, and what to investigate next.

**Chronos** is the persistent historical/cognitive memory architecture being prototyped inside SHERLOCK: deterministic population of cognitive state, then temporal compression into a DAY → WEEK → MONTH → YEAR summary hierarchy.

SHERLOCK adds the investigation experience on top. The prototypes inside it demonstrate the architectures — they are not the permanent implementations.

## The Nerd Section

The deeper system is built around evidence integrity, provenance, chronology, deterministic epistemic state, temporal summaries, summary-first investigation, investigation agents, synthesis, and grounded reporting.

The repository includes technical documentation for people working on the system, organized under `docs/`:

- [Documentation index](docs/README.md)
  - [Architecture](docs/architecture/) — system architecture, contracts, data model, identity
  - [Lifecycle](docs/lifecycle/) — ingestion, Chronos, and investigation lifecycles
  - [Investigation](docs/investigation/) — workspace and artifact recovery
  - [Development / Operations](docs/development/) — frontend rules, standards, milestones, payments, security
  - [Verification](docs/) — deployment gates, certification, and replay certification
  - [WATSON source](watson/README.md) — WATSON investigative report generation engine (review copy)

## Development and deployment

Before deploying, use the repository's verification gates:

```bash
npm run verify:fast
npm run verify:full
npm run verify:demo
npm run test:golden
```

Firebase deployment is documented in the repository and should use deploy-safe configuration rather than machine-local secrets.

## The ARCHETRON Ecosystem

SHERLOCK is one part of ARCHETRON, a larger platform for making autonomous intelligence easier to observe, govern, understand, and trust.

- **ERIE** provides the evidence and knowledge foundation behind SHERLOCK.
- **PEEP** observes real execution as it happens.
- **ARCHERAT** watches telemetry and operational behavior.
- **ARCHE** decides where cognitive attention should go next.
- **GATEHOUSE** handles authority and governance boundaries.
- **CTRL TOWER** gives people an operator view of the system.
- **ARCHESTRATOR** manages software engineering work.
- **ARCHEMADA** is the user-facing software engineering application.
- **NIRMATA** creates personas for ARCHE.
- **DEVSnitcher** captures browser debugging evidence locally.

Each piece has a separate job. Together, they form **ARCHETRON**.
