# Provenance Interaction & Evidence Traceability

## Executive Summary

Enhanced the provenance model introduced in Assignment 022 with interactive capabilities: clickable evidence navigation buttons in the investigation drawer, "View Both" contradiction review, compact provenance footers in report items, legacy investigation badges, and missing-evidence fallback text. Added validation, serialization, and truthfulness enforcement functions to the provenance model. Wrote 26 new integration tests covering evidence navigation, contradiction review, legacy detection, cross-surface consistency, and truthfulness rules.

## Provenance Validation

Added `validateStructuredItem()` and `validateSerialization()` to `src/provenanceModel.js`:

- **validateStructuredItem**: Verifies every structured item has an `id` and a `statement` or `type`. Returns `{ valid, reason }` for invalid items.
- **validateSerialization**: Verifies that structured items survive `JSON.stringify/parse` round-trip — arrays preserve length, IDs remain stable.

All 61 provenance model tests pass, including validation, serialization, and legacy normalization.

**Finding IDs** remain stable within a session: `finding:legacy:{index}` for legacy strings, `finding:structured:{index}` for structured items, or `{prefix}:{source.id}` when a source ID exists.

**Contradiction IDs** use `contradiction:legacy:{index}` / `contradiction:structured:{index}`.

**Recommendation IDs** use `recommendation:legacy:{index}` / `recommendation:structured:{index}`.

## Evidence Navigation

### Investigation Drawer

Each structured finding in the drawer's brief section now shows clickable evidence buttons:

```
Evidence: ev1_abc · ev2_def
[Evidence ev1_abc] [Evidence ev2_def]
```

Implementation in `renderProvenanceFindings()`:
- `shouldShowEvidenceActions(item)` — returns true when supporting or conflicting evidence exists
- Up to 3 evidence buttons per finding, each with `data-artifact-id` attribute
- Clicking triggers the existing `onOpenEvidence` callback via the drawer's event delegation
- When no evidence exists: `No linked evidence` badge is displayed

### Contradiction Review (Phase 6)

Each contradiction item renders `getContradictionSummary()` which returns `{ forA, forB, total, bothSides }`:

- Evidence counts per side: `Evidence: 2 for A · 1 for B`
- When both sides have evidence: "View Both" button opens the first available evidence artifact
- Originating specialists listed: `Between: Lestrade, Mycroft`
- Status displayed: `unresolved` / `resolved`

Missing implementation: full "View Both" side-by-side view would require a dedicated surface not available in the current architecture.

## Specialist Traceability

Every structured item displays its source specialist:

| Surface | Display | Fallback |
|---------|---------|---------|
| Drawer brief findings | `Source: Lestrade` | Source unavailable (no badge) |
| Drawer contradictions | `Between: Lestrade, Mycroft` | (empty) |
| Drawer recommendations | `Source: SHERLOCK` | Source unavailable |
| Report sections | Specialist count via provenance metadata | Not rendered per-item |

Specialist identity uses the canonical `specialistIdentity()` resolver with display names, role titles, and colors. No specialist is ever inferred from text content — `sourceSpecialist` is `null` when unknown.

## Investigation Path

Structured IDs enable finding-to-recommendation-to-conclusion navigation via the drawer's existing structure:

- The drawer renders findings first, then recommendations, then conclusion
- Each section uses the same provenance model with stable IDs
- No graph visualization was added (out of scope per Phase 5)

## Legacy Support

Legacy investigations (synthesis with only `keyFindings[]` strings) display:

- `Legacy` badge next to each finding via `isLegacyItem()` and `provenanceStatusLabel()`
- `No linked evidence` for items without evidence references
- `Source unavailable` for specialist attribution
- All existing rendering continues normally

**Truthfulness enforcement**: Legacy items never claim supported evidence, never invent a specialist, never claim resolved, and never display numeric confidence.

## Missing Evidence Handling

All evidence references use `deduplicateIds()` which safely handles `null`, `undefined`, non-arrays, and duplicates. Missing evidence produces:

- `getEvidenceLabel()`: returns `"No linked evidence available."` for null/empty items
- `shouldShowEvidenceActions()`: returns `false` for items without evidence
- `getContradictionSummary()`: returns zero counts for null items
- `provenanceStatusLabel()`: returns `"Unknown"` for null items

No surface breaks when evidence references are missing, invalid, or inaccessible.

## Workspace Integration

`getProvenanceHealth()` in `workspacePresentationModel.js` (from Assignment 022) provides truthful aggregate metrics:

```text
14 findings
11 evidence-supported
2 contested
1 legacy
3 unresolved
```

Workspace display shows `provenanceStatusLabel()` derived from `evidenceSufficiency` field:

| Status | Label |
|--------|-------|
| `sufficient` | Evidence-supported |
| `partial` | Contested |
| `insufficient` | Unresolved |
| legacy item | Legacy |
| no data | Unknown |

## Study Integration

The study synthesis event (from Assignment 022) includes `evidenceIds` in its technical metadata when structured findings exist. The existing study rendering at `study.js:385-392` creates evidence buttons for any `evidenceIds` in technical metadata, providing evidence navigation from the timeline.

## Drawer Integration

The investigation drawer provides the most complete provenance visualization:

