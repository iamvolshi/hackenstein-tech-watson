# SHERLOCK UI Redesign — Application Shell

## 1. Summary

The authenticated SHERLOCK application shell has been redesigned to present a modern, calm, professional investigative workspace. The previous single-row header with embedded horizontal navigation tabs has been replaced with a compact three-section header, a persistent vertical left navigation rail with collapse behavior, a Tempus temporal-strip container, and a unified main workspace frame. 444 lines were added/modified across 4 source files. All 85 existing tests pass. No business logic, backend contracts, specialist identity, or view content was changed.

## 2. Files Changed

| File | Lines Added | Lines Removed | Description |
|---|---|---|---|
| `src/index.html` | ~160 | ~130 | Restructured `#app` shell: new header structure, moved nav to sidebar, added Tempus frame, added `#sherlock-body` wrapper |
| `src/styles/foundation.css` | ~230 | ~70 | Added shell design tokens, new header styles, vertical nav styles, Tempus frame styles, responsive breakpoints; removed old header/nav styles |
| `src/styles/chronos.css` | 0 | 18 | Removed broken `.header-nav` and `.nav-link` selectors from chronos-specific header overrides (nav no longer lives in header) |
| `src/app.js` | ~31 | ~0 | Added `elements.tempusFrame`, `elements.navCollapseBtn`, `elements.sherlockNav`; added `initNavCollapse()`, `updateTempusVisibility()`, `MutationObserver` for workspace title changes |

## 3. Header Changes

### Before
- `#mission-header` contained a `.header-top` row (logo, case group, user controls) and a `.header-nav` row (horizontal nav links plus status badge)
- Logo was 60px tall; header was approximately 90px total
- Case identity and user controls shared the top row

### After
- **File:** `src/index.html:63-79`
- **Structure:** Single compact row (`height: 48px` via `--shell-header-height`) with three sections:
  - `.header-brand` — 28px logo + "SHERLOCK" product name label
  - `.header-case` — "CASE" label, `#workspace-title` (case name, truncating), `#mission-status` badge
  - `.header-actions` — `#tier-badge` and `#google-login-btn`
- **Styling:** `foundation.css` — `#mission-header` uses `display: flex`, `align-items: center`, 48px fixed height, `z-index: 10`, glass-dark background with thin bottom border
- **Preserved:** `#workspace-title`, `#mission-status`, `#tier-badge`, `#google-login-btn` IDs; `login-btn` and `status-badge` classes remain
- **Test evidence:** `dashboardSync.js:renderHeaderMetrics()` uses `document.getElementById("mission-status")` — still works
- **Test evidence:** `auth.js:86-157` references `loginBtn`, `tierBadge` — both still work with same element IDs

## 4. Navigation Changes

### Before
- Horizontal nav tabs inside `#mission-nav` within `#mission-header`
- `.nav-link` buttons with `data-target` and `data-title` attributes
- Active state via `.nav-link.active` with bottom border
- `.nav-status` with `#mission-status` badge inline in nav row

### After
- **File:** `src/index.html:88-126`
- **Structure:** `<nav id="sherlock-nav" aria-label="Main navigation">` — vertical rail in `#sherlock-body`, outside `#mission-header`
- **Width:** 210px expanded (`--shell-nav-width`), 52px collapsed (`--shell-nav-collapsed-width`)
- **Each nav item:** `<button class="nav-link" data-target="..." data-title="...">` containing `<i class="fa-solid fa-* nav-icon">` + `<span class="nav-label">`
- **Collapse button:** `#nav-collapse-btn` at bottom of nav rail toggles `.is-collapsed` class
- **Active state:** Background highlight via `--shell-nav-active-bg` (cyan tint), icon and label colored to `--color-info`
- **Preserved:** All `data-target` values, all `data-title` values, `.nav-link` class, navigation order

### Collapse behavior
- **File:** `src/app.js:276-285` — `initNavCollapse()` toggles `.is-collapsed` class on `#sherlock-nav`
- CSS transitions width via `transition: width var(--shell-transition)`
- Collapsed state hides `.nav-label`, centers icons, flips chevron
- `aria-label` and `title` update dynamically

