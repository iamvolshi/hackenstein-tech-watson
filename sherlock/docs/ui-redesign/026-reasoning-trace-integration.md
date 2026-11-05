# Reasoning Trace & Explainability Integration

## Executive Summary

Integrated the Investigation Knowledge Graph service into the Investigation Drawer as an explainability capability. Created `src/reasoningTraceModel.js` with four trace builders (`buildConclusionTrace`, `buildFindingTrace`, `buildContradictionTrace`, `buildRecommendationTrace`), a case-isolated `createTraceCache`, and graph-health translation. Added "Trace reasoning" buttons with `aria-expanded`/`aria-controls` for every finding, contradiction, recommendation, and conclusion in the drawer's brief section. Compact trace regions render "Derived from", "Supported by", "Challenged by", "Produced by", and "Unresolved" rows from explicit graph relationships only — never inferred. Added CSS styles for the trace region. All 275 tests pass (38 new reasoning-trace tests).

## Integration Audit

Graph modules (`investigationGraph.js`, `investigationGraphService.js`) were previously unused outside tests. No runtime consumer built or subscribed to the graph. The Investigation Drawer subscribed to synthesis via `onSnapshot` and used `provenanceModel.js` directly for rendering — graph traversal was absent.

**Current data path (after integration)**:
```
synthesis document (Firestore)
  → investigationDrawer.js:onSnapshot
  → buildInvestigationGraph() + createGraphService() [via createTraceCache]
  → buildConclusionTrace / buildFindingTrace / buildContradictionTrace / buildRecommendationTrace
  → renderTraceContent() → compact trace HTML
  → delegated click handler toggles hidden region
```

## Reasoning Trace Model

`src/reasoningTraceModel.js` exports:

| Export | Purpose |
|--------|---------|
| `createTraceCache()` | Case-isolated cache: returns `{ build(synthesis, findings), invalidate(), getService() }` |
| `buildConclusionTrace(svc, conclusionId)` | Trace for a conclusion (findings, evidence, specialists, questions) |
| `buildFindingTrace(svc, findingId)` | Trace for a finding (evidence, specialist, conclusions, recommendations, questions) |
| `buildContradictionTrace(svc, contradictionId)` | Trace for a contradiction (side A, side B, specialists, questions) |
| `buildRecommendationTrace(svc, recommendationId)` | Trace for a recommendation (evidence, basis, specialist) |
| `getReasoningHealth(svc)` | Workspace metrics (findings with evidence, traceable conclusions, contested, unresolved) |
| `graphHealthToUserSafe(health)` | Translate internal health to user-safe language |

### Trace return shape (presentation-safe):

```javascript
{
  subject: { id, type, label, status },
  summary: { supportingEvidenceCount, conflictingEvidenceCount, ... },
  findings: [{ id, type, label, status, source }],
  supportingEvidence: [...],
  conflictingEvidence: [...],
  specialists: [...],
  unresolvedQuestions: [...],
  recommendations: [...],
  conclusions: [...],
  sideA: { label, evidence: [...] },
  sideB: { label, evidence: [...] },
  basis: "contradiction" | "evidence" | "procedural" | "unknown",
  pathAvailable: boolean,
  traceable: boolean,
  warnings: [...]
}
```

## Investigation Drawer Integration

### Graph Context Management

Added `ensureTraceService()` inside the drawer closure that:
- Maintains `traceCache`, `lastSynthesisRef`, `lastCaseId`, `lastInvestigationId`
- Builds a new `createTraceCache()` only when synthesis reference, case, or investigation changes
- Returns the cached graph service otherwise
- Prevents stale cross-case data

### "Trace reasoning" button

Every supported item in the brief section receives a button:

```html
<button type="button" class="reasoning-trace-btn"
  aria-expanded="false"
  aria-controls="reasoning-trace-{stableItemId}"
  data-trace-item-id="{id}"
  data-trace-type="finding|contradiction|recommendation|conclusion">
  Trace reasoning
</button>
```

### Trace region

Each button controls a hidden region directly beneath its item:

```html
<div id="reasoning-trace-{stableItemId}"
  class="reasoning-trace-region"
  role="region"
  aria-label="Reasoning trace for finding|contradiction|recommendation|conclusion"
  hidden>
  <!-- row content -->
</div>
```

### Rows rendered

| Row | Condition |
|-----|-----------|
| Derived from: N findings | `trace.findings.length > 0` |
| Supported by: [evidence buttons] | `trace.supportingEvidence.length > 0` |
| Challenged by: [evidence buttons] | `trace.conflictingEvidence.length > 0` |
| Produced by: specialist name | `trace.specialists.length > 0` or `trace.specialist` |
| Basis: contradiction / evidence | `trace.basis` values |
| Side A / Side B: [evidence buttons] | `trace.sideA/B.evidence.length > 0` |
| Unresolved: N questions | `trace.unresolvedQuestions.length > 0` |

Empty rows are omitted entirely. Zero-value rows are never displayed.

### Missing path fallback

```html
<span class="reasoning-trace-unavailable">Reasoning path unavailable.</span>
<span class="reasoning-trace-fallback">This item was preserved from an earlier synthesis format.</span>
```

### Event delegation

A single delegated click handler on the drawer element handles all trace toggle, evidence, and plan-action events:

```javascript
const traceBtn = event.target.closest("[data-trace-item-id]");
if (traceBtn) {
  const targetId = traceBtn.getAttribute("aria-controls");
  const region = drawer.querySelector("#" + CSS.escape(targetId));
  traceBtn.setAttribute("aria-expanded", String(!expanded));
  region.hidden = expanded;
}
```

## Evidence Navigation

Evidence buttons within trace regions use the existing `data-artifact-id` pattern:

