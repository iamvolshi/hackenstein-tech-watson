# OCME-007 — Handoff Sheet: The Rule Application Loop

**Status:** PROPOSED (not yet approved — nothing in `src/` changes until this sheet is accepted)
**Scope:** a new consumer of `elle.domain.rule.filter_applicable_rules`; no changes to Rule, scope isolation, or the store.
**Traceability:** receipt "Intelligence Boundary" ("application of established Rules" is listed as deterministic mechanics) and GRAY "exact public Python API surface".

---

## 1. The gap

Rules can be formed (fast path), earned (slow path), stored, and filtered — `filter_applicable_rules` / `is_scope_compatible` are implemented and heavily tested — but **nothing operationally consumes them**. The learning loop closes (experience → rule) while the *acting* loop (rule → behavior) has no engine path. This is the "application of established Rules" deterministic mechanic the receipt already authorizes.

## 2. What any accepted shape must preserve

1. **Applying is selecting, not executing.** A Rule is a *directive* (text), not code. ELLE returns which rules govern an operational context; the host decides what to do with them. ELLE never gains an execution runtime.
2. **Scope isolation is the whole point.** The loop must route through `filter_applicable_rules` — never re-implement matching.
3. **Deterministic and provider-free.** No CognitiveProvider involvement; this is ordinary computation per the Intelligence Boundary.
4. **The public API GRAY.** Whatever surface ships becomes de-facto public API; the sheet keeps it minimal and injectable so the eventual API-surface decision can reshape it.

## 3. Candidate shapes (the approver picks one)

### Shape A (recommended): `RuleApplicationService` over a store

```python
class RuleApplicationService:
    def __init__(self, store: DevelopmentalHistoryStore) -> None: ...
    def applicable_rules(self, operational_scope: RuleScope) -> tuple[Rule, ...]: ...
```

Reads stored rules, delegates to `filter_applicable_rules`, returns the governing rules for a scope. One class, one method, fully deterministic.

- **Why recommended:** smallest surface that closes the loop; store-backed (rules persist); trivially testable with the in-memory store; keeps the API GRAY as open as possible.

### Shape B: pure function over an explicit rule sequence

Elevate `filter_applicable_rules` itself with a convenience that takes rules + scope and returns directives only (`tuple[str, ...]`).

- **Why weaker:** callers already have this; it adds no store integration and no new capability — mostly naming.

### Shape C: defer

ELLE is a library; the host applies rules. Ship nothing.

- **Why weaker:** leaves the receipt-listed mechanic unimplemented and the store's rules effectively write-only.

## 4. Open questions for the approver

1. Shape A, B, or C?
2. Does the service return full `Rule` objects, directives only, or both (two methods)?
3. Should Persona-rules-informing-Project-scope be surfaced distinctly (e.g. grouped by scope level) so hosts can weight provenance differently?
4. Does this belong in a new `elle/application/` module or `elle/domain/rule.py` adjacent?

## 5. Acceptance criteria

1. Existing suite passes unchanged.
2. New service routes through `filter_applicable_rules` (delegation pinned by test: same inputs, same outputs as the domain function).
3. Cross-scope leakage tests: rules from foreign projects/personas/namespaces never appear in results.
4. No provider, no cognition, no I/O beyond the injected store.

## 6. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Accidentally freezes public API | Medium | Minimal injectable surface; document as provisional pending the API GRAY |
| Re-implements scope matching (drift from domain semantics) | Low | Delegation pinned by test |
| Store grows rule-mutation expectations (enable/disable) | Medium temptation | Out of scope; a Rule is immutable — revisions are new rules, noted in docstring |
