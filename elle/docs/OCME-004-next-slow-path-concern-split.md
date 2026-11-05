# OCME-004 — Handoff Sheet: Next Slow-Path Concern Split

**Status:** PROPOSED (not yet approved — nothing in `src/` changes until this sheet is accepted)
**Scope:** `src/elle/learning/slow_path.py`, seam tests in `tests/test_judgment_strategy_pluggability.py` + `tests/conftest.py`, and the existing pluggable-policy precedent in `src/elle/learning/judgment_strategy.py`.
**Traceability:** OCME-001..003 are uncommitted (no `.git` in the checkout yet), so this sheet cites living file paths, not commit SHAs; all line references are as of the 39-test-passing state (full suite exit 0).

---

## 1. What OCME-001..003 each delivered, and where the next concern is

- **OCME-001 (historical)** pulled the keyword ladder out of `perform_cognitive_judgment` into `judgment_strategy.py` (`JudgmentStrategy.judge`), leaving `slow_path.py` byte-compatible in behavior but with one obvious structural remainder; the consolidated seam tests in `test_judgment_strategy_pluggability.py` now prove pluggability end-to-end.
- **OCME-002 → consolidation pass already executed:** `SuspendStrategy`, `make_seam_coordinator`, and `run_two_turn_lifecycle` are each defined **once** in `tests/conftest.py`; `test_judgment_strategy_custom.py` and `test_judgment_strategy_lifecycle.py` are deleted; a constructor-default test pins `strategy=None` ≡ `strategy=JudgmentStrategy()`.
- **OCME-003 (this sheet):** the audit's top next pass.

After the strategy extraction, `perform_cognitive_judgment` still owns two separable semantic/deterministic jobs **in one method** (slow_path.py L209–L302):

1. **Prompt assembly** (L238–L269): building the SYSTEM/USER `CognitiveRequest` — vocabulary (`self._strategy.judgment_vocabulary()`), thesis/state/observation-count/signal ratios/scope fields/`extra_parameters`/`temperature=0.0` — fully deterministic string-shaping except for the vocabulary injection.
2. **Rule formation** (L271–L290): when `judgment.form_rule` is true, building `rule_formed_from_judgment` provenance and a `Rule.create` with directive/rule-scope/rationale/confidence/metadata, then extending `cognitive_resolution` (L293–L302).

These two are the natural split targets; choose **one**, not both, for OCME-004.

---

## 2. The proposal (single next pass, two acceptable shapes — pick one)

### Shape A (recommended): extract prompt assembly

New module `src/elle/learning/judgment_prompt.py` owning prompt construction:

```python
class JudgmentPromptAssembler:
    """Deterministic shaping of the cognitive judgment request. No strategy policy."""
    def assemble(
        self,
        gossip: Gossip,
        signal_profile: DevelopmentalSignalProfile,
        scope: RuleScope,
        judgment_vocabulary: str,  # injected by the coordinator from the strategy
        prompt_directive: str | None,
    ) -> CognitiveRequest:
        ...
```

- **Why recommended:** it isolates the purely deterministic string-shaping concern, matching the project's stated separation principle ("deterministic mechanics stay separate from semantic model judgment"). Rule formation, by contrast, is policy-coupled: its trigger (`form_rule`) comes from the strategy's verdict and its content (`directive`, `rationale`) both come from the response — extracting it would move semantic decision data through a plumbing layer, hardening the boundary the extractor would claim to have created.
- **Why now:** the seam tests already assert on both prompt content and rule confidence through the real coordinator; after Shape A the prompt tests (shape/case/`extra_parameters`) can be written against the assembler directly, without a provider round-trip. Rule formation tests (state/`cognitive_resolution` action labels) continue to run through the coordinator unchanged.
- **Concrete deliverable:** `assemble()` returns the exact `CognitiveRequest` (`messages` tuple, `temperature=0.0`, `extra_parameters` incl. scope triple) currently constructed inline at L238–L269. `perform_cognitive_judgment` becomes: guard → `assemble` → `provider.complete` → `strategy.judge` → conditional rule formation → `cognitive_resolution` extension → return. Lifecycle unchanged, provenance node sequence and metadata byte-identical (`cognitive_judgment_skipped` → `rule_formed_from_judgment` → `newer...`).

### Shape B (alternative): extract rule formation

New module `src/elle/learning/rule_promise.py` (name TBD by the implementer) owning the `form_rule` branch:

```python
class RulePromise:
    """Given a strategy's form_rule verdict, create the Rule + provenance."""
    def materialize(
        self,
        gossip: Gossip,
        response: CognitiveResponse,
        judgment: JudgmentAction,
        signal_profile: DevelopmentalSignalProfile,
        scope: RuleScope,
        prompt_directive: str | None,
        trace: ProvenanceTrace,
        provider_id: str,
    ) -> tuple[Optional[Rule], ProvenanceTrace]:
        ...
```

