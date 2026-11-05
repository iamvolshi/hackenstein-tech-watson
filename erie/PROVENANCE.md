# ERIE — provenance

This directory is a **verbatim vendored copy** of the real ERIE engine —
not a rewrite, not a reimplementation, not the minimal port that used to
live at `scribe/engines/erie.py` (deleted in v0.4, replaced by the
adapter at that path).

- **Source repo:** https://github.com/volshi-ai/ERIE (private)
- **Commit copied:** `801a9c3524050019489770ba34c38228d9c6b673`
  (`Fix 15 verified bugs from the 2026-10-04 bughunt; full suite green
  (5869 passed)`, 2026-10-04)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** tarball of the exact commit via the GitHub API, extracted
  and copied with `rsync -a`; verified with `diff -r` (identical).

## What is excluded

- `__pycache__` / `*.pyc` only — build artifacts created by the inspection
  runs that read this code, not part of the source. Everything else is
  present: `src/erie/` (the engine), `tests/` (its own suite), `docs/`,
  `examples/`, `pyproject.toml`, `README.md`, `LICENSE`.

## What is added here (and only here)

- This file, `PROVENANCE.md`. No vendored file has been edited.

## What it is

ERIE — Epistemic Retrieval & Intelligence Engine. Evidence first,
reasoning second, generation last: a question becomes a target with
satisfaction criteria, a retrieval plan, bound evidence candidates, a
sufficiency gate, an answer-readiness packet, and a rendered answer —
or an explicit cannot-answer. See `README.md` and `ARCHITECTURE.md`.

## How Scribe uses it

Scribe does not call ERIE's MCP surface. The adapter at
`scribe/engines/erie.py` implements real ERIE's `RetrievalAdapter`
protocol over the durable K-record pool (deterministic keyword match
on the plan's own query terms) and drives the composed entry point
`erie.application.execution.execute_question`. The adapter maps the
result back onto the loop's `ErieResult` contract (`found` / hits with
day, tick, text, KID, event id, author name) — or `cannot_answer`
when ERIE's readiness gate says so. No model is involved anywhere
in this path: ERIE's retrieval stages are deterministic, and the
sufficiency check is a metadata declaration (`asserts`), not a model
judgment.

Base install has no runtime dependencies (the `mcp` extra is optional
and is not used here). Requires Python ≥ 3.11.
