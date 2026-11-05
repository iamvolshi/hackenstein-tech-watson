# rosie-queue — provenance

This directory is the **queue transport half of ROSIE**, vendored from
the source repo — the protocol, not the live history.

- **Source repo:** https://github.com/ArchePersona/rosie-queue (private)
- **Commit copied:** `87fdbb201ed373f6c9a64ca102cdf2e5b06ed7ab`
  (`result 66a8186f-515a-4ffe-82f6-4a9783015233`, 2026-10-22)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** tarball of the exact commit via the GitHub API; the
  `README.md` and the `commands/pending/` + `commands/done/` directory
  structure copied verbatim.

## What it is

Reverse command bridge: the cloud issuer drops command JSON into
`commands/pending/`, the ROSIE poller on Darren's Windows box picks it
up, runs it, and drops the result into `commands/done/`. Private repo
= the access control: only repo writers can issue commands.

Command JSON: `{"cmd", "cwd", "timeout"}`. Result JSON: `{"exit",
"stdout", "stderr", "finished_at", "cmd", "uuid"}`. One file per
command, named by UUID. See `README.md`.

## What is excluded — deliberately

The **live command history was NOT copied**: at the source commit the
queue held 19 pending + 19 done command JSONs — real commands run on
Darren's Windows box (disk listings, skill-file reads, `gh auth
status`, repo pulls, paths under his user profile). Copying them into
Scribe would put his machine's operational history into the
observation environment. That breaks Scribe's own rule (no real user
material in fixtures) and the queue's own access model (private repo
= access control).

What is here instead, as the format example: `SAMPLE-alive.json` in
both `pending/` and `done/` — the `Write-Output 'alive'` smoke-test
pair (UUID `00d8e99f-b84e-49a9-957d-7d139f412221`), the trivial
liveness check, copied verbatim from the source. The live history
stays in the source repo, where it belongs.

## What is added here (and only here)

- This file, `PROVENANCE.md`, and the `SAMPLE-` renaming of the two
  sample files. No other file has been edited or added.

## How Scribe uses it

The adapter at `scribe/rosie_adapter.py` implements this protocol
against a local queue directory: issue a command, poll for its result.
The runtime half is at `../rosie/` (CenturionOversight/ROSIE).
