# SHERLOCK — Assignment Log

## Assignment 037 — Three-Workspace Architecture

**Date:** 2026-07-24
**Commit:** `c931a1a`
**Title:** Three-Workspace Architecture with Tabbed Navigation

### Workspaces Created

| Workspace | Tabs |
|-----------|------|
| CASE | Summary (dashboard+dropzone+console), Ingestion, Inventory |
| INVESTIGATION | Overview (Observatory), Decision Ledger, Evidence, Timeline |
| RESULTS | Summary, Reports, Export, Archive |

Tools remain standalone: TEMPUS Explorer, Study.

### Files Changed

- `src/navigation.js` — Rewritten with `switchWorkspace()`, `setActiveTab()`, exported helpers
- `src/app.js` — `VIEW_ROUTE_MAP` for old view IDs → workspace+tab routing
- `src/index.html` — New nav buttons with `data-workspace`, workspace panes with tabs
- `src/styles/foundation.css` — Workspace pane, tab bar, tab, empty state styles
- `tests/navigation.test.mjs` — 32 tests for workspace structure, ARIA, composition

### Tests

- 32 navigation tests, all passing
- 50 decision ledger tests, all passing

### Known Limitations

- Browser visual QA not yet performed
- Legacy handlers from Assignment 036 not yet audited

---

## Assignment 038 — Three-Workspace Browser QA & Legacy Navigation Cleanup

**Date:** 2026-07-24
**Commit:** (pending)
**Title:** Validate three-workspace navigation

### Summary

Browser validation, legacy handler cleanup, route compatibility, DOM audit, accessibility verification, mobile responsive fixes, and documentation for the three-workspace architecture.

### Legacy Handlers Found and Fixed

| Handler | File | Issue | Fix |
|---------|------|-------|-----|
| `data-target="view-reports"` navButton | `app.js:153` | Null reference — no such button | Changed to `[data-tab="res-reports"]` |
| `data-target="view-artifact-inventory"` click | `app.js:220` | Dead handler — button removed | Removed |
| `data-target="view-decision-ledger"` click | `app.js:223` | Dead handler — button removed | Removed |
| `[data-target="view-vaults"]?.click()` ×3 | `dashboardSync.js` | No such button — evidence tab | Replaced with `window.__sherlockActivateWorkspace?.("view-vaults")` |
| `data-target` query in handleNav | `dashboardEnhancer.js:261` | No matching button for `view-study`/`view-reports` | Replaced with `window.__sherlockActivateWorkspace?.()` |
| `#view-chronos` CSS selectors ×47 | `chronos.css` | Element no longer exists — content moved to `#tab-inv-timeline` | Replaced all `#view-chronos` with `#tab-inv-timeline` |
| `data-active-view="view-chronos"` ×4 | `chronos.css` | Active view is now `workspace-investigation` | Updated selectors |

### Route Mappings Verified

All 11 workspace routes + 2 tool routes verified:

| Legacy View | Workspace | Tab |
|-------------|-----------|-----|
| view-dashboard | CASE | Summary |
| view-dropzone | CASE | Summary |
| view-console | CASE | Summary |
| view-artifact-inventory | CASE | Inventory |
| view-observatory | INVESTIGATION | Overview |
| view-decision-ledger | INVESTIGATION | Decision Ledger |
| view-vaults | INVESTIGATION | Evidence |
| view-chronos | INVESTIGATION | Timeline |
| view-reports | RESULTS | Reports |
| view-export | RESULTS | Export |
| view-archive | RESULTS | Archive |
| view-tempus | Tools | (standalone) |
| view-study | Tools | (standalone) |

### DOM Audit

- 83 unique element IDs — zero duplicates
- 11 data-tab buttons — all have matching tab-pane divs
- 11 aria-controls attributes — all resolve to existing elements

### Listener Lifecycle Audit

All 6 panels with Firestore subscriptions properly teardown:

| Panel | Subscriptions | Cleanup | Duplicate Risk |
|-------|--------------|---------|----------------|
| Decision Ledger | 4 (3 collections + 1 doc) | `stopStreams()` | Low (online/offline listeners accumulate) |
| Investigation Notifications | 1 | `state.unsubscribe?.()` | Low |
| Observatory | 0 (one-shot fetches) | N/A | None |
| Study | 17 | `stop()` | Medium (heavy teardown/recreate) |
| Dashboard Sync | 12+ | `tearDown()` | Medium (multiple call sites) |
| Artifact Inventory | 3 | Explicit cleanup | Low |

No duplicate listener risk introduced by workspace/tab switching.

### Accessibility

- Workspace buttons: keyboard accessible with nav-link class
- Tabs: role=tab, aria-selected, aria-controls pointing to existing tab-panes
- Tab panels: role=tabpanel
- Active tab: is-active class + aria-selected="true"
- Focus management: pane focus on activation via requestAnimationFrame

### Mobile Responsive

Added responsive styles at 768px and 390px breakpoints:
- Workspace tab bar: overflow-x:auto with hidden scrollbar
- Tabs: smaller padding and font-size
- Tab panes: reduced padding
- Empty states: reduced padding

### Tests Added

`tests/workspace-routing.test.mjs` — 32 tests covering:
- VIEW_ROUTE_MAP completeness (11 routes)
- Legacy view reachability
- Tool button data-target retention
- No dead data-target references
- Workspace structure
- Tab pane ID convention
- Hidden pane preservation
- ARIA relationships
- navigation.js exports
- CSS selector correctness

### Test Results

- 32 navigation tests: PASS
- 32 workspace routing tests: PASS
- 50 decision ledger tests: PASS
- **114 total tests, all passing**

### Files Modified

- `src/app.js` — Removed dead handlers, added window.__sherlockActivateWorkspace
- `src/dashboardSync.js` — Replaced 3 dead data-target clicks
- `src/dashboardEnhancer.js` — Replaced dead data-target query
- `src/styles/chronos.css` — Replaced 47 #view-chronos selectors
- `src/styles/foundation.css` — Added mobile responsive tab bar styles
- `tests/workspace-routing.test.mjs` — New: 32 routing and legacy compat tests

### Known Limitations

- Browser visual QA requires manual testing
- decisionLedger.js: online/offline event listeners accumulate on investigation switch (pre-existing)
- study.js: 17 Firestore subscriptions per investigation (pre-existing, heavy but correct)
- dashboardSync.js: subscribeToData() called from multiple sites (pre-existing, safe but wasteful)

### Follow-up Work

- Assignment 039: Results Summary / Investigation Conclusion Surface
