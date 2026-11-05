# ROSIE — provenance

This directory is a **verbatim vendored copy** of the real ROSIE runtime —
not a rewrite, not a reimplementation.

- **Source repo:** https://github.com/CenturionOversight/ROSIE (public)
- **Commit copied:** `ed9e75f1c47fe23093cbf9f024313b91548318fa`
  (`docs: add architecture diagram to submission`, 2026-09-14)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** tarball of the exact commit via the GitHub API, extracted
  and copied with `rsync -a`; verified with `diff -r` (identical).

## What is excluded

- `__pycache__` / `*.pyc` only — build artifacts, not part of the source.
  Everything else is present: `wrapper/` (the runtime: policy, tools,
  runtime, RATTER sink, PEEP shell integration, Strands runners),
  `hackass/` (the HACKASS execution path), `server.py` (HTTP boundary),
  `tests/` (its own suite), `docs/`, `public/`, `Dockerfile`,
  `firebase.json`, `requirements.txt`.

## What is added here (and only here)

- This file, `PROVENANCE.md`. No vendored file has been edited.

## What it is

ROSIE is a local-machine execution and verification runtime for agentic
software work: a bounded local workspace with explicit tools (file
inspection and changes, git inspection, shell execution), approval-gated
mutating actions (`ask` / `auto-write` / `yolo`), workspace-scoped
runtime ownership, and post-delivery verification. Built for the AWS
Agents for Humans Hackathon as the agent-side locality layer that
receives delivered software, preserves the human approval boundary,
and lets Strands Agents invoke real ROSIE capabilities on the user's
machine. It also forwards to PEEP (shell visibility) and RATTER
(operational record) — see `wrapper/ratter_sink.py`,
`wrapper/ratter_core.py`, `wrapper/peep_shell.py`. See `README.md`.

## The other half

ROSIE's other half is the command queue it polls: `../rosie-queue/`
(ArchePersona/rosie-queue) — the `commands/pending/` → `commands/done/`
JSON transport between the cloud issuer and the poller on Darren's
Windows box. The runtime in this directory does not itself poll that
repo; the poller is the Windows-side piece. Scribe vendors the queue's
protocol (see `../rosie-queue/PROVENANCE.md`), not its live history.

## How Scribe uses it

The adapter at `scribe/rosie_adapter.py` exposes the queue protocol
(drop a command JSON into `commands/pending/`, read the result from
`commands/done/`) and the runtime's local tools behind the approval
policy. The Strands / AWS Bedrock path is NOT exercised in Scribe:
it needs `strands-agents`, `litellm`, `google-adk`, AWS credentials,
and Python 3.14+ (this environment is Python 3.12 with none of those
installed), so ROSIE's own suite does not run here either — that is
reported, not hidden. The queue half is pure JSON and is exercised
by Scribe's tests.
