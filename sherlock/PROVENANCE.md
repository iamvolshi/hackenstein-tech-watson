# SHERLOCK — provenance

This directory is a **verbatim vendored copy** of the real SHERLOCK from
CenturionOversight — not a rewrite, not a reimplementation.

- **Source repo:** https://github.com/CenturionOversight/sherlock (private)
- **Branch:** `main`
- **Commit copied:** `365ed23dfd7e4cc6d7cf8493cadcc47d75730483`
  ("Allow log files selected by upload modal", 2026-08-30)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** `rsync -a --exclude=.git` from a read-only clone at
  `/tmp/scribe-v03/sherlock`; verified with `diff -r` (identical
  except the redaction below).

## What is excluded

- `.git` only.

## The one deliberate deviation: Firebase apiKey redacted

Scribe doctrine is "no tokens". The source contains the live
`sherlock-xprize` Firebase project's web client key in five files;
the key value was replaced with the placeholder
`REDACTED-IN-SCRIBE-USE-YOUR-OWN-PROJECT` in exactly these files,
and nowhere else:

- `src/firebaseConfig.js`
- `public/src/firebaseConfig.js` (synced copy of the above)
- `public/src/firebaseConfig.local.js`
- `public/firebase-messaging-sw.js`
- `functions/scripts/nonAdminSmoke.mjs`

Everything else in those files is byte-identical to the source.
`src/firebaseConfig.example.js` (already in the source) shows the
shape: point it at your own Firebase project to run SHERLOCK's
frontend/backend. The key is a Firebase *web client* key, not a
service credential — but it is still a live project credential, so
it is not duplicated into Scribe. Verified after redaction: no
`AIzaSy` value remains anywhere under `sherlock/` or `watson/`.

## What is added here (and only here)

- This file, `PROVENANCE.md`. No other vendored file has been edited.

## What it is

SHERLOCK is the internal investigator: "Stop guessing what happened.
Rebuild it from the evidence." It ingests project history — files,
chat exports, documents, archives — into canonical evidence, builds
persistent deterministic epistemic state over it (nouns, events,
relationships, known unknowns, contradictions, targets,
commitments), compresses it into temporal summaries
(DAY → WEEK → MONTH → YEAR), and investigates from the highest
relevant summary, descending to events and evidence only when needed.
Every answer carries sources you can inspect; weak or incomplete
evidence is reported as such instead of filled in with a good story.

- **Size:** 1,171 files. ~92,000 lines of JS in `src/` (frontend
  models + app), `functions/` (Cloud Functions backend) and
  `tools/`; `public/` holds the web assets (including ~17M of
  images). Also in the tree: `K0Q/` (a Lean 4 formalization of the
  knowledge-graph core), `test-data/`, `docs/`, `archive/`.
- **ERIE and Chronos live inside it** as prototypes: ERIE is the
  epistemic/cognitive architecture (evidence-backed epistemic state,
  purposeful investigation); Chronos is the persistent
  historical/cognitive memory architecture (deterministic population,
  then temporal compression). The README is explicit that these are
  prototypes inside SHERLOCK, not the permanent implementations.
- **WATSON inside SHERLOCK:** `watson/` is a review copy of the
  Watson repo (see `../watson/PROVENANCE.md` for the canonical
  vendored copy). It differs from the Watson HEAD vendored here
  only in its README and in committed `tsconfig.tsbuildinfo` build
  artifacts — the content is the same.
- **Its own tests:** 45 Node model tests under `tests/` (`node
  --test tests/*.test.mjs`) and 76 tests under
  `functions/__tests__/`, plus Playwright e2e (needs browsers,
  not run in Scribe).

## How Scribe uses it

SHERLOCK's running system is a Firebase web app — it does not run
headless inside Scribe, and Scribe does not pretend it does. The
glue lives in `../scribe/sherlock_adapter.py`, which builds a
Sherlock **case bundle** (`sherlock-case.json` in the data dir)
from the filed record: every observed chat event becomes a
canonical evidence item (source id / file name / case id /
uploaded time, the shape Sherlock's own ingestion tests use),
plus the derived judgments and the open questions (known
unknowns) the record leaves. That bundle is what SHERLOCK ingests
when the case is opened there. The vendored code itself is never
edited; any Scribe-specific mapping lives in the adapter.

## Notes for Scribe

- Sherlock has no chat concept of its own — it ingests chat
  *exports* as evidence. Scribe's chat observations are already
  exports in that sense, which is why the case bundle maps cleanly.
- The RATTER flat-telemetry whitelist gap (v0.2 notes) is a
  SHERLOCK-side shape: the whitelist is SHERLOCK's event-type
  list. Bringing SHERLOCK in does not change it — Scribe still
  uses RATTER's v1.0.0 envelopes, not the flat telemetry path.