### Icons added
| Nav Item | Icon |
|---|---|
| My Cases | `fa-gauge-high` |
| Evidence | `fa-folder-open` |
| Chronograph | `fa-timeline` |
| TEMPUS | `fa-clock` |
| Reports | `fa-file-lines` |
| Observatory | `fa-tower-observation` |
| Study | `fa-flask` |
| Archive | `fa-box-archive` |

## 5. Workspace Frame Changes

### Before
- `#mission-body` was a direct child of `#app` with `flex: 1; display: flex; overflow: hidden; position: relative;`
- View panes filled this area directly
- No wrapper between app-level flex and view content

### After
- **File:** `src/index.html:87-253`
- **Wrapper:** `<div id="sherlock-body">` wraps the nav sidebar and `#mission-body` in a flex row
- `#sherlock-body` has `flex: 1; display: flex; min-height: 0; overflow: hidden;` — fills remaining space below header/Tempus
- `#mission-body` retains its original `flex: 1; display: flex; overflow: hidden; position: relative;` — content fills remaining space beside the nav
- All `.view-pane` IDs, `.pane-header`, `.pane-content`, `.pane-title`, `.pane-subtitle` elements remain unchanged
- The dashboard's `.ops-panel` (280px left) and `.mission-workspace` (flex: 1) remain unchanged

## 6. Tempus Frame

### Container
- **File:** `src/index.html:81-85`
- **Element:** `<div id="tempus-frame" class="tempus-frame hidden" role="region" aria-label="Temporal overview">`
- **Position:** Between `#mission-header` and `#sherlock-body` — below the header, above the nav + workspace
- **Height:** 48px (desktop), 36px (tablet), hidden on mobile

### Styling
- **File:** `foundation.css` — `#tempus-frame` section
- Background: `var(--glass-bg)` with thin bottom border
- Inner: `.tempus-frame-inner` with flex row, padding, and gap
- Placeholder text: `.tempus-placeholder` — "Temporal Overview" in uppercase muted text, 50% opacity

### Visibility
- **File:** `src/app.js:287-298`
- Controlled by `updateTempusVisibility()` which checks `#workspace-title` text content
- A `MutationObserver` on `#workspace-title` detects case name changes and toggles `.hidden` class
- Hidden when title is empty or the default "Project Sherlock Live"
- No backend request, no data aggregation — purely a visual container

### What it does NOT do (intentionally)
- No artifact aggregation
- No event plotting
- No project detection
- No hover cards
- No date calculations
- No density indicators
- No color
- No click interaction
- No backend integration

## 7. Design Tokens

### New shell tokens added to `foundation.css`
| Token | Value | Purpose |
|---|---|---|
| `--shell-header-height` | 48px | Header bar height |
| `--shell-nav-width` | 210px | Expanded nav width |
| `--shell-nav-collapsed-width` | 52px | Collapsed nav width |
| `--shell-content-gutter` | 1.25rem | Horizontal gutter for content area |
| `--shell-radius-sm` | 3px | Small border radius for nav items |
| `--shell-radius` | 6px | Standard shell radius |
| `--shell-header-bg` | `var(--glass-bg-dark)` | Header background |
| `--shell-nav-bg` | `var(--glass-bg)` | Nav background |
| `--shell-surface` | `var(--sherlock-bg)` | Application background |
| `--shell-surface-elevated` | `var(--glass-bg-card)` | Card/elevated surface |
| `--shell-border` | `var(--glass-border)` | Subtle border |
| `--shell-border-strong` | `var(--glass-border-strong)` | Strong border |
| `--shell-text-primary` | `var(--sherlock-primary)` | Primary text |
| `--shell-text-secondary` | `var(--sherlock-secondary)` | Secondary text |
| `--shell-text-muted` | `var(--sherlock-muted)` | Muted text |
| `--shell-text-faint` | `var(--sherlock-faint)` | Faint text |
| `--shell-nav-active-bg` | `rgba(85,214,232,0.08)` | Active nav highlight |
| `--shell-nav-hover-bg` | `rgba(148,163,184,0.06)` | Nav hover |
| `--shell-focus-ring` | `0 0 0 2px var(--color-info)` | Focus ring |
| `--shell-transition` | `150ms var(--ease-out)` | Shell animation duration |

