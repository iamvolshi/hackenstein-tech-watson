# Report Reasoning Trace Integration

## Executive Summary

Extended the reasoning trace explainability architecture from the Investigation Drawer (Assignment 026) into the dossier report. Added expandable "Reasoning trace" sections to conclusions, findings, contradictions, and recommendations in the report. The graph service is built once per report generation and reused for all trace construction. Cross-surface consistency verified — report traces match drawer traces for the same investigation. All 306 tests pass (31 new report trace tests).

## Report Audit

Reports are rendered live in `src/investigationNotifications.js` via `renderReport()`:
- Synthesis fetched via `getDoc(doc(db, "investigations", id, "synthesis", "latest"))`
- Sections provided by `getAvailableReportSections(synthesis)` from `reportMaterializationModel.js`
- DOM creation via `el()` helper (not template strings for structure)
- Expandable sections exist for timeline, no prior expandable trace sections
- Provenance footers already existed in findings/contradictions sections
- No graph service was previously consumed in the report

## Graph Integration

One graph service instance per report generation:

```javascript
var reportSvc = null;
if (synthesis) {
  resetGraphState();
  var graph = buildInvestigationGraph(synthesis, []);
  reportSvc = createGraphService(graph);
}
```

All trace construction reuses the same `reportSvc` throughout rendering. No redundant graph building.

## Trace Sections

| Section | Trace Added | Mechanism |
|---------|-------------|-----------|
| Conclusion | Yes | Button + region appended after conclusion box |
| Findings | Yes | Button + region per finding item in list |
| Contradictions | Yes | Button + region per contradiction item |
| Recommendations | Yes | Button + region per recommendation item |
| Summary | No | Narrative text only |
| Confidence | No | Confidence/quality display only |

Each section has a "Reasoning trace" button that toggles a hidden region:

```html
<button type="button" class="report-trace-btn"
  aria-expanded="false" aria-controls="report-trace-{id}">
  Reasoning trace
</button>
```

## Expanded Trace Content

Rows rendered from trace model data (empty rows omitted):

| Row | Source | Example |
|-----|--------|---------|
| Derived from | `trace.findings.length` | `Derived from: 2 findings` |
| Supporting evidence | `trace.supportingEvidence[]` | Evidence item badges |
| Challenged by | `trace.conflictingEvidence[]` | Conflict-style evidence badges |
| Produced by | `trace.specialists[]` / `trace.specialist` | Specialist names |
| Related recommendations | `trace.recommendations.length` | `Related recommendations: 1` |
| Open questions | `trace.unresolvedQuestions.length` | `Open questions: 1 question` |
| Based on | `trace.basis` | `Based on: Contradiction` |

## Evidence Presentation

Evidence references render as compact inline badges with evidence title/label. The report currently renders evidence as metadata-only (no interactive navigation) because the report's `openEvidence` callback is scoped to the investigation notifications root and report items do not have `data-artifact-id` navigation. Clickable evidence navigation is limited to the Investigation Drawer.

## Materialization

Reports are rendered live from synthesis documents — no separate materialization step. Trace data is computed at render time from the graph service, not stored. Historical reports without structured data continue rendering normally with `"Reasoning path unavailable."` fallbacks.

## Cross-Surface Consistency

The following values are verified to match between the Report and Investigation Drawer:

| Value | Report | Drawer |
|-------|--------|--------|
| Conclusion supporting evidence count | `buildConclusionTrace().summary.supportingEvidenceCount` | Same function |
| Finding supporting/conflicting counts | `buildFindingTrace().supportingEvidence.length` | Same function |
| Contradiction specialist count | `buildContradictionTrace().specialists.length` | Same function |
| Unresolved questions | `buildUnresolvedQuestions().length` | Same function |

All traces use the same `reasoningTraceModel.js` functions, guaranteeing consistent output.

## Accessibility

- "Reasoning trace" is a real `<button type="button">`
- Uses `aria-expanded` to reflect toggle state
- Uses `aria-controls` referencing the trace region ID
- Trace region uses `role="region"` with `aria-label`
- `hidden` attribute controls visibility
- Expanded regions are keyboard accessible
- Focus remains on the triggering button after toggle

## Responsive and Print Review

- Trace rows use `flex-wrap` for mobile wrapping
- Evidence badges have `max-width: 160px` with `text-overflow: ellipsis`
- No horizontal scrolling in trace regions
- Print rendering respects `hidden` attribute (collapsed traces remain collapsed)
- CSS uses existing theme tokens for Dark/Light/System support

## Files Changed

### Modified
- `src/investigationNotifications.js` — imports, graph service construction, trace button/region helpers, integration into conclusion and item list sections (120 lines added)
- `src/styles/reports.css` — report trace CSS (55 lines added)
- `public/src/investigationNotifications.js`, `public/src/styles/reports.css` — synced mirrors

### Created
- `tests/report-reasoning-trace.test.mjs` — 31 tests
- `docs/ui-redesign/026b-report-reasoning-trace.md` — this document

## Tests

**306 passed, 0 failed** (31 new report trace tests + 275 existing)

| Test Suite | Tests |
|-----------|-------|
| `report-reasoning-trace.test.mjs` | 31 (new) |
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

### New test coverage (31 tests):
- `createReportTrace`: conclusion, finding, contradiction, recommendation, unknown type, null service
- Conclusion trace: derived findings, evidence counts, evidence items
- Finding trace: support/challenge counts, contested flag, specialist, unresolved questions
- Contradiction trace: side A, side B, specialists
- Recommendation trace: basis, evidence, specialist
- Legacy: no evidence, safe data
- Graph health: status mapping, null handling, limited state
- Cross-surface consistency: conclusion, finding, contradiction match drawer
- Truthfulness: no unsupported evidence claim, no unattributed specialist, missing path
- Deterministic: repeated calls produce same output

## Known Limitations

1. **No clickable evidence navigation in report**: Evidence references render as non-interactive badges. The report's `openEvidence` callback is not wired into trace evidence items. Clickable evidence navigation remains limited to the Investigation Drawer.

2. **No graph health display in report**: `graphHealthToUserSafe()` is imported but not rendered in the report. Graph health is currently only available through the reasoning trace model's return values.

3. **Study integration still pending**: The Study timeline surface does not yet show reasoning traces. This remains a gap for a follow-up assignment.

## Recommended Next Assignment

**Study and Workspace Trace Integration** — Add reasoning-trace expandable sections to the Study synthesis event and add a Reasoning Integrity summary card to the opened case workspace using `getReasoningHealth()`.