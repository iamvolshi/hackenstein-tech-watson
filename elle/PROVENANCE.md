# ELLE — provenance

This directory is a **verbatim vendored copy** of the real ELLE engine —
not a rewrite, not a reimplementation, not the minimal port that used to
live at `scribe/engines/elle.py` (deleted in v0.4, replaced by the
adapter at that path).

- **Source repo:** https://github.com/volshi-ai/ELLE (private)
- **Commit copied:** `792b2de20947e83401832faabd4974ee575d940a`
  (`Fix ERIE round-trip test import for console-script pytest (CI)`,
  2026-10-19)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** tarball of the exact commit via the GitHub API, extracted
  and copied with `rsync -a`; verified with `diff -r` (identical).

## What is excluded

- `__pycache__` / `*.pyc` only — build artifacts created by the inspection
  runs that read this code, not part of the source. Everything else is
  present: `src/elle/` (the engine), `tests/` (its own suite), `docs/`,
  `examples/`, `pyproject.toml`, `README.md`.

## What is added here (and only here)

- This file, `PROVENANCE.md`. No vendored file has been edited.

## What it is

ELLE — External Learning Loop Engine. ERIE externalizes knowing; ELLE
externalizes learning. Developmental experience is recorded as immutable
Events, held as unresolved Gossip (GRAY by default), measured with
deterministic maturity signals (recurrence, contradiction history,
separation), and resolved into durable Rules only by a bounded
CognitiveProvider — or by authoritative instruction. ELLE never enacts
LAW itself. See `README.md`.

## How Scribe uses it

The adapter at `scribe/engines/elle.py` drives real ELLE's
`SlowPathCoordinator`: each user turn becomes an `Event`, candidate
theses (preference / correction / repetition, extracted by the same
deterministic patterns the minimal port used) are run as progression
turns, and lessons form from the coordinator's own results — a
preference or correction thesis on first sight, a repetition thesis
when ELLE's measured `recurrence_count` reaches 2 (third distinct
turn). Gossip stays GRAY and no Rule ever forms without a
CognitiveProvider wired — same as the minimal v1, and none is
claimed. Lessons are still derived, labelled derived, appended
separately to the same JSONL log, never applied to the record.

Zero runtime dependencies. Requires Python ≥ 3.11.
