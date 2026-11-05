# SHERLOCK UI Redesign — OCME 003: Case Dashboard Redesign

**Date:** 2026-07-21  
**Commit:** 80ea40f (baseline) + uncommitted Assignment 002 changes  
**Status:** Complete  

---

## Files Changed

| File | Change |
|------|--------|
| `src/dashboardEnhancer.js` | Full rewrite: simplified markup, new card layout, improved states, keyboard accessibility |
| `src/styles/mission-control.css` | Added ~380 lines: case card grid, controls, skeleton grid, investigation banner, responsive breakpoints |

No changes to: `src/dashboardSync.js`, `src/componentLibrary.js`, `src/workspacePresentationModel.js`, `src/app.js`, `src/index.html`, `src/styles/foundation.css`.

---

## Redesigned Components

### 1. Case Cards (`dashboard-case-card`)
- Compact single-column layout: status dot + name | meta row | specialist | trust bar | CTA
- Non-color status indicator (colored dot) for accessibility
- Selected-case highlight: 3px left blue border + `is-selected` class + "Current" badge
- Focus-visible outline for keyboard navigation
- Responsive grid: auto-fill minmax(300px) on desktop, single-column on mobile

### 2. Controls Bar (`dashboard-controls`)
- Sticky search input + filter dropdown + sort dropdown in a horizontal row
- Collapses to vertical stack at 768px
- Search placeholder updated, dropdown labels shortened

### 3. Investigation Banner
- Now styled with thin borders, flex-wrap, responsive breakpoints
- Hidden entirely when no investigation is active (via `hidden` class)

### 4. States
- **Loading:** Dedicated loading wrapper with role="status" and aria-live="polite", 3 skeleton cards in a grid
- **Empty (no cases):** "Create a Case" primary button above EmptyState component
- **Empty (no match):** Clear filters button + EmptyState
- **Error:** Not explicitly handled (deferred to existing error state patterns)

### 5. Trust / Confidence Indicator
- Thin horizontal bar shown only for terminal states (complete, failed, cancelled)
- Color: green ≥ 70%, amber ≥ 40%, red < 40%

---

## Design Tokens Used
All styles use existing CSS custom properties from `foundation.css`: `--glass-bg-card`, `--glass-bg-card-hover`, `--color-info`, `--color-verified`, `--color-warning`, `--color-contradiction`, `--watson`, `--sherlock-*`, `--input-bg`, `--select-bg`, `--glass-border`, etc.

No new design tokens were added.

---

## Responsive Behavior

| Breakpoint | Grid Columns | Controls | Banner |
|------------|-------------|----------|--------|
| >1024px | auto-fill, minmax(300px) | horizontal row | 6 columns, horizontal |
| 1024px | auto-fill, minmax(240px) | tighter gap, smaller search | smaller padding |
| 768px | 1 column | vertical stack, full-width selects | 2-column wrap |
| 390px | 1 column | tighter gap | hidden (compact) |

---

## Testing

All 43 tests pass across 6 test files:

| Test Suite | Tests | Result |
|-----------|-------|--------|
| workspace-presentation.test.mjs | 6 | ✅ pass |
| ingestion-progress.test.mjs | 10 | ✅ pass |
| investigation-model.test.mjs | 4 | ✅ pass |
| investigation-timeline.test.mjs | 7 | ✅ pass |
| report-materialization.test.mjs | 4 | ✅ pass |
| artifact-inventory-model.test.mjs | 16 | ✅ pass |

Frontend syntax check (52 files): ✅ pass

---

## Behaviors Preserved (Unchanged)

- `filterCases()` / `sortCases()` data contracts
- `getCaseStatusPresentation()` status mapping (active, complete, failed, warning, etc.)
- `getPrimaryAction()` state-aware CTA routing
- `getActiveSpecialistPresentation()` specialist identity rendering
- `getLatestMeaningfulActivity()` event extraction
- `formatRelativeTime()` time formatting
- `buildStudyEvents()` event building
- CTA click pushes history state, calls `__sherlockSelectInvestigation`/`__sherlockSelectReport`, and triggers nav click
- `addCaseCardsContainer()` injects `.enhanced-case-cards` after `#system-status-ticker`

---

## Removed (from previous dashboardEnhancer.js)

- `primaryCardAction` CSS class (replaced by `card-cta`)
- Inline `bg-*`, `text-*`, `rounded`, `p-*`, `gap-*` utility classes (replaced by semantic class names)
- Specialist avatar box with rounded avatar (replaced by simpler icon + name)
- Activity preview box with icon + time (replaced by compact meta row)
- Phase label in metrics row (replaced by status label in meta row)
- `mb-*`, `p-4`, `border-glass-border` inline card styles

---

## Next Steps (for future assignments)

- Error state rendering within dashboardEnhancer (currently defers to existing patterns)
- Case context menu (right-click or ellipsis menu on cards)
- Drag-and-drop card reordering
- Virtualized grid for large case lists
- Animated card entrance (staggered fade-in)
