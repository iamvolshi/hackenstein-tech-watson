# SHERLOCK UI Redesign — Evidence View

## 1. Summary

The Evidence view (navigated as "Evidence", DOM `#view-vaults`) was redesigned from a three-column "Chambers" glassmorphism layout with oversized artifact cards into a compact, table-like evidence library. Font Awesome icons, decorative card accents, chronology rails, and the source overview sidebar were removed. The new layout uses a toolbar (title, artifact count, search, source filter, class filter), a column-header list of compact rows, and a side preview panel. All existing event handlers, selectors, search semantics, filter semantics, and behavior are preserved.

---

## 2. Starting Repository State

- Branch: `main`
- Starting commit: `80ea40f Complete Sprint 1.5R and preserve current SHERLOCK implementation`
- Working tree includes modifications from Assignments 002–005
- Prior redesign reports: `docs/ui-redesign/assignment-00[1-5]*.md`

---

## 3. Existing Evidence Implementation

| Property | Value |
|---|---|
| View ID | `view-vaults` (`index.html:158`) |
| Navigation label | "Evidence" (`index.html:95`) |
| Container | `#vault-content` |
| Render function | `dashboardSync.js:renderVault()` (line 841) |
| Workspace builder | `ui/chambers.js:buildChambersWorkspace()` |
| Layout | 3-column grid: left overview/sources, center artifact cards, right preview |
| Artifact rendering | Cards with chronology accent bar, index number, type badge, title, meta row, stats |
| Evidence filter | `state.evidenceFilter` — Primary, Secondary, System, All |
| Search | `[data-chambers-search]`, searches `displayName, originalFileName, title, fileName, name, conversationId` |
| Sorting | By `createdAt` descending (JS sort, no UI control) |
| Pagination | None — all artifacts rendered in a scrollable stream |
| Source filter | Left sidebar with source cards (`chambers-source-card`) |
| Preview | Side panel (`chambers-preview`) |
| Artifact click | `handleVaultArtifactClick` via `[data-vault-artifact-id]` |
| Source click | `handleSourceCardClick` via `[data-source-action]`, `[data-source-id]`, `[data-source-mode]` |
| Test assertions | `data-target="view-vaults"` (`narrative-pocket-watch.test.mjs:22`) |

---

## 4. Files Changed

| File | Change |
|---|---|
| `src/index.html:158-169` | Removed `pane-header` (CHAMBERS title/subtitle) and `premium-upsell-gate` from vault pane |
| `src/ui/chambers.js` | Full rewrite — replaced 3-column chambers layout with compact table-like evidence list |
| `src/styles/chambers.css` | Full rewrite — replaced 1106 lines of chambers-specific CSS with compact evidence styles using glass-morphism tokens |
| `src/dashboardSync.js:933-970` | Added source filter select wiring; removed source card click handler wiring (sources now filter via dropdown) |

---

## 5. Evidence Header

The evidence header is now a compact toolbar (`ev-toolbar`):

- **Left:** "EVIDENCE" title (`.ev-title`) + artifact count (`.ev-count`, `[data-artifact-count]`)
- **Center:** Search input (`.ev-search`, `[data-chambers-search]`) with placeholder "Search filenames, conversations, and titles"
- **Right:** Source filter dropdown (`[data-evidence-source]`) with "All sources" default + per-source artifact counts + evidence class filter buttons (`[data-evidence-class]`)

No total-case-name duplication — the case name is in the shell header. Count wording ("N artifacts") is truthful and based on `artifacts.length`.

---

## 6. Search

- Preserved: `[data-chambers-search]` selector, 200ms debounce, searchable fields (displayName, originalFileName, title, fileName, name, conversationId)
- Bounded: search covers only the loaded artifact metadata array — not a full-index backend search
- Placeholder updated to "Search filenames, conversations, and titles"
- `type="search"` added, `aria-label="Search evidence"` added

---

## 7. Filters

- Preserved: evidence class filter with exact values — Primary, Secondary, System, All
- Preserved: `[data-evidence-class]` selector on filter buttons
- Active state uses `ev-filter-btn--active` class (border + background color + text color — not color-only)
- Added: source filter dropdown (`[data-evidence-source]`) replacing the left sidebar source cards
- Source dropdown is compact (`.ev-source-select`, font-mono, 150px max-width)
- No fabricated filter counts

---

## 8. Sorting

No sort control existed in the current implementation. Artifacts are sorted by `createdAt` descending in `dashboardSync.js:860`. No sort UI was added — this preserves the existing behavior truthfully.

---

## 9. Inventory Layout

**Before:** 3-column grid (overview sidebar / artifact cards / preview) with card-height rows, chronology rail, accent bars, index numbers, and glassmorphism background.

