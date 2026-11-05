# Provenance — the engines in `scribe/engines/`

Verbatim copies from `~/workspace/bots/bot/engines/` (the
`iamvolshi/bots` repo — the standalone Discord bot environment),
copied 2026-11-05. Nothing in these files was edited for Scribe;
the package layout moved (they live under `scribe/engines/` with
`scribe/known_persons.py` beside them, which the loop's
`__init__.py` imports) and nothing else changed.

- `tempe.py` — TEMPE, Python port of the N-10T Rust doctrine.
  The day is the only constant; the tick survives restarts.
  The Rust kernel (`~/workspace/n-10t/`) has no CLI/FFI surface,
  so the port is the seam the kernel plugs into later.
- `katie.py` + `kid.py` — KATIE, faithful Python port of the Rust
  engine (`volshi-ai/KATIE`, `src/kid.rs` + `src/store.rs`):
  KID minted at birth, SHA-256 hash chain, append-only JSONL,
  fail closed, verify on boot. Deviations from Rust are labelled
  in the file headers (JSONL not Postgres, one global chain per
  file, `k_end` never closed).
- `erie.py` — ERIE, adapter over the real engine (v0.4):
  `volshi-ai/ERIE` vendored verbatim at `erie/`; this file
  implements ERIE's own `RetrievalAdapter` protocol over the
  durable K-record pool and drives `execute_question` (planner,
  binder, sufficiency gate, readiness packet). Same contract as
  the minimal port it replaced: a question in, a supported answer
  or an explicit cannot-answer out.
- `elle.py` — ELLE, adapter over the real engine (v0.4):
  `volshi-ai/ELLE` vendored verbatim at `elle/`; this file drives
  its `SlowPathCoordinator` — thesis candidates from the same
  deterministic patterns the minimal port used, lessons form on
  the coordinator's own signal profile (preference/correction on
  first sight, repetition at recurrence 2). The CognitiveProvider
  judgment step is a socket, not wired.
- `__init__.py` — the engine loop, owned by ARCHE: TEMPE ->
  KATIE -> ERIE -> ELLE, with `boot()` / `exit_append()` /
  resume. The Discord-specific wrapper (`bot/arche.py`, which
  imports a Discord persona) stays in the bots repo; Scribe
  boots the loop directly via `scribe/arche_boot.py`.

Rust is long-term: the Rust KATIE kernel, TEMPE/N-10T and
chronos are surveyed, not ported here. Python now.