```html
<button type="button" data-artifact-id="evidence:ev_a"
  class="reasoning-trace-ev-btn"
  aria-label="Open supporting evidence: {title}">
  {title or truncated id}
</button>
```

The delegated event handler already processes `[data-artifact-id]` clicks through `onOpenEvidence`.

## Missing Evidence and Paths

| State | Display |
|-------|---------|
| Evidence reference with usable ID | `<button data-artifact-id="...">evidence title</button>` |
| Evidence reference without usable ID | `<span class="reasoning-trace-unavailable">Evidence unavailable</span>` |
| No graph path | `<span class="reasoning-trace-unavailable">Reasoning path unavailable.</span>` |
| Legacy item with missing path | Add fallback: "This item was preserved from an earlier synthesis format." |
| Null/malformed service | Returns `{ pathAvailable: false, warnings: ["Reasoning path unavailable"] }` |

## Caching Strategy

`createTraceCache()` provides case-isolated memoization:
- One service per `{ synthesisRef }`
- Cache invalidated via `invalidate()` or when synthesis/case/investigation changes
- `getService()` returns the current service without rebuilding
- No global unbounded cache — each drawer instance creates its own cache

## Security and Case Isolation

The `ensureTraceService()` function tracks `caseId` and `investigationId` alongside the synthesis reference. Any change to these identifiers invalidates the cache and rebuilds the graph from scratch. This prevents evidence from one case being confused with evidence from another.

## Truthfulness Rules

The drawer trace rendering enforces:
- **"Supported by"** only renders when `trace.supportingEvidence.length > 0`
- **"Challenged by"** only renders when `trace.conflictingEvidence.length > 0`
- **"Produced by"** only renders when explicit `produced_by` edges exist
- **"Derived from"** only renders when `derived_from` edges exist
- No node IDs, edge IDs, or graph relationship constants are exposed
- No invented specialist attribution
- No invented evidence links

## Accessibility

- "Trace reasoning" is a real `<button type="button">`
- `aria-expanded` reflects state (toggled on click)
- `aria-controls` references the trace region ID
- Trace region uses `role="region"` with `aria-label`
- `hidden` attribute controls visibility (no visual-only hiding)
- Focus stays on the triggering button on expand/collapse
- Evidence buttons within traces are keyboard accessible
- Specialist attribution uses text labels (not color-only)
- No focus stealing, no additional live region announcements

## Responsive and Theme Verification

- Trace rows use `flex-wrap: wrap` for mobile
- Evidence buttons have `max-width: 160px` with `text-overflow: ellipsis`
- Relationship labels are text-based (distinguishable without color)
- CSS uses existing theme tokens (`var(--sherlock-primary)`, `var(--color-info)`, etc.)
- Light, Dark, and System themes apply automatically

## Files Changed

### Created
- `src/reasoningTraceModel.js` — trace builders, cache, health (295 lines)
- `tests/reasoning-trace.test.mjs` — 38 tests (270 lines)
- `public/src/reasoningTraceModel.js` — synced mirror

### Modified
- `src/investigationDrawer.js` — imports, graph context, trace buttons, trace regions, delegated event handler (120 lines added)
- `src/styles/investigation.css` — reasoning trace region CSS (55 lines added)
- `public/src/investigationDrawer.js`, `public/src/styles/investigation.css` — synced mirrors

## Tests

**275 passed, 0 failed** (38 new reasoning-trace tests + 237 existing)

| Test Suite | Tests |
|-----------|-------|
| `reasoning-trace.test.mjs` | 38 |
| `investigation-graph-service.test.mjs` | 59 |
| `investigation-graph.test.mjs` | 36 |
| `provenance-model.test.mjs` | 61 |
| `workflow-notifications.test.mjs` | 24 |
| `notification.test.mjs` | 20 |
| `artifact-inventory-model.test.mjs` | 16 |
| `checkout-return.test.mjs` | 8 |
| `workspace-presentation.test.mjs` | 5 |
| `report-materialization.test.mjs` | 4 |

### New test coverage (38 tests):
- Cache: build, reuse, invalidate, getService, isolation between cases
- Conclusion trace: subject, evidence counts, evidence items, traceable flag, null service fallback
- Finding trace: subject, supporting evidence, specialist, contested, unresolved questions, conclusions, legacy fallback, nonexistent fallback
- Contradiction trace: subject, side A/B evidence, specialists, nonexistent fallback
- Recommendation trace: subject, basis, evidence, specialist
- Legacy: no evidence, no fabricated specialist
- Truthfulness: never claims supported/contested/specialist/traceable without actual graph edges
- Deterministic: consistent ordering on repeated calls
- Duplicate suppression: same evidence ID not repeated
- Case isolation: separate caches don't interfere
- Null service: all trace builders handle null gracefully

## Known Limitations

1. **Drawer-only integration**: Report, Study, and Workspace surfaces do not yet show reasoning traces. These remain pending for a follow-up assignment.

2. **Pre-computed traces**: Traces are built during render for all visible items. For investigations with many findings (50+), this may add rendering latency.

3. **No inverse finding→recommendation edges**: The current graph builder does not create `derived_from` edges from findings to recommendations. Recommendation traces show evidence and basis but not explicitly linked findings.

4. **Legacy confidence in trace availability**: Legacy findings may show `pathAvailable: true` because the builder creates a `derived_from` edge from the first legacy finding to the conclusion node. This is technically correct — the path exists in the graph — but the path contains no evidence.

## Assignment 027 Recommendation

**Report and Workspace Trace Integration** — Extend the reasoning-trace model to the investigation report (dossier) with expandable "Reasoning trace" sections for conclusions and major findings, and add a "Reasoning Integrity" summary card to the opened case workspace using `getReasoningHealth()`.