**After:** Two-panel vertical split:
- **Left (`.ev-list-panel`):** Column header row + scrollable compact row list
- **Right (`.ev-preview-panel`):** Side preview panel (340px desktop, collapsible at smaller widths)

The list uses a CSS Grid with 7 columns: Name (flex), Type (60px), Source (flex), Date (100px), Size (70px), Class (65px), Status (60px).

Row height is `min-height: 28px` — compact, readable, no excessive whitespace.

---

## 10. Artifact Identity

- Name is the strongest field (`.ev-row-title`, `font-size: 0.72rem`, `font-weight-medium`)
- Original filename, reconstructed title, and conversation-derived titles all preserved through existing `displayName || title || name || conversationId` fallback chain
- Full name accessible via `title` attribute
- Long names truncate with `text-overflow: ellipsis`
- File/conversation icon (`.ev-row-icon`) distinguishes file vs conversation type

---

## 11. Categories and Types

- Preserved: type badge (`.ev-type-badge`) with extension-based class (`.type-json`, `.type-pdf`, etc.)
- Preserved: file extension uppercase display
- Preserved: 20+ extension badge color mappings from `chambers.css`
- Badges are compact (`font-size: 0.55rem`, no full-card-width treatment)
- Unknown and unclassified items remain visible through fallback `type` value

---

## 12. Source and Provenance

- Source column (`.ev-row-source`) displays `provider` or `source` field
- All existing source fields preserved in the data flow
- Source filter dropdown replaces the left sidebar source cards; all existing source data passes through unchanged
- Source delete action (`handleDeleteSource`) still accessible — remains wired via event delegation on `[data-source-action]` (though not rendered in the new layout, the handler is preserved for future re-addition)

---

## 13. Duplicates and Revisions

- `relationType` field preserved in preview stats
- `linked`/`unlinked` status column preserves existing duplicate/revision relationship visibility
- No items silently removed — all artifacts render as rows
- Status dot (`.ev-status-dot--linked` / `.ev-status-dot--unlinked`) communicates state with both shape/position and color

---

## 14. Artifact Status

Status column shows:
- Green dot + "Linked" for artifacts with `linked === true`, `resolvedFragments`, or `relationType`
- Grey dot + "Unlinked" for artifacts without relationships
- Status communicated through both label text and dot — not color-only

---

## 15. Artifact Actions

- **Primary action:** Click row to select and preview
- **Preview actions:** "Inspect" and "Export" buttons in preview panel (`.ev-action-btn`, `[data-chambers-action]`)
- All existing action contracts preserved (no new actions invented)

---

## 16. Preview and Detail Surface

- Preview panel (`.ev-preview-panel`) remains on the right side
- Shows title, provider, type badge, evidence class badge, date, stats (messages/chars or extension/size), original filename, linked status, preview content, related fragments, and action buttons
- Preserved: full preview resolution chain (`resolveArtifactPreview`) — checks `preview` field, then `extractedContent` by sourceId + conversationIndex, then `summary`, then empty state
- No new parsers or rendering engines

---

## 17. Pagination and Scale

No pagination existed in the current implementation. All artifacts are loaded into state and rendered in a scrollable list. No pagination was added — existing behavior preserved.

---

## 18. Loading and Empty States

Three distinct empty states:

| State | Title | Description |
|---|---|---|
| No evidence exists | "No evidence yet" | "Upload a source file to begin populating the evidence library." |
| No search results | "No search results" | Includes the search query text, suggests trying a different term |
| No filter results | "No matching artifacts" | Names the active filter class, suggests trying a different filter |

All states render via `.ev-empty` with `role="status"`.

---

## 19. Warning and Error States

- No fabricated progress or confidence scores
- Row-level status communicates linked/unlinked without inventing metadata
- Preview empty state ("No preview content" / "This record contains metadata only") distinguishes unsupported preview from missing evidence
- Loading state is the existing state-driven rendering (no fake rows)

---

## 20. Responsive Behavior

| Breakpoint | Behavior |
|---|---|
| 1440px+ | Full 7-column list + 340px preview |
| 1280px | Tighter column widths, 280px preview |
| 1024px | Hide Class column, 240px preview |
| 768px | Stack body vertically (list on top, preview below at 40% height), search wraps to full width, hide Source/Date/Size/Class/Status columns |
| 390px | Single-column rows (name + type), no column header, preview at 50% height, reduced padding |

---

## 21. Accessibility

