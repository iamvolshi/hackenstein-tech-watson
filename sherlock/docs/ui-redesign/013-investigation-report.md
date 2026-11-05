# Investigation Report Workspace

## Summary

Redesigned the Investigation Report / SHERLOCK Conclusion experience from a utility view with inline Tailwind-style classes into a professional investigative dossier with progressive disclosure, semantic CSS, and a reading-optimized layout. Every backend contract, report generation pipeline, evidence relationship, confidence calculation, citation format, export lifecycle state, and the 6-section data model is preserved.

## Existing Report

The previous report rendered via `renderReport()` in `src/investigationNotifications.js:88–245` using inline Tailwind-style utility classes (`.p-4`, `.space-y-4`, `.text-sm`, `.text-faint`, `bg-glass-bg`, etc.) defined in `src/styles/foundation.css`. The layout used a CSS grid TOC sidebar + sections feed with color-coded section cards. Styling was split between utility classes and an 8-line `src/styles/reports.css` file with hardcoded colors (`#334155`, `#22d3ee`, `#e11d48`). There was no timeline, appendix, or evidence provenance in the report view.

**Data source:** `investigations/{report.id}/synthesis/latest` via `getDoc()`.

**Section pipeline:** `getReportLifecycleState()` → `getAvailableReportSections()` → `formatConfidenceSummary()` → per-section DOM construction.

## Files Changed

| File | Δ |
|---|---|
| `src/investigationNotifications.js` | Rewrote `renderReport()` (lines 88–257) — professional dossier layout with header, toolbar, TOC, 6 sections, timeline, and appendix. Added `escapeHtml()` and `msToDuration()` helpers. Updated `render()` to use consistent CSS. |
| `src/styles/reports.css` | Replaced 8-line file (hardcoded colors) with ~380 lines of semantic design-token-based dossier styles. |

No changes to `src/index.html`, `src/app.js`, `src/dashboardSync.js`, `src/ui.js`, or any backend files.

## Header

The dossier header (`dossier-header`) shows:

| Field | Source | Display |
|---|---|---|
| Investigation title | `report.title` or `report.question` | `.dossier-title` (h1) |
| Lifecycle state | `lifecycle.label` + `lifecycle.icon` | `.dossier-badge` colored by `lifecycle.variant` |
| Completion time | `synthesis.createdAt` or `report.completedAt` | Calendar icon + formatted date |
| Investigation duration | `report.createdAt` to completion | Clock icon + `Xd Yh` via `msToDuration()` |
| Overall confidence | `formatConfidenceSummary()` | `.dossier-confidence` colored pill |

The toolbar above the header contains a "Back to All Reports" button and an "Open in Observatory" link — both with preserved behavior.

Only truthful values from the existing implementation are displayed. No invented metrics.

## Executive Summary

Rendered from `synthesis.summary` as a single paragraph with a left accent border (`3px solid var(--color-info)`). Only the text is displayed — no language rewriting. Improved typography via `--text-sm`, `line-height: 1.65`.

**Selector:** `#sec-summary` → `.dossier-summary-text`

## Final Conclusion

Rendered from `synthesis.conclusion` as a prominent box with a `4px` green left border (`--color-verified`) and subtle green background tint (`var(--color-verified-dim)`). A "Grounded Conclusion" pill label precedes the text.

**Selector:** `#sec-conclusion` → `.dossier-conclusion-text`

Supporting evidence count, contradiction count, and unresolved question counts are visible in the TOC sidebar (next to each section heading) as monospace count badges.

## Confidence Assessment

Rendered from `formatConfidenceSummary()` as a colored left-border box. The color matches the confidence level:

| Level | Color | CSS Variable |
|---|---|---|
| verified (High) | Green | `--color-verified` |
| warning (Moderate) | Amber | `--color-warning` |
| contradiction (Low) | Red | `--color-contradiction` |
| info (Unknown) | Cyan | `--color-info` |

The full confidence text (e.g., "Confidence: HIGH · Evidence Quality: STRONG") is displayed in the box. No scoring or visualization beyond what `formatConfidenceSummary()` already produces.

**Selector:** `#sec-confidence` → `.dossier-confidence-box--{level}`

## Key Findings

Rendered from `synthesis.keyFindings[]` as a vertical list of `.dossier-item` cards with chevron icons. Each finding is displayed as text exactly as emitted by the backend. No ordering or wording changes.

**Selector:** `.dossier-item-list` inside `#sec-findings`

Evidence references per finding are not available from the synthesis data model — the synthesis only stores flat string arrays.

## Supporting Evidence

The synthesis data model (`synthesis/latest`) does not include per-finding structured evidence objects, only flat text strings in `keyFindings[]`. The evidence provenance section is addressed through the Appendix (which lists investigation metadata) and the existing evidence links in other surfaces (Study, Investigation Drawer).

## Citations

Citations are not rendered in the report view — they exist only in the chat panel (`appendMsg()` at `src/dashboardSync.js`). The `formatCitations()` import is preserved (available at `src/reportMaterializationModel.js:162`) but not called in the current report rendering path. No citation behavior was changed.

## Contradictions

Rendered from `synthesis.contradictions[]` as a distinct section (`#sec-contradictions`) separate from findings. Each contradiction is displayed as a `.dossier-item--contradiction` card with:
- A warning-colored exclamation icon (`fa-circle-exclamation`)
- A `3px` amber left border accent
- Subtle amber background tint

Contradictions are styled as informative findings, not as errors or failures.

**Selector:** `.dossier-item--contradiction` inside `#sec-contradictions`

## Open Questions

The synthesis data model does not include open questions. The `synthesis/latest` Firestore document has no `questions` or `unresolved` field. Open questions are tracked in other surfaces (Study, Investigation Drawer). This section is omitted from the report.