- **Why weaker:** it splits a policy-coupled block out of the coordinator, which reads naturally as "the coordinator executes policy" — a phrase the module itself would contradict. Only pick this shape if the goal is a future multi-rule / multi-signal future, in which case the coordinator keeps a seam like the strategy seam (a `RulePromiseFactory` injected like `strategy=`), and the coordinator executes policy it no longer owns.
- **Concrete deliverable:** same assertions as Shape A would leave behind, reversed: prompt tests remain at coordinator level; rule-formation tests (state/label/confidence) hit the materialize seam directly.

### Explicitly NOT in scope for OCME-004 either way

- **No strategy semantic expansion** (no new verdict classes beyond the existing `judgment_vocabulary()` — that belongs to a strategy-ownership audit, identified in the last audit as the one remaining gap noted as "covered only indirectly").
- **No persistence-layer changes**: the store already proved append-only transitions end-to-end via `run_two_turn_lifecycle` and the consolidated seam tests.
- **No "add tests" as a deliverable**: the existing consolidated seam tests already cover both shapes' behavior; the only new tests OCME-004 should add are **pinning** tests for the extracted boundary itself (byte-identical request for Shape A, byte-identical rule-confidence for Shape B), not new behavior coverage.

---

## 3. Acceptance criteria either shape must satisfy

1. `perform_cognitive_judgment` keeps byte-identical provenance (`cognitive_judgment_skipped`, `rule_formed_from_judgment`, `cognitive_resolution` node names/metadata keys) and byte-identical prompt bytes (Shape A) or rule fields (Shape B).
2. The **entire existing test suite passes unchanged** (currently 39 tests, exit 0) — no existing test may be edited or deleted to make the extraction pass.
3. New pinning tests may be added for the extracted unit, but they must independently compare the extracted unit's output against the prior inline behavior (snapshot-equality against a locally-reproduced baseline, not a copy of the old code).
4. The strategy seam (`strategy=` constructor param) still accepts `None` and a plain `JudgmentStrategy()` with identical observable behavior — the constructor-default pin must still pass untouched.
5. Target metrics: `perform_cognitive_judgment`'s method body shrinks by at least the block moved (≥ 30 lines for Shape A, ≥ 45 for Shape B counting the trailing provenance retangling), and the import surface grows by at most one new module per shape.

---

## 4. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Prompt bytes change (Shape A) breaking any provider that keys off exact prompt text | Low — `MockCognitiveProvider` ignores content, but real providers may footnote | New pinning test asserts assembler output equals the pre-split rendered string; run in the same suite run as the full suite so any drift is caught immediately. Pinning test is added BEFORE the split, asserting current bytes, then the split must not change it. |
| Provenance node name drift breaks store-based tests | Low but severe (append-only store contract) | Acceptance #1 already covers this; additionally the two-turn lifecycle test in `test_judgment_strategy_pluggability.py` already asserts the `cognitive_resolution` node exists exactly once with the policy's action label. |
| Rule confidence semantics drift (Shape B) | Low — `stability_ratio(signal_profile)` is unchanged by a move | Whole-suite green is the gate; if a confidence assertion fails, fix the extraction, not the test. |
| Scope triple (`level/scope_id/namespace`) drift in `extra_parameters` | Low | Same pinning test covers the scope triple; it is a visible field of the assembled request. |
| Circular import regression (ERRORS.md ERROR-001: `import elle` circular import via `elle.domain.rule`) persists | Standing (pre-existing, not OCME-004's fault) | OCME-004 must make it no worse: the new module imports domain + strategy types; do not import the new module from domain modules. Import direction: `slow_path → new module → domain/interfaces only`. Import direction is verified by a plain `python -c "import elle.learning.slow_path"` probe in the verification step. |

---

## 5. Verification plan (for the implementer of OCME-004)

1. **Pre-split pinning:** add a test asserting the rendered `CognitiveRequest` (Shape A) or the formed `Rule` fields (Shape B) equals a hard-coded expected value derived from the current implementation — commit-side, before touching `slow_path.py`.
2. **Extract.**
3. **Post-split verification:** full suite (currently 39) passes unchanged, exit 0 via `PIPESTATUS`; new pinning test passes; fallback: `python -c "import elle.learning.slow_path"` probe.
4. **No weakening:** if an existing test fails, fix the extraction, never the test (mirror the audit's standing rule: fix causes, not symptoms).
5. **Report:** per the house standard, note exit statuses, caches cleaned, no commit/push (no `.git` until that's resolved separately).

---

## 6. Open question for the approving reviewer (single decision needed)

Shape A (prompt-assembly extraction, recommended) vs Shape B (rule-formation extraction)? The sheet covers both shapes; the reviewer picks one. If the reviewer picks B over the recommendation, please also state whether the coordinator should keep a `rule_promise=` seam or call an imported function — the sheet leaves that open deliberately under Shape B.