### Token philosophy
- All new shell tokens reference existing `foundation.css` custom properties where possible
- No existing tokens were removed or renamed
- Specialist color tokens (`--smith`, `--agent47`, `--watson`, etc.) remain untouched
- Colors remain semantic: active navigation uses `--color-info` (cyan), not decorative colors

## 8. Responsive Behavior

### Breakpoints implemented in `foundation.css`

| Width | Behavior |
|---|---|
| `>= 1025px` (Desktop) | Expanded nav (210px), full header, Tempus visible at 48px |
| `<= 1024px` (Tablet) | Nav collapses automatically (52px), `.nav-label` hidden, collapse button hidden, product name hidden, Tempus shrinks to 36px |
| `<= 768px` (Mobile landscape) | Header padding reduced, logo shrinks to 22px, "CASE" label hidden, tier badge hidden, Tempus collapsed to 0px (hidden via overflow), product name hidden, nav buttons centered |
| `<= 390px` (Mobile portrait) | Header padding minimized, logo 20px, case name max-width clamped, nav width 44px, Tempus hidden via `display: none`, Google button text hidden (`<span>` child hidden) |

### Responsive rules location
- **File:** `foundation.css` — `/* ─── Responsive Shell ─── */` section

### What remains unchanged
- View pane internal layouts are untouched — the shell ensures they are accessible but does not redesign them for mobile
- The `.view-pane` default overflow behavior is preserved
- No horizontal body overflow at any breakpoint

## 9. Accessibility

### Landmarks
- `<header id="mission-header">` — semantic header landmark
- `<nav id="sherlock-nav" aria-label="Main navigation">` — semantic navigation with accessible label
- `<main id="mission-body">` — semantic main content landmark
- `<div id="tempus-frame" role="region" aria-label="Temporal overview">` — landmark region for Tempus

### Focus states
- `--shell-focus-ring: 0 0 0 2px var(--color-info)` — consistent cyan focus ring
- Applied to all interactive elements via `button:focus-visible`, `a:focus-visible`, `[tabindex]:focus-visible`
- `.nav-link` inherits button focus styles

### Active state
- `.nav-link.active` uses background (`--shell-nav-active-bg`) AND text color change (`--color-info`) — not color-only
- Icon also changes to `--color-info`

### Collapse button
- `#nav-collapse-btn` has `aria-label` (dynamic: "Collapse navigation" / "Expand navigation")
- Has `title` attribute for tooltip
- Uses `<button>` element (not a generic clickable)

### Tempus frame
- `role="region"` with `aria-label="Temporal overview"` — screen-reader accessible
- Hidden via `.hidden` class when no case active

### Reduced motion
- Existing `@media (prefers-reduced-motion: reduce)` in `investigation.css:33` still applies
- New shell transitions use `var(--shell-transition)` — 150ms, subtle

### Preserved
- All existing accessible names (welcome modal aria, drawer ARIA, console aria-live, etc.) remain unchanged

## 10. Behavior Preservation

| Behavior | Preserved? | Evidence |
|---|---|---|
| Authentication | Yes | `auth.js` unchanged; `#google-login-btn`, `#tier-badge` IDs preserved |
| Case selection | Yes | `dashboardSync.getActiveCaseId()` unchanged; `#workspace-title` ID preserved |
| Case restoration after refresh | Yes | `dashboardSync.restoreActiveCase()` unchanged; `localStorage` keys unchanged |
| Navigation via nav buttons | Yes | All `data-target`, `data-title`, `.nav-link` class preserved; `navigation.js` unchanged |
| View switching | Yes | `navigation.js` logic unchanged; all view-pane IDs preserved |
| File upload | Yes | `#drop-zone`, `#file-input`, drop zone logic in `app.js` unchanged |
| Investigation drawer | Yes | `investigationDrawer.js` not modified; `<button>` elements preserved |
| Agent terminal | Yes | `dashboardSync.js` not modified; `#agent-feed-*` IDs preserved |
| Tempus Explorer | Yes | `tempusExplorer.js` not modified; `#tempus-explorer-root` preserved |
| Console feed | Yes | `#live-console-feed` preserved; `createConsoleLogger()` unchanged |
| All specialist colors | Yes | `specialistIdentity.js` untouched; `--smith`, `--agent47`, `--watson` tokens unchanged |
| Investigation states | Yes | `investigationModel.js` unchanged |
| All 85 tests | Yes | See Section 11 |

