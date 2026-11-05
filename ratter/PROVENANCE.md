# RATTER — Provenance

This directory is a **verbatim vendored copy** of the real RATTER from
CenturionOversight. No file in it has been edited for Scribe; the only
addition is this file.

- **Source repo:** https://github.com/CenturionOversight/ratter (private)
- **Branch:** `main`
- **Commit SHA:** `88329d055db6d7da58d3fddefe4487a0a2bdfa03`
- **Commit date:** 2026-08-26 (pushed Aug 27, 2026)
- **Commit subject:** "Restore RATTER product name in documentation"
- **Date copied into Scribe:** 2026-11-05
- **Copied from:** `~/workspace/co-inspect/ratter` (a clone of the above)
- **Excluded:** `.git` only. Everything else — code, docs, configs,
  lockfiles, `scripts/`, `src/` — is present exactly as in the source.

## What this is

RATTER is a TypeScript/React + Vite + Express telemetry server ("RATTER
tells on the runtimes he watches. Its like a xray into the machine.").
~10,800 lines of TS/TSX/JS/CSS/HTML. It ingests telemetry envelopes
from observed runtimes, validates them, hash-chains them
(`payload_hash` / `previous_chain_hash` / `chain_hash`), verifies
signatures and sequences, and shows the record in a dashboard
(events, sessions, audit trail, causal graph, approvals, alerts,
evaluations, live stream, simulator).

Two envelope shapes coexist in the source; Scribe's adapter uses the
v1.0.0 shape from `docs/event-contract.md` (see
`scribe/ratter_adapter.py` for the boundary):

- **v1.0.0 envelope** (`src/types.ts` `TelemetryEvent`,
  `src/server/store.ts` `ingestEvent`,
  `src/server/runtimeRegistry.ts` `computePayloadHash` /
  `computeChainHash`): nested shape with
  `integrity: {payload_hash, previous_chain_hash, chain_hash, ...}`.
  Chain: `chain_hash = SHA256(prev_chain_hash | payload_hash |
  sequence_number)`.
- **Flat telemetry envelope** (`src/types.ts` `TelemetryEnvelope`,
  `src/server/telemetry/{routes,validate,verify,idempotency}.ts`):
  a second ingest path built for SHERLOCK, with a closed event-type
  whitelist and prohibited payload fields. It is **not** what Scribe
  uses — a chat observation's `text` field is prohibited there and
  its event types are not whitelisted.

## Notes for Scribe

- RATTER's own stores are **in-memory** (`TelemetryStore`,
  `RatterStore`); the server keeps no durable log. Scribe's durable
  record is the JSONL file of v1.0.0 envelopes that
  `scribe/ratter_adapter.py` writes — the file, not the server, is
  what survives a restart.
- RATTER's own test suite is `src/__tests__/telemetry/*.test.ts`
  (`vitest run`, see `package.json`).
- `node_modules/` (created by running the test suite) is a build
  artifact, not part of the vendored source, and is gitignored.
