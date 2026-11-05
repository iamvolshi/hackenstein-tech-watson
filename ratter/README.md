# RATTER

**RATTER watches the system while it is running and keeps the receipts.**

## The problem

AI systems can do a lot of work very quickly.

That creates a simple problem: if something goes wrong, how do you know what actually happened?

Logs are often scattered. Important events are hard to connect. A system may report that everything is fine even when the record tells a different story.

RATTER is built to make that activity visible.

## What RATTER does

RATTER receives telemetry from running systems and gives operators a way to inspect that activity over time.

It can help show:

- what events happened
- when they happened
- which session they belonged to
- whether the event chain is intact
- whether expected events are missing
- how one run differs from another
- what administrative actions were requested
- what evidence can be exported and checked later

## Why it matters

You should not have to trust a running AI system just because it says it behaved correctly.

RATTER keeps an outside record.

It treats the runtime like a black box: watch what it reports, preserve the record, and verify what can actually be verified from the outside.

It does not pretend telemetry reveals hidden thoughts or private reasoning.

## What it does not do

RATTER does not own the runtime it watches.

It does not reproduce the runtime's private logic.

It does not turn telemetry into proof of hidden reasoning.

And an administrative request is still a request. The runtime remains responsible for carrying out the action.

## Current capabilities

The current implementation includes work around:

- live telemetry streams
- session timelines
- public state tracking
- tamper-evident event chains
- signature and integrity checks
- sequence-gap detection
- run comparison
- administrative command records
- approval flows
- evidence export
- a built-in simulator for testing healthy and broken event streams

## Getting started

```bash
npm install
npm run dev
npm run build
npm start
```

## The Nerd Section

RATTER preserves append-only operational evidence and can verify cryptographic relationships between events.

The deeper implementation includes payload hashes, chain hashes, signature checks, explicit event relationships, session comparison, and export packages that can be verified outside the application.

The important boundary is simple:

> RATTER can prove things about the telemetry it received. It cannot prove hidden reasoning that was never exposed.

## The ARCHETRON Ecosystem

RATTER is one part of ARCHETRON, a larger platform for making autonomous intelligence easier to observe, govern, understand, and trust.

- **PEEP** observes execution sources and publishes normalized operational events.
- **RATTER** turns those events into telemetry, timelines, integrity checks, and an operational record.
- **GATEHOUSE** handles authority and governance boundaries.
- **CTRL TOWER** gives people an operator view of the wider ecosystem.
- **ERIE** transforms disconnected data into structured evidence with context, relationships, and provenance.
- **ARCHE** decides where cognitive attention should go next.
- **ARCHESTRATOR** manages software engineering work.
- **ARCHEMADA** is the user-facing software engineering application.
- **SHERLOCK** reconstructs evidence from project history.
- **NIRMATA** creates personas for ARCHE.
- **DEVSnitcher** captures browser debugging evidence locally.

Each piece has a separate job. Together, they form **ARCHETRON**.
