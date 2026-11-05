# WATSON — SHERLOCK Investigative Report Generation (Review Copy)

**WATSON** is the investigative report-generation component of SHERLOCK. It implements the **Native SHERLOCK–Watson Protocol** (v1.1): a certified, deterministic investigation engine and SDK for building evidence-based reasoning systems — investigations are created, evidence is submitted, conclusions are reached, and results are replayed.

## What this directory is

This directory is a **review copy** of the canonical WATSON source, included in the SHERLOCK submission repository so hackathon reviewers can inspect the WATSON implementation from the single submitted repository.

- The files in this directory are a **copy** of the canonical WATSON source — they are not the deployed runtime.
- SHERLOCK's deployed runtime has **NOT** been migrated to this directory and does not execute from it.
- The copy is intentionally inert: it is not part of Firebase Functions deployment, frontend bundling, package discovery, test discovery, or build pipelines.

## Canonical source

| Field | Value |
| --- | --- |
| Canonical repository | ARCHETRON monorepo (`@archetron/root`), which hosts the Watson engine, SDK, protocol, evidence engine, MCP, and MVP |
| Canonical path | `D:\Watson` (local canonical checkout) |
| Branch | `master` |
| Copied revision | `b2f41074ddcb512b8d11901fe352b2167540f56b` |
| Primary package | `@archetron/watson-sdk` (certified client library) |
| Protocol package | `@archetron/watson-protocol` (Native SHERLOCK–Watson Protocol v1.1) |

## Purpose

WATSON produces evidence-grounded investigative reports from the reconstructed case record. It is part of the SHERLOCK system — it is not a separate submitted product.

## Relationship to SHERLOCK

- **ERIE** establishes epistemic state (what is known, unknown, conflicted, incomplete).
- **Chronos** establishes temporal structure (deterministic chronology and temporal summaries).
- **Gemini** performs bounded reasoning and synthesis (model calls are recorded and scoped).
- **WATSON** produces the investigative report from the case record via the Native SHERLOCK–Watson Protocol.

WATSON does not replace ERIE, and Gemini does not establish canonical evidence state. SHERLOCK's own `functions/watsonWorker.js` — the in-repository forensic worker that builds chronological sequences, detects temporal gaps, merges evidence groups, and cross-references Wiggins (structure) and Lestrade (integrity) findings — pairs with this protocol and engine.

## Secret note

The copied revision contains no credentials, API keys, service-account material, or private infrastructure identifiers. Its own `.gitignore` is preserved.