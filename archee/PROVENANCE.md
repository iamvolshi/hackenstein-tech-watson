# ARCHEE — provenance

This directory is a **verbatim vendored copy** of the real ARCHEngine —
not a rewrite, not a reimplementation.

- **Source repo:** https://github.com/volshi-ai/ARCHEE (private)
- **Commit copied:** `be7c7f43de4f8ef16bce3aea7d39558b619c9455`
  (`docs: add architecture diagram and ARCHE workspace`, 2026-08-18)
- **Date copied into Scribe:** 2026-11-05
- **Copied by:** tarball of the exact commit via the GitHub API, extracted
  and copied with `rsync -a`; verified with `diff -r` (identical).

## What is excluded

- `__pycache__` / `*.pyc` only — build artifacts created by the inspection
  runs that read this code, not part of the source. Everything else is
  present: `backend/arche/` (the engine), `backend/chimera_app/` (the
  CHIMERA Studio web app), `src/` (TypeScript triage/sniffers/packet
  broker), `frontend/`, `server.py`, `tests/`, `docs/`, `fixtures/`,
  `pyproject.toml`, `requirements.txt`, `README.md`.

## What is added here (and only here)

- This file, `PROVENANCE.md`. No vendored file has been edited.

## What it is

ARCHEngine — AR-K3N-J1N, ARCHE-V13: The Impossible Engine. "Brunel is
a cartridge. ARCHE is the machine." The engine owns the cartridge
registry and the boot/session boundary: `engine.boot()`,
`engine.available_cartridges()`, `engine.select_cartridge(id)`,
`engine.create_session(cartridge_id=...)`,
`engine.assemble_session_request(...)`,
`engine.run_session_turn(...)` — with a provider abstraction
(`backend/arche/providers/base.py`) and a `MockProvider` that makes no
external calls. Phase 1 complete, Phase 2 underway at the source
commit. See `README.md`.

## How it relates to `scribe/arche_boot.py` — read this

Scribe already had an `arche_boot.py`, and it is NOT this engine. The
two are different things with the same name, and the pipeline uses
only one of them:

- **`scribe/arche_boot.py` stays.** It boots Scribe's own engine loop
  (TEMPE → KATIE → ERIE → ELLE, in `scribe/engines/`), births or
  reloads the kernel KID, verifies the K-record chain, and reads the
  record back. That is the loop ARCHE directs. The pipeline's
  per-message path runs on it, and only on it.
- **This directory is the full engine, alongside.** The adapter at
  `scribe/archee_adapter.py` boots the real ARCHEngine
  (`ARCHEngine().boot()`, default `brunel` cartridge) and can run
  session turns through it (verified headless with the MockProvider —
  no model call, no network). The pipeline does NOT route its
  per-message path through ARCHEE: Scribe never replies, so there is
  no model call for ARCHEE to make. The adapter exists so the full
  engine is present, bootable, and exercised — not so the loop
  pretends to be it.

Do not merge the two boots. If a future step wires the loop's engine
context into ARCHEE's request assembly, that is a new design decision
for Darren, not a quiet change here.

## What runs here, what does not

- Runs headless in this environment: the engine core under
  `backend/arche/` (stdlib + PyYAML only on the import path used;
  verified: `boot()` → booted, `available_cartridges()` → `('brunel',)`,
  `create_session` + `run_session_turn` with `MockProvider` end to end).
- Does NOT run here: the CHIMERA Studio web app (`backend/chimera_app/`,
  `frontend/`, `server.py`) — needs `fastapi`, `uvicorn`, `httpx`,
  none of which is installed in this environment. It is vendored
  verbatim and documented, not executed. The `src/` TypeScript parts
  are likewise vendored, not built.