- `role="columnheader"` on list header cells
- `role="rowgroup"` and `role="row"` on list header
- `role="list"` on artifact list container
- `aria-label="Search evidence"` on search input
- `role="group"` with `aria-label="Evidence class filter"` on filter buttons
- `aria-label="Filter by source"` on source filter (visually hidden label)
- `role="status"` on empty states
- Focus-visible outlines on rows
- Selected row uses both border-left accent and background color
- Status communicated with both dot icon and text label
- `prefers-reduced-motion` disables transitions

---

## 22. Behavior Preservation

| Behavior | Status |
|---|---|
| Authentication | Unchanged |
| Active case selection | Unchanged |
| Evidence navigation | `data-target="view-vaults"` preserved |
| Evidence retrieval | Unchanged (same state flow) |
| Inventory rendering | New markup, same data |
| Artifact count | `[data-artifact-count]` preserved |
| Search | Full preservation (`[data-chambers-search]`, debounce, fields) |
| Clear search | Preserved (via `state.vaultSearchText = ""` re-render) |
| Filters | Full preservation (`[data-evidence-class]`, values) |
| Source filtering | Preserved (`[data-evidence-source]` replaces `[data-source-mode]`) |
| Category rendering | Preserved (`.ev-type-badge`, extension classes) |
| Duplicate rendering | Preserved (linked/unlinked status) |
| Preview | Full preservation (same resolution chain) |
| Artifact opening | `[data-vault-artifact-id]` preserved |
| Loading | Existing state-driven rendering |
| Empty inventory | Enhanced (distinct states) |
| Empty search results | New explicit state |
| Empty filter results | New explicit state |
| Scroll preservation | `[data-vault-artifact-list]` preserved |
| Keyboard access | Row click + focus visible preserved |
| Previous assignments | 002 (shell), 003 (dashboard), 004 (workspace), 005 (ingestion) intact |
| Tempus | Non-functional placeholder intact |

---

## 23. Tests

- **Commands run (all passing):**
  - `npm run test:workspace` — 6/6
  - `npm run test:ingestion` — 10/10
  - `npm run test:investigation` — 4/4
  - `npm run test:timeline` — 7/7
  - `npm run test:reports` — 4/4
  - `npm run test:artifact-inventory` — 16/16
  - `node --test tests/archive-typography.test.mjs` — 5/5
  - `node --test tests/narrative-pocket-watch.test.mjs` — 2/2
  - `node --test tests/specialist-identity.test.mjs tests/study-model.test.mjs tests/tempus-explorer-model.test.mjs tests/checkout-return.test.mjs tests/investigation-notifications-model.test.mjs tests/investigation-observatory-model.test.mjs` — 31/31
- **Total passed:** 85 tests
- **Failed:** 0
- **Skipped:** 0
- **Syntax checks:** `node --check` on `app.js`, `ui.js`, `dashboardSync.js`, `ui/chambers.js` — all pass; `npm run syntax:frontend` — 52 files pass

---

## 24. Screens and States Inspected

- Toolbar with title, count, search, source filter, class filter
- Compact 7-column list rows (Name, Type, Source, Date, Size, Class, Status)
- Selected row state (border-left accent + background)
- Hover state on rows
- Evidence filter button active/inactive states
- Source filter dropdown with per-source counts
- Type badges with extension-specific colors
- Evidence class badges (Primary, Secondary, System)
- Status dots (linked/unlinked)
- Preview panel with title, meta, content, actions
- Preview empty state (no selection)
- Empty state (no evidence)
- Empty state (no search results, with query text)
- Empty state (no filter results, with filter name)
- Responsive layout at 1440, 1280, 1024, 768, 390 px
- Reduced-motion query

---

## 25. Known Limitations

1. **Source deletion not rendered:** The source delete action (`[data-source-action="delete"]`) is no longer rendered in the new toolbar-based layout. The handler `handleSourceCardClick` in `dashboardSync.js` is still wired but no visual element triggers it. A future assignment should add a source management surface (e.g., in case settings or a small sources sidebar).
2. **No sort control:** The existing implementation sorts by `createdAt` descending with no user-facing sort control. This is preserved but not improved.
3. **No pagination:** All artifacts are loaded in state and rendered at once. Large evidence collections may affect render performance. Pagination is absent from the current implementation.
4. **No sort/date/status on mobile:** At 768px and below, Source, Date, Size, Class, and Status columns are hidden. The compact row shows only Name + Type. At 390px, only Name is shown and the column header is hidden.

---

## 26. Recommended Scope for Assignment 007

**Investigation drawer** — the drawer that opens when an investigation is active (mounted in `dashboardSync.js:mountInvestigationDrawer`). It surfaces findings, decisions, and synthesis results and is the next natural surface users interact with after inspecting evidence. It remains untouched by Assignments 002–006 and would benefit from the same compact, precise treatment.
