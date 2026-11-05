# PEEP — provenance

This directory is a **verbatim vendored copy** of the real PEEP engine
from CenturionOversight — not a rewrite, not a reimplementation.

- **Source repo:** https://github.com/CenturionOversight/peep (private)
- **Commit copied:** `6232ee4d568e29fccaebb6faaea1d7fe4c9c6716`
  (`feat: support explicit working directory in PowerShell adapter`,
  2026-08-30)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** `rsync -a --exclude=.git` from a local clone at
  `~/workspace/co-inspect/peep`; verified with `diff -r` (identical).

## What is excluded

- `.git` only. Everything else is present: `src/peep/` (the engine),
  `tests/` (its own suite), `browser_extension/`, `installer/`,
  `docs/`, `pyproject.toml`, `README.md`, `LICENSE`.

## What is added here (and only here)

- This file, `PROVENANCE.md`. No vendored file has been edited.

## What it is

PEEP is the execution-sensing layer for the ARCHETRON ecosystem: it
watches coding-agent / tool execution (commands, processes, output,
sessions) through 60+ adapters and publishes normalized `PeepEvent`
envelopes onto a shared event bus. It observes only — it does not
reason, build, or govern. See `docs/ARCHITECTURE.md` and
`docs/EVENT_MODEL.md`.

## How Scribe uses it

Scribe does **not** import this package's chat-facing surface
directly — real PEEP has no chat event type. The glue lives in
`../scribe/peep_adapter.py`, which maps a Scribe chat observation
onto a real `PeepEvent` (`chat.message` / `chat.reply`,
`source_type="chat"`) and persists it through real PEEP's
`EventStore`. The vendored code itself is never edited; any
Scribe-specific event type or mapping lives in the adapter.