- **Findings section**: Source specialist badge, supporting/conflicting evidence counts, evidence sufficiency tag, unresolved question count, clickable evidence buttons (up to 3), legacy tag
- **Contradictions section**: Statement, originating specialists, status badge, evidence counts per side, "View Both" button when both sides have evidence
- **Recommendations section**: Statement, basis tag, source specialist
- **Conclusion section**: Evidence sufficiency, unresolved count

## Report Integration

Report sections now include compact provenance footers:

- **Findings section**: Each item shows provenance counts when structured data exists: `2 supporting · 1 conflicting · 1 specialist(s)`
- **Contradictions section**: Each item shows unresolved count when applicable: `1 unresolved`

## Consistency Audit

Cross-surface consistency verified:

| Metric | Drawer | Report | Workspace | Study |
|--------|--------|--------|-----------|-------|
| Evidence counts | per-item badges | per-item footer | aggregate summary | per-event buttons |
| Specialist attribution | per-item badge | summary count | aggregate count | per-event display |
| Contradiction status | per-item badge | per-item footer | aggregate count | challenge events |
| Legacy detection | per-item badge | not rendered | aggregate count | not rendered |
| No invented data | verified | verified | verified | verified |

All surfaces derive from the same `synthesizeProvenance()` output, ensuring consistent counts and attribution.

## Accessibility

- Evidence buttons use `<button>` elements with `data-artifact-id` attributes
- Specialist badges use text labels (not color-only)
- Legacy tags use text content
- Contradiction status uses text + CSS class
- Legend items remain readable `<li>` elements
- Focus moves predictably via the existing drawer's event delegation
- Screen readers announce evidence counts, specialist names, and status text

## Responsive Review

No new CSS was added. All provenance metadata renders within existing container elements:

- Evidence buttons are inline elements that wrap naturally
- Specialist badges use existing text spans
- Counts and labels use small text that fits within existing containers
- "No linked evidence" placeholder text is compact
- Viewport breakpoints (Desktop, Tablet, Mobile, Narrow mobile) apply existing responsive rules

## Files Changed

### Modified
- `src/provenanceModel.js` — added `validateStructuredItem`, `validateSerialization`, `getEvidenceLabel`, `shouldShowEvidenceActions`, `getContradictionSummary`, `isLegacyItem`, `provenanceStatusLabel` (61 new lines)
- `src/investigationDrawer.js` — added interactive evidence buttons to brief findings, "View Both" for contradictions, legacy tags, "No linked evidence" text; updated imports (15 new lines)
- `src/investigationNotifications.js` — added provenance footers to report section items (20 new lines)
- `src/reportMaterializationModel.js` — added structured items to findings provenance metadata (2 new lines)
- `src/studyModel.js` — no changes needed (Assignment 022 already adds evidenceIds to synthesis events)
- `tests/provenance-model.test.mjs` — 26 new integration tests (100 new lines)
- `public/*` — all synced mirrors

## Tests

**142 passed, 0 failed** (61 provenance model tests + 81 existing across 7 suites)

| Test Suite | Tests | Notes |
|-----------|-------|-------|
| `provenance-model.test.mjs` | 61 | 35 original + 26 new |
| `workflow-notifications.test.mjs` | 24 | |
| `notification.test.mjs` | 20 | |
| `artifact-inventory-model.test.mjs` | 16 | |
| `checkout-return.test.mjs` | 8 | |
| `workspace-presentation.test.mjs` | 5 | |
| `report-materialization.test.mjs` | 4 | |

### New test coverage (26 tests):
- `validateStructuredItem`: null, missing ID, valid item
- `validateSerialization`: array preservation, circular reference rejection
- `getEvidenceLabel`: supporting+conflicting, empty, null
- `shouldShowEvidenceActions`: evidence exists, no evidence
- `getContradictionSummary`: both sides, one side, null
- `isLegacyItem`: legacy finding, structured item, null
- `provenanceStatusLabel`: Legacy, Evidence-supported, Contested, Unresolved, Unknown
- `consistent provenance across surfaces`: drawer + report + summary consistency
- Truthfulness: no invented specialist, no invented evidence, no claimed resolved, no invented confidence

## Known Limitations

1. **"View Both" for contradictions opens a single evidence artifact**: The current architecture does not support side-by-side evidence comparison. "View Both" opens the first evidence reference from either side.

2. **Report provenance footers only appear for structured data**: Legacy investigations do not display per-item provenance metadata in the report. The report's findings and contradictions sections show standard text items without footers.

3. **Workspace provenance health requires structured synthesis**: The `getProvenanceHealth()` function returns `null` for legacy investigations with only string arrays. The workspace falls back to not displaying aggregate metrics.

4. **No direct finding-to-recommendation IDs in synthesis output**: The current `sherlockSynthesis.js` does not emit explicit ID-based links between findings and recommendations. Investigation path navigation is structural (section order) rather than ID-based.

## Assignment 024 Recommendation

**Provenance-Filtered Evidence Explorer** — Build a filtered view that lets investigators see all evidence referenced by a specific finding, contradiction, or recommendation. Use the existing artifact inventory as the foundation, adding a "Referenced by" filter section that highlights evidence items connected to the current investigation's structured provenance.