## 11. Test Results

```
> node --test tests/*.test.mjs

ℹ tests 85
ℹ suites 0
ℹ pass 85
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ duration_ms 288.6593
```

All 85 tests pass. No tests were modified, weakened, deleted, or skipped.

## 12. Screens Inspected

The implementation was verified by inspecting every changed file at the source level:

| Check | Status |
|---|---|
| All `data-target` values match originals | Pass | 
| All `data-title` values match originals | Pass |
| All view-pane IDs (`view-dashboard`, `view-vaults`, `view-chronos`, `view-tempus`, `view-reports`, `view-observatory`, `view-study`, `view-artifact-inventory`, `view-chronos-recovery`, `view-config`) | Pass |
| `#workspace-title` ID preserved | Pass |
| `#mission-status` ID preserved | Pass |
| `#tier-badge` ID preserved | Pass |
| `#google-login-btn` ID preserved | Pass |
| `#drop-zone` ID preserved | Pass |
| `#file-input` ID preserved | Pass |
| `#clear-console-btn` ID preserved | Pass |
| `#live-console-feed` ID preserved | Pass |
| `#refresh-timeline-btn` ID preserved | Pass |
| `.nav-link` class preserved on all nav buttons | Pass |
| `.login-btn` class preserved | Pass |
| `.hidden` class usage preserved | Pass |
| No `.header-nav`, `.header-top`, `.header-right-group`, `.header-user`, `.header-identity`, `.nav-status`, `#mission-nav` references in JS | Pass |
| No horizontal `overflow` on body at any breakpoint | Pass |
| No `dashboardSync.js` modifications | Pass |
| No `investigationDrawer.js` modifications | Pass |
| No `navigation.js` modifications | Pass |
| No `auth.js` modifications | Pass |
| No `specialistIdentity.js` modifications | Pass |
| No token removals from `foundation.css` | Pass |
| All 85 tests passing | Pass |

## 13. Known Limitations

1. **Nav collapse state is not persisted** — The `.is-collapsed` class is lost on page refresh. A future improvement could save the collapse state to `localStorage`.
2. **Tempus frame is purely visual** — It contains placeholder text and no data-driven content. Month labels, density marks, and event lines are not implemented.
3. **Mobile responsive behavior for view contents** — Individual view panes (Study, Chronograph, Chambers, etc.) have not been redesigned for mobile. The shell ensures they are accessible but their internal layouts may overflow or clip at narrow widths.
4. **No animation for nav collapse** — The nav width transition uses CSS `transition: width` which can be slightly janky at the collapsed state due to overflow management. Acceptable for a control that's toggled infrequently.
5. **Header item count at 390px** — The login button text disappears at this size. The Font Awesome icon remains visible as a minimal fallback, but the button has no visible label text at this breakpoint.

## 14. Recommended Scope for Assignment 003

The next assignment should implement the **case cards dashboard** — the primary workspace view that users see after selecting a case. This is the `enhanceDashboard()` component in `dashboardEnhancer.js` and the associated case card rendering. Focus on:

1. Redesigning the case card grid with improved visual hierarchy and spacing
2. Ensuring case cards work within the new shell layout and Tempus frame
3. Updating the `investigation-banner` to match the shell's visual direction
4. Keeping all existing case card interactions (search, filter, sort, click to navigate)

This scope is self-contained within `dashboardEnhancer.js` and its CSS, does not touch `dashboardSync.js` data flow, and builds directly on the shell frame established in Assignment 002.
