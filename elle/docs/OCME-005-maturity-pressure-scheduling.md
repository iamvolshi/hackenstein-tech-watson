# OCME-005 — Handoff Sheet: Maturity-Pressure Scheduling Policy

**Status:** PROPOSED (not yet approved — nothing in `src/` changes until this sheet is accepted)
**Scope:** `src/elle/learning/slow_path.py` (turn orchestration), a new policy seam, and seam tests. No changes to `maturity/signals.py` (measurement is complete and settled).
**Traceability:** follows OCME-004 (accepted and executed as commit `58a9de9`). All references are to living file paths at the 54-test-passing state.

---

## 1. The gap this sheet addresses

The receipt establishes, as settled architecture:

- ELLE **measures** developmental signals deterministically (frequency, chronological separation, experiential separation, recurrence, contradiction history) — implemented in `maturity/signals.py`.
- **"Maturity pressure schedules cognition. It does not make the learning judgment."**
- **"Pressure schedules cognition. Cognition makes the judgment."**

And it explicitly leaves unresolved (the GRAYs):

- the exact maturity-pressure **formula**
- maturity **weights**
- maturity **thresholds**
- the maturity **scheduling policy**

Today the engine stops exactly at that boundary: `SlowPathCoordinator.run_progression_turn(..., trigger_cognitive_judgment: bool)` requires the **caller to decide manually** when cognition runs. The measured signals are computed every turn and then... nothing consumes them for scheduling. The slow path is complete except for this missing heart.

## 2. What any accepted shape must preserve

1. **The GRAY stays outside the core.** The formula, weights, and thresholds must live in an injected policy object, never hardcoded in `slow_path.py` — mirroring how `JudgmentStrategy` owns "what a response means" without the coordinator knowing the keyword ladder.
2. **Manual triggering keeps working identically.** `trigger_cognitive_judgment=True/False` semantics are pinned by the existing suite; automatic scheduling may only *add* a path, never change the manual one.
3. **Determinism.** The policy is ordinary computation over a `DevelopmentalSignalProfile`; it must be testable without wiring any `CognitiveProvider`.
4. **The judgment boundary is untouched.** Scheduling decides *whether* to call the provider this turn; the strategy still decides *what the response means*; the terminal-state and no-provider guards still hold.

## 3. Candidate shapes (the approver picks one)

### Shape A (recommended): pluggable `MaturityPolicy` seam

```python
class MaturityPolicy(Protocol):
    def should_schedule_judgment(self, profile: DevelopmentalSignalProfile) -> bool: ...
```

- `SlowPathCoordinator.__init__(..., maturity_policy: Optional[MaturityPolicy] = None)`.
- `run_progression_turn` gains `schedule_judgment: bool = False` (or `trigger_cognitive_judgment: bool | None = None`, where `None` means "ask the policy" — approver's choice).
- **Default policy is `None` = manual-only**, i.e. byte-identical current behavior; automatic scheduling is strictly opt-in. This is the same constructor-default precedent the strategy seam already pins (`strategy=None ≡ JudgmentStrategy()`).
- **Why recommended:** it is the established pattern in this codebase (strategy seam, provider seam, persistence boundary), it keeps every GRAY (formula/weights/thresholds) inside replaceable policy implementations, and a first concrete policy can be written the moment the approver supplies actual numbers.
- **Deliverable:** the seam, constructor-default pinning test, one no-op policy used by tests, and documentation that the first real policy requires the approver's formula decision.

### Shape B: pressure accumulator

Signals accumulate per-gossip "pressure" across turns; scheduling fires when accumulated pressure crosses a policy boundary.

- **Why weaker:** it introduces per-gossip mutable state between turns, which immediately collides with the unresolved persistence GRAYs (where does accumulator state live across restarts?) and with the append-only store contract. It resolves a GRAY (scheduling) by creating a dependency on two other GRAYs (persistence technology, exact persistence contracts). Only pick this if per-gossip accumulation is a deliberate product decision.

### Shape C: fixed cadence (every N-th turn)

Judgment is scheduled every N-th turn on a gossip regardless of signals.

- **Why weakest:** the receipt says "Frequency alone is not maturity" and "Elapsed clock time alone is not maturity" — a pure turn cadence ignores the measured signals entirely, contradicting "pressure schedules cognition" (pressure is signal-derived). Listed for completeness; not recommended.

## 4. Open questions the approver must answer (single decision each)

1. **Shape:** A, B, or C?
2. **Trigger surface:** new `schedule_judgment` parameter, or tri-state `trigger_cognitive_judgment: bool | None`?
3. **Policy home:** `learning/maturity_policy.py` (orchestration-adjacent, recommended) or `maturity/` (measurement-adjacent)?
4. **First concrete policy:** does the approver want a placeholder policy shipped behind the seam (e.g. "schedule when recurrence_count ≥ R and contradiction_ratio ≤ C", with R and C supplied by the approver), or seam-only with no concrete policy until the formula is decided?

## 5. Acceptance criteria (any shape)

1. The entire existing suite passes unchanged — no existing test may be edited or deleted to make the seam land.
2. Constructor default (`maturity_policy=None`) reproduces today's behavior byte-for-byte, pinned by a new test.
3. A test policy that always/never schedules proves the seam routes decisions end-to-end through a real turn, without a provider round-trip.
4. No formula, weight, or threshold constant appears in `slow_path.py`.
5. `python -c "import elle.learning.slow_path"` probe stays clean (import-direction guard from OCME-004 risk table).

## 6. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Scheduling fires on a terminal gossip | None — existing terminal-state guard raises before any provider call; scheduling only decides whether to *enter* judgment | Existing `test_terminal_gossip_cannot_be_judged_or_state_demoted` already pins this |
| Policy silently never fires (dead seam) | Medium if seam-only ships | The always/never test policies make the routing observable; a follow-up sheet proposes the first real policy |
| Scope creep into resolving the formula GRAY | Medium — this is the tempting next step | This sheet deliberately stops at the seam; the formula is a separate approval |