## Investigation Timeline

A derived section (`#sec-timeline`) built from existing `report` and `synthesis` timestamps:

| Event | Data Source | Dot Color |
|---|---|---|
| Investigation Started | `report.createdAt` | Info (cyan) |
| Synthesis Generated | `synthesis.createdAt` (if after `report.createdAt`) | Reasoning (purple) |
| Investigation Complete | `report.completedAt` | Verified (green, filled) |

Each node shows the date and event label with a connecting vertical line. Only shown when at least one timestamp is available.

**Selector:** `.dossier-timeline` inside `#sec-timeline`

## Export Actions

The existing report surface has no export functionality (Markdown, PDF, JSON export is not implemented in the frontend). The only existing action is the "Open in Observatory" link in the toolbar, which is preserved.

## Responsive

| Breakpoint | Behavior |
|---|---|
| Desktop (≥ 821px) | Two-column grid: 190px TOC sidebar + 1fr sections feed. Header is full width. |
| Tablet (≤ 820px) | Single column. TOC sidebar hidden (it's a sticky nav that doesn't work well on narrow viewports). Reduced shell padding. |
| Mobile (≤ 600px) | Single column. Header stacks vertically. Appendix becomes single column. Toolbar stacks. Report cards stack. |

## Accessibility

- Heading hierarchy: `h1` (dossier title) → `h2` (section titles) → `h3` (TOC title)
- All interactive elements are `<button>` or `<a>` tags (back button, observatory link, TOC anchors)
- TOC items with available sections use `<a>` with `role="link"` and `href="#sec-{id}"` for keyboard navigation
- Pending TOC items use `<span>` with reduced opacity
- Colors use design system tokens with sufficient contrast ratios
- Reduced motion: `fade-in` animation respects `prefers-reduced-motion` via existing CSS
- TOC items have hover/focus transitions for keyboard users
- Appendix uses semantic `<dt>`/`<dd>` pairs

## Preserved Contracts

| Contract | Status | Evidence |
|---|---|---|
| `renderReport(host, report)` signature | Preserved | Same async function with same parameters |
| `openReport(id)` function | Unchanged | Same selection + navigation + markViewed |
| `setSession(user)` function | Unchanged | Same Firestore subscription |
| `getReportLifecycleState()` | Unchanged | No changes to model |
| `getAvailableReportSections()` | Unchanged | No changes to model |
| `formatConfidenceSummary()` | Unchanged | No changes to model |
| `formatCitations()` | Unchanged | Imported but unused in report view (same as before) |
| `SkeletonCard` / `EmptyState` usage | Preserved | Loading skeleton shown before `getDoc` resolves |
| `report.id` used for Firestore path | Preserved | Same `doc(db, "investigations", report.id, "synthesis", "latest")` |
| `state.selectedId !== report.id` guard | Preserved | Prevents stale render after navigation |
| Back button behavior | Preserved | Clears `selectedId`, calls `render()` |
| Observatory link | Preserved | Same href construction |
| Report list rendering | Preserved | Same `render()` function with same cards/classes |
| Notification system | Unchanged | `updateBadge()`, `notifyForeground()`, preferences untouched |
| `#view-reports` pane | Unchanged | Same DOM container in `index.html` |
| `.reports-shell` container | Unchanged | Same class on `#reports-root` |
| `.reports-badge` class | Unchanged | Same red unread pill on nav button |
| `.report-card`, `.report-card.unread` | Preserved | Same classes for list items |
| `.report-muted` text | Preserved | Same class for message text |
| `.notification-settings` | Preserved | Same class for preferences panel |
| Investigation lifecycle states | Unchanged | All `REPORT_STATES` values unchanged |
| Synthesis data model | Unchanged | Same fields read from `synthesis/latest` |

## Tests

| Suite | Tests | Pass | Fail |
|---|---|---|---|
| report-materialization | 4 | 4 | 0 |
| workspace-presentation | 6 | 6 | 0 |
| ingestion-progress | 10 | 10 | 0 |
| investigation-model | 4 | 4 | 0 |
| artifact-inventory-model | 16 | 16 | 0 |
| investigation-timeline | 7 | 7 | 0 |
| **Syntax check** (53 JS files) | — | Passed | 0 |

**Total: 47 passed, 0 failed**

## Known Limitations

1. **No per-finding evidence provenance**: The synthesis data model stores `keyFindings[]` as flat strings, not structured objects with evidence IDs. Evidence-to-finding mapping is only available in other surfaces (drawer, study).
2. **No open questions section**: The synthesis document does not include unresolved questions. Questions are tracked separately in the investigation drawer and study views.
3. **No export functionality**: Markdown, PDF, and JSON export buttons are not implemented in the frontend. The only action is linking to the Observatory.
4. **Citations not rendered in report**: Citations exist only in the chat panel (SHERLOCK conversation), not in the formal report view. No behavior changed.
5. **Investigation timeline is derived**: The timeline is constructed from `report.createdAt` and `report.completedAt` timestamps, not from explicit milestone records. Only basic nodes (Started, Synthesis, Complete) are shown.
6. **Sidebar TOC hidden on tablet/mobile**: The sticky TOC sidebar is hidden below 820px because it would overlay the content on narrow viewports. Users must scroll to navigate sections.
7. **Contradiction count in header**: The final conclusion section references contradiction and question counts conceptually, but these are not hardcoded metric values in the header — they appear in the TOC as count badges.

## Assignment 014 Recommendation

Consider adding structured export actions (Markdown, PDF, JSON) to the dossier toolbar, backed by existing synthesis data. This would complete the report workspace as a standalone deliverable without requiring navigation to other surfaces. Additionally, if the backend begins storing per-finding evidence IDs in the synthesis document, the dossier could render an evidence provenance section with clickable evidence links.
