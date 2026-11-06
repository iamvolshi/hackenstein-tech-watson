# Phase 1 — Floor: TEMPE + KATIE — floor check

**Date:** 2026-11-05. **Branch:** `assembly-phase-1`. **Exit: GREEN.**
**Suite at exit:** 65 passed, 0 failed (`python3 -m pytest`).

## What was proven (measured, fresh temp data dir, 2026-11-05)

Run: `python3 /tmp/phase1_floor_check.py` from the repo root (throwaway
script, not committed — the procedure is below so it can be re-run).
13/13 checks passed:

1. **Boot births a KID.** Fresh boot minted
   `AAAAAAAAAAAAAAAAau0YVT-EHGYtSCBr`, 0 turns, chain intact, tick 0.
2. **Fresh chain verifies.** `0 entries, chain intact`.
3. **TEMPE stamps every turn.** Three turns stamped
   `(day, tick) = (20762, 0), (20762, 1), (20762, 2)`.
4. **Ticks advance.** 0 → 1 → 2 across the three turns.
5. **The day is the only constant.** All three turns on day 20762
   (same day count ARCHETRON reports live).
6. **Chain verifies after turns.** `3 entries, chain intact`.
7. **Record reads back.** `katie.turns(1)` returned the three turns
   verbatim, in order.
8. **Reboot reloads the same KID.** Same KID after exit-append +
   reboot — the kernel is born once.
9. **Reboot preserves the record.** 3 turns present after reboot.
10. **Chain verifies after reboot.** `4 entries, chain intact`
    (the exit-append added one entry).
11. **Tick survives restart.** `last_tick=4` after reboot (was 2) —
    the tick run continues, it does not reset.
12. **Sessions grow.** Sessions 0 → 1 across the reboot.
13. **Tamper fails closed.** On a *copy* of the data dir (never the
    real one), flipping one byte in `k-record.jsonl` made boot
    refuse: `k-record line 0: k_start 1 breaks contiguity
    (expected 0)`. The machine will not start up on a lie.

## How to re-run

```python
from scribe import arche_boot
loop, resume = arche_boot.boot("data/engines")   # births or reloads KID
ctx = loop.run(user_text="...", channel_id=1, trigger="check", author_name="check")
loop.katie.verify_chain()                          # (ok, detail)
loop.katie.turns(1)                                # read the record back
arche_boot.shutdown(loop)                          # exit-append
loop2, resume2 = arche_boot.boot("data/engines")   # same KID, same record
```

## What did not fit / follow-ups

- **Stale docstring, fixed in this phase.** `scribe/engines/__init__.py`
  still described ERIE and ELLE as "REAL MINIMAL PORT"s. Since v0.4
  they are adapters over the real vendored engines. Corrected in this
  branch (docs only, no behavior change); suite re-run green after.
- **Rust swap is future work, not this phase.** TEMPE and KATIE here
  are the Python ports; the Rust kernels swap in later as a module
  swap, not a redesign. Nothing in this check depends on the Rust
  side existing.
- **Note on ticks:** the exit-append consumes ticks too (last_tick 2
  → 4 across a shutdown + reboot), so tick values are not a turn
  count. That is the designed behavior — the tick is the loop's
  own clock, not a turn index.
