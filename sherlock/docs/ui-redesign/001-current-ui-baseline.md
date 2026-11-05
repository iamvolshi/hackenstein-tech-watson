# SHERLOCK UI Redesign — Current UI Baseline

## 1. Executive Summary

This report documents the complete frontend implementation of SHERLOCK at commit `80ea40f` on branch `main`. SHERLOCK is a single-page application (SPA) built with vanilla JavaScript (ES modules), Firebase (Auth + Firestore), Tailwind CSS (CDN), Font Awesome 6, and IBM Plex Mono typography. The application shell is a fixed header with horizontal nav tabs, a left sidebar (operational panel), and a main content region that swaps between view panes. There is no router library — navigation is managed via button click handlers in `src/navigation.js:1-25`. State is held in module-level objects rather than a formal state management framework. The styling system is a hybrid: CSS custom properties for design tokens, Tailwind utility classes for layout, and bespoke CSS files for component styling. 85 existing tests pass across 14 test files.

## 2. Repository State

- **Branch:** `main`
- **Starting commit:** `80ea40f10560a8fe8da48f09a3a262aaf9769d01`
- **Ending commit:** `80ea40f10560a8fe8da48f09a3a262aaf9769d01`
- **Working tree:** Clean (no modifications)
- **Source files modified:** None

## 3. Frontend Entry Points

### Application entry file
- **Path:** `src/index.html:283`
- **Role:** HTML shell. Loads Tailwind CDN, Google Fonts (IBM Plex Mono), Font Awesome 6, and the master stylesheet. Includes inline `<script>` for theme initialization (reads `localStorage('sherlock-theme')`, falls back to `system`). Loads `src/app.js` as module.
- **Note:** Tailwind is loaded via CDN `<script>` tag (`cdn.tailwindcss.com`) — no build step, no PostCSS, no purge.

### Root component
- **Path:** `src/index.html:62-219`
- **Role:** `#app` container with header (`#mission-header`), main body (`#mission-body`), and all view panes as static HTML. View panes use `.hidden` class for visibility.

### Router configuration
- **Path:** `src/navigation.js:1-25`
- **Role:** No router library. `initNavigation()` binds click handlers to `.nav-link` buttons. Each button has `data-target` (pane ID) and `data-title` (header label). Clicking hides all `.view-pane` elements and shows the target. `document.body.dataset.activeView` tracks current view.
- **URL-based view activation:** `src/app.js:297-308` checks `?view=archive`, `?view=reports`, `?view=observatory`, `?view=study` query params and calls `activateWorkspaceView()`.

### Global providers
- **None.** No React context, no theme providers, no global error boundaries. Theme is managed via `data-theme` attribute on `<html>`.

### Authentication wrapper
- **Path:** `src/auth.js:86-157`
- **Role:** `initAuth()` listens to Firebase `onAuthStateChanged`. On user change, updates `state` module object, calls `onSessionChanged` callback, sets/clears tier badge and premium gate. The welcome modal (`#welcome-modal`) gates access — `body.auth-pending` hides `#app`.

### Case-loading wrapper
- **Path:** `src/dashboardSync.js` (function `initDashboardSync`, around line 200+)
- **Role:** `initDashboardSync()` returns an API object. `setSession(user, tierInfo)` triggers `subscribeToData()` which reads Firestore collections. `restoreActiveCase()` queries existing cases from Firestore and calls `persistActiveCase()`.

### Global error boundaries
- **None.** Errors are caught in individual `try/catch` blocks and logged to the console feed via `addConsoleLog()`.

### Global stylesheet entry points
- **Path:** `src/styles.css:1-14`
- **Role:** Imports all CSS files: `foundation.css`, `mission-control.css`, `chronos.css`, `chambers.css`, `investigation.css`, `artifact-inventory.css`, `tempus-explorer.css`, `reports.css`, `observatory.css`, `study.css`.

### Theme initialization
- **Path:** `src/index.html:14-25`
- **Role:** Inline IIFE reads `localStorage('sherlock-theme')`, resolves `'system'` via `matchMedia('prefers-color-scheme: dark')`, sets `data-theme` on `<html>` before render to prevent flash.

### Font loading
- **Path:** `src/index.html:9-11`
- **Role:** Preconnects to Google Fonts, loads `IBM+Plex+Mono:wght@400;500;600;700`. Font is set via `--font-mono` CSS variable and used as the sole font family for body text (`foundation.css:359`).

### Icon system
- **Path:** `src/index.html:12`
- **Role:** Font Awesome 6.4.0 via CDN (`font-awesome/6.4.0/css/all.min.css`). All icons use `<i class="fa-solid fa-*">` or `fa-brands` classes.

### Shared UI primitives
- **Path:** `src/ui/shared.js` (exports `escapeHtml`)
- **Path:** `src/ui/formatters.js` (exports `extToClass`, `formatBytes`, `groupEventsByDate`, `readingTime`)
- **Path:** `src/ui/dialogs.js` (exports `showCasePrompt`)
- **Role:** Utility functions used across components.

## 4. Application Shell Map

### Top header (`#mission-header`)
- **Path:** `src/index.html:63-91` (HTML), `src/styles/foundation.css:517-553` (styles)
- **Component name:** Static HTML, no wrapping component
- **Child elements:**
  - `.header-top` — logo, case identity, user controls
  - `.header-nav` — navigation tabs
- **Styling source:** `foundation.css:517-553`, with glass backdrop effects
- **Responsive behavior:** `.header-logo` shrinks at `max-width: 768px` (`foundation.css:533-535`)

### Product logo and name
- **HTML:** `src/index.html:66` — `<img src="/images/logo.png" alt="SHERLOCK" class="header-logo" />`
- **Height:** `60px` default, `44px` on mobile (`foundation.css:532-535`)

### Current case identity
- **ID:** `#workspace-title` (also in header: `.header-case-value`)
- **Set by:** `dashboardSync.js` `updateCaseHeader()` — reads `state.activeCaseName`
- **Default:** "Project Sherlock Live"

### Case selector
- **No dropdown selector exists.** Case identity is set programmatically via `createCase()` or `restoreActiveCase()` in `dashboardSync.js`. The active case ID is persisted in `localStorage('sherlock.activeCaseId')`.

### Investigation status
- **ID:** `#mission-status` — status badge in header nav (`index.html:90`)
- **Rendered by:** `dashboardSync.js` `renderHeaderMetrics()` — sets class to `status-idle`, `status-stable`, `status-processing`, `status-contradiction`, or `status-warning`
- **Styling source:** `foundation.css:555-589`

### Global actions
- **Recover Stuck Jobs button** — rendered by `ui/navigation.js:19-25` (in `renderDashboardHeader()`), wired in `dashboardSync.js`
- **Sync Index button** — `#refresh-timeline-btn` in `index.html:146`
- **Clear console** — `#clear-console-btn` in `index.html:116`

### Account controls
- **Google login button** — `#google-login-btn` in `index.html:74`
- **Tier badge** — `#tier-badge` in `index.html:77`
- **Managed by:** `auth.js:86-157`

### Left navigation
- **Path:** `src/index.html:81-91` (horizontal nav, not left — nav is in header)
- **Style:** Horizontal tabs in header, not a left sidebar. `.nav-link` class with active state via `.nav-link.active` (`foundation.css:619-627`)
- **There is no left-vertical navigation.** The "left panel" is the `ops-panel` sidebar within the Dashboard view only (`index.html:96-119`).

### Navigation collapse behavior
- **No collapse behavior exists.** The nav tabs are always visible in the header.

### Main content region
- **ID:** `#mission-body` — flex container (`foundation.css:630-633`)
- **Role:** Contains all `.view-pane` elements. Only one pane is visible at a time (`.hidden` class toggle).

### Right-side regions
- **No persistent right sidebar.** The investigation drawer (`investigationDrawer.js`) appears as an expandable right-side panel only when an investigation is active.

### Bottom status bar
- **No persistent bottom bar.** `#system-status-ticker` exists in the dashboard but is `display: none` in CSS (`mission-control.css:149-151`).

### Overlays
- **Welcome modal:** `#welcome-modal` — privacy acceptance gate
- **Case prompt:** `.case-prompt-overlay` — new case name dialog
- **Chronos import:** `.chronos-import` — full-screen import overlay with backdrop blur
- **Console detail:** `.console-detail-overlay` — modal showing console event details
- **Data deletion:** `.deletion-overlay` — confirmation dialog for deleting all data

### Drawers
- **Investigation drawer:** `.investigation-drawer` in `investigationDrawer.js` — slides open from right side of the chat panel. Uses `.is-open`/`.is-closed` classes. Wraps the Ask Sherlock panel.

### Modals
- All overlays listed above serve as modals. No separate modal component library. Each overlay creates its own DOM elements.

### Toasts
- **No toast system.** Console feed (`#live-console-feed`) serves as the event log.

### Loading screens
- **Skeleton components:** `.skeleton`, `.skeleton-text`, `.skeleton-title`, `.skeleton-card` in `foundation.css:786-795`
- **Loading spinner:** `.loading-spinner` + `.loading-text` in `foundation.css:828-842`
- **Used by:** `dashboardEnhancer.js` `renderCaseCards()` renders skeleton cards during loading.

### Error screens
- **Error state component:** `.error-state` in `foundation.css:844-871`
- **Used by:** Various components. The `.error-state-recovery` button provides retry action.

## 5. Navigation Map

| Route / Target ID | Visible Label | Icon (from index.html) | Component Rendered | Case-Specific? | Access Conditions |
|---|---|---|---|---|---|
| `view-dashboard` | My Cases | (none, text link) | Dashboard with ops panel + workspace | Yes | Authenticated |
| `view-vaults` | Evidence | (none) | Chambers workspace | Yes | Authenticated |
| `view-chronos` | Chronograph | (none) | Chronograph timeline | Yes | Authenticated |
| `view-tempus` | TEMPUS | (none) | TEMPUS Explorer | Yes | Authenticated |
| `view-reports` | Reports | (none) | Investigation reports | Yes | Authenticated |
| `view-observatory` | Observatory | (none) | Investigation Observatory | Yes | Authenticated |
| `view-study` | Study | (none) | Live investigation study view | Yes | Authenticated |
| `view-artifact-inventory` | Archive | (none) | Artifact Inventory | Yes | Authenticated |
| `view-chronos-recovery` | (chronology console) | (none) | Chronology Engine | Yes | Authenticated (hidden from nav) |
| `view-config` | (settings) | (none) | Case/Config settings | Yes | Authenticated (hidden from nav) |

**Labels found in code:**
- `index.html:82` — `data-title="My Cases"`
- `index.html:83` — `data-title="Evidence"`
- `index.html:84` — `data-title="Chronograph"`
- `index.html:85` — `data-title="TEMPUS Explorer"`
- `index.html:86` — `data-title="Reports"`
- `index.html:87` — `data-title="Investigation Observatory"`
- `index.html:88` — `data-title="Study"`
- `index.html:89` — `data-title="Recovered Artifacts"` (nav label says "Archive")

**Inconsistencies:**
- Nav label says "Chronograph" but internal name is `view-chronos` and CSS file is `chronos.css`
- Nav label says "Archive" but internal target is `view-artifact-inventory`
- "Dashboard" label does NOT appear in nav — it's labeled "My Cases"
- "Settings" / "Case Settings" has a pane (`view-config`) but NO nav tab — it's rendered by `dashboardSync.js` `renderConfig()` and accessed via data management UI
- `view-chronos-recovery` also has no nav tab — it's shown by clicking "Chronology Console" from dashboard

**Active-state behavior:** `navigation.js:14` — adds `.active` class to clicked button, removes from all others.

**Mobile behavior:** No collapse or hamburger — nav tabs remain horizontal in header.

**Empty-state behavior:** Each view pane has its own empty state. Dashboard shows `.ops-empty` with "NO ACTIVE CASE DATA. Drop files to begin reconstruction."

## 6. Case Workspace Map

### Page-level component
- **Path:** `src/dashboardSync.js` — `initDashboardSync()` returns the workspace controller
- **Rendering:** `renderAll()` orchestrates all sub-renders

### Before a case is selected
- The Dashboard pane shows the left ops panel with "NO ACTIVE CASE DATA" empty state
- Drop zone is always visible
- Console feed shows initialization messages
- The right `.mission-workspace` area is empty

### While a case is loading
- `dashboardSync.js` `subscribeToData()` uses async Firestore listeners
- Header displays the case name from `localStorage` immediately (if previously persisted)
- Agent terminal sections show loading or empty states

### After a case loads
- `renderAll()` renders: ops summary metrics, system status ticker, agent terminal (3-column grid: Smith/47/Watson), Ask Sherlock panel, investigation banner
- `window.__sherlockEnhanceDashboard` is called from `app.js:144-153` to render case cards

### While an investigation is active
- `renderHeaderMetrics()` updates `#mission-status` to `status-processing`
- Agent terminal shows real-time telemetry from Firestore `agentTelemetry` collection
- Ask Sherlock panel is interactive
- Investigation drawer mounts via `mountInvestigationDrawer()`

### After an investigation completes
- `renderHeaderMetrics()` updates to `status-stable`
- Reports pane becomes available
- Investigation drawer shows completed plan/report

### When an investigation fails
- `renderHeaderMetrics()` updates to `status-contradiction` or `status-warning`
- Error states may appear in agent terminal
- Retry actions available

### When data is incomplete
- Ops summary shows partial counts
- `dashboardEnhancer.js` `getTrustLevel()` computes confidence from available data

### When the case has no evidence
- Dashboard shows ops empty state
- Console shows relevant messages
- Drop zone encourages upload

## 7. Timeline Systems

### Chronograph (`view-chronos` / `#view-chronos`)
- **Visible name:** Chronograph
- **Internal name:** `view-chronos`
- **File:** `src/dashboardSync.js` — `renderTimeline()`
- **Data source:** Firestore `timelineEvents` collection, `chronologyBuckets` collection
- **Rendering:** `buildReconstructionSummary()`, `groupEventsByDate()`, `buildCard()` from `src/ui.js`
- **User interactions:** Click events to open Chronos recovery console, refresh sync
- **Scope:** Case-specific

### Chronos Recovery Console (`view-chronos-recovery` / `#view-chronos-recovery`)
- **Visible name:** Chronology Engine (from HTML header `index.html:180`)
- **Internal name:** `view-chronos-recovery`
- **File:** `src/dashboardSync.js` — `renderChronosRecovery()`
- **Data source:** Firestore `chronology_buckets`, `candidateSessions`, `sourceSignals`
- **Structure:** 3-column layout with timeline rail (left), day/hour grid (center), evidence inspector (right)
- **Scope:** Case-specific, hidden from main nav

### TEMPUS Explorer (`view-tempus` / `#view-tempus`)
- **Visible name:** TEMPUS Explorer
- **Internal name:** `view-tempus`
- **File:** `src/tempusExplorer.js`, `src/tempusExplorerModel.js`
- **Data source:** Firestore CHRONOS hierarchy documents (read-only)
- **Rendering:** Month calendar grid with day indicators
- **Scope:** Case-specific, read-only

### Study (`view-study` / `#view-study`)
- **Visible name:** Study
- **File:** `src/study.js`, `src/studyModel.js`
- **Data source:** Firestore investigation records
- **Scope:** Case-specific, live investigation sequence

### Investigation Timeline
- **File:** `src/investigationTimelineModel.js`
- **Data source:** Firestore `investigationEvents`
- **Pure model:** Filters, sorts, groups events. No direct DOM rendering.

## 8. Tempus Integration Surface

### Recommended parent component
The Tempus temporal overview should be inserted into the case workspace, above the agent terminal and Ask Sherlock panel.

### Insertion point
Between `#mission-status` ticker area (currently `display: none` at `mission-control.css:149-151`) and `.mission-workspace-content`, or within the dashboard `.mission-workspace` directly.

### Available width
The `.mission-workspace` area is `flex: 1` — full remaining width after the 280px ops panel.

### Current header height
- `.header-top`: ~60px (logo height) + padding
- `.header-nav`: ~24px (nav-link padding + border)
- Total header: ~90px

### Current shell spacing
- `#mission-body` takes `flex: 1; overflow: hidden`
- `.mission-workspace` has `padding: 0.65rem; gap: 0.65rem`

### Relevant date data already available
- `state.timelineEvents` — array of events with `date` fields
- `state.chronologyBuckets` — pre-bucketed chronological data
- `state.artifacts` — each artifact has timestamps
- `state.temporalSummaries` — from TEMPUS

### Aggregation mechanism needed
A new selector/hook would be needed to aggregate artifact dates into density marks. The existing `groupEventsByDate()` in `src/ui/formatters.js` provides precedent.

### Conflicting components
- The `#system-status-ticker` is `display: none` — could be repurposed
- Agent terminal currently occupies the top of the workspace area
- Investigation banner (`investigation-banner`) appears below the agent terminal

### Tests requiring updates
- `tests/workspace-presentation.test.mjs` tests the dashboard workspace layout
- `tests/tempus-explorer-model.test.mjs` tests the existing TEMPUS model
- Any new Tempus tests would follow the `node --test` pattern

## 9. Styling Architecture

### Approach
**Hybrid system:**
1. **Tailwind CSS** via CDN (`cdn.tailwindcss.com`) — used for utility classes in JS-rendered components (especially `dashboardEnhancer.js`, `investigationDrawer.js`)
2. **CSS Custom Properties** in `src/styles/foundation.css` — design tokens (colors, spacing, typography, shadows, glass effects)
3. **Bespoke CSS files** — one per feature area (chronos, chambers, investigation, etc.)
4. **Inline styles** — minimal, mostly dynamic styles in JS

### Not used
- CSS Modules, Sass, styled-components, emotion
- No build step for CSS

### Color variables
- **File:** `src/styles/foundation.css:7-137` (dark/root), `:140-215` (light media query), `:218-279` (`[data-theme="dark"]`), `:282-355` (`[data-theme="light"]`)
- Semantic: `--color-info`, `--color-verified`, `--color-investigating`, `--color-warning`, `--color-contradiction`, `--color-reasoning`, `--color-historical`
- Legacy: `--sherlock-bg`, `--sherlock-panel`, `--sherlock-border`, `--sherlock-primary`, etc.
- Specialist: `--smith`, `--agent47`, `--watson`, `--warning`, `--danger`, `--idle`
- Precious-metal routing tiers: `--economy`, `--standard`, `--reasoning`, `--research`, `--panel`, `--aggregate`, `--fallback`
- **Chambers has its own color system** (`src/styles/chambers.css:6-28`) — duplicates many values with `--chambers-*` prefix

### Typography scale
- `foundation.css:24-41` — `--text-xs` (0.6rem) through `--text-3xl` (1.6rem), weights, letter-spacing, line-height
- Base font size: `15px` on body (`foundation.css:359`)

### Spacing scale
- `foundation.css:43-55` — 4px base, `--space-1` (0.25rem) through `--space-16` (4rem)

### Border radius
- `foundation.css:57-60` — `--radius-sm` (2px) through `--radius-xl` (8px)

### Shadows
- `foundation.css:72-75` — `--shadow-sm` through `--shadow-xl` (dark mode)
- Light mode overrides at `:158-161`

### Glass material system
- `foundation.css:113-123` — `--glass-bg`, `--glass-bg-soft`, `--glass-bg-dark`, `--glass-bg-card`, `--glass-border`, `--glass-blur` (18px)
- Implementation: `.glass-surface` pseudo-element with `--glass-reflect` gradient (`foundation.css:374-381`)

### Status colors
- `foundation.css:555-589` — `.status-idle`, `.status-stable`, `.status-processing`, `.status-contradiction`, `.status-warning`
- Console badges: `.status-cyan`, `.status-emerald`, `.status-rose`, `.status-slate`, `.status-amber`, `.status-orange`, `.status-gold`, `.status-purple`

### Specialist colors
- **Lestrade (Smith):** `#5ee6a8` (emerald) — `--smith` in `foundation.css:90`
- **Wiggins (Agent 47):** `#d8b85a` (gold/amber) — `--agent47` in `foundation.css:92`
- **Mycroft (Watson/theco):** `#55d6e8` (cyan) — `--watson` in `foundation.css:94`
- **SHERLOCK:** `#e8eef7` (white-ish) — `specialistIdentity.js:107`
- **Reasoning Specialist:** `#c084fc` (purple) — `specialistIdentity.js:77`
- **Timeline Specialist:** `#f2b84b` (amber) — `specialistIdentity.js:87`
- **Knowledge Specialist:** `#38bdf8` (sky blue) — `specialistIdentity.js:97`

### Breakpoint definitions
- `768px` — header logo shrinks (`foundation.css:533`)
- `700px` — investigation drawer becomes full-width bottom sheet (`investigation.css:32`)
- `600px` — console detail modal becomes full-width bottom sheet (`mission-control.css:128-130`)

### Animation definitions
- `foundation.css:639-701` — `fade-in`, `slide-up`, `slide-in-left`, `scale-in`, `pulse-dot`, `pulse-glow`, `shimmer`, `spin`
- Utility classes: `.animate-fade-in`, `.animate-slide-up`, etc.

### Z-index conventions
- Welcome modal: `z-index: 100`
- Chronos import: `z-index: 90`
- Console detail: `z-index: 9998`
- Data deletion overlay: `z-index: 9999`
- Case prompt overlay: `z-index: 9999`
- Investigation drawer (mobile): `z-index: 80`

### Identified duplication
- Chambers color system (`chambers.css:6-28`) duplicates dark mode values already in `foundation.css`
- Light mode colors in `chambers.css:30-52` duplicate patterns from `foundation.css`
- Badge variants in `investigation.css:47-64` duplicate pattern from `foundation.css:555-589`
- Some Tailwind classes are used alongside custom CSS utility classes that achieve the same result (e.g., `flex`, `gap-*`, `text-xs`)

## 10. Typography and Iconography

### Font family
- **Primary:** `IBM Plex Mono` (loaded from Google Fonts)
- **Fallback stack:** `"JetBrains Mono", "SFMono-Regular", Consolas, monospace`
- **Usage:** `--font-mono` applied to `body` (`foundation.css:359`) — the entire application is monospace

### Font loading
- **Path:** `src/index.html:9-11` — Google Fonts preconnect + stylesheet link
- Weights loaded: 400, 500, 600, 700

### Body size
- `body { font-size: 15px; }` — `foundation.css:359`
- Effective text sizes via tokens: `--text-base: 0.85rem` (~12.75px), `--text-sm: 0.7rem` (~10.5px), `--text-xs: 0.6rem` (~9px)

### Heading sizes
- `--text-lg: 1rem` (~15px), `--text-xl: 1.15rem` (~17.25px), `--text-2xl: 1.35rem` (~20.25px), `--text-3xl: 1.6rem` (~24px)
- Headings use uppercase + letter-spacing for visual hierarchy

### Line heights
- `--line-height-tight: 1.25`, `--line-height-normal: 1.5`, `--line-height-relaxed: 1.7`

### Font weights
- `--font-weight-normal: 400`, `--font-weight-medium: 500`, `--font-weight-semibold: 600`, `--font-weight-bold: 700`

### Monospace usage
- Entire application is monospace. No serif or sans-serif alternatives.

### Label styling
- Uppercase, small font (`0.6rem`-`0.7rem`), letter-spacing `0.06em`-`0.12em`, muted color

### Metadata styling
- `--text-xs` or `--text-sm`, `--sherlock-faint` color, often with `font-mono`

### Capitalization conventions
- All labels and section headers are UPPERCASE with letter-spacing
- Button text is uppercase
- Descriptive text uses sentence case

### Truncation behavior
- `.header-case-value` uses `white-space: nowrap; overflow: hidden; text-overflow: ellipsis` (`foundation.css:547`)
- Console entries use `text-overflow: ellipsis` (`mission-control.css:102-103`)

### Icon library
- **Font Awesome 6.4.0** via CDN (`fa-solid`, `fa-brands`, `fa-regular`)
- Also uses HTML entity icons: sun (`☀`), moon (`☾`), system (`◑`) for theme selector

### Custom icons
- No custom SVG icons. All icons are Font Awesome.
- Logo is an image file: `/images/logo.png`

### Logo implementation
- `src/index.html:66` — `<img src="/images/logo.png" alt="SHERLOCK" class="header-logo" />`
- Also appears in welcome modal: `index.html:31`

### Icon sizing conventions
- Inline with text, sized via `font-size` on the `<i>` element or surrounding container
- Common sizes: `0.65rem` (login btn), `0.75rem` (agent terminal header), `0.85rem` (chronology header), `1rem` (drop zone), `1.5rem` (ops empty state)

### Icon button implementation
- Buttons with icons are standard `<button>` elements with `<i>` children
- No dedicated `IconButton` component

### Accessible labels
- Buttons generally rely on visible text for accessibility
- Some buttons have `aria-label` (console detail close: `aria-label="Close"`, drop zone: `aria-label="Upload a SHERLOCK source file"`)
- Drawer has `aria-label`, `aria-hidden`, `aria-expanded`, `role="dialog"`, `aria-labelledby`, `aria-live="polite"`

### Tooltip behavior
- Only the theme selector buttons use `title` attributes (`title="System theme"`, etc.)
- No other tooltip system exists

## 11. Component Inventory

### Shell
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `#mission-header` | `index.html:63-91` | Top header bar | No | Yes (static HTML) |
| `#mission-body` | `index.html:94` | Main content container | No | Yes |
| `.view-pane` | `index.html` | View pane wrapper | Yes | No |

### Navigation
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `initNavigation()` | `navigation.js:1-25` | Nav button click handling | Yes | No (DOM-based) |
| `.nav-link` | `index.html:82-89` | Navigation tab buttons | Yes | No |

### Cases
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `initDashboardSync()` | `dashboardSync.js` | Dashboard + case lifecycle | No | Yes (Firestore) |
| `enhanceDashboard()` | `dashboardEnhancer.js` | Dashboard case cards | No | Moderate |
| `showCasePrompt()` | `ui/dialogs.js:1-41` | New case name dialog | Yes | No |

### Evidence
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `buildChambersWorkspace()` | `ui.js` (exported) | Chambers 3-panel layout | No | Yes (dashboardSync state) |
| `renderVault()` | `dashboardSync.js` | Vault/evidence rendering | No | Yes |

### Investigation
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `mountInvestigationDrawer()` | `investigationDrawer.js` | Investigation drawer | No | Yes (Firestore, state) |
| `investigationPhase()` | `investigationModel.js:35` | Phase detection logic | Yes | No (pure function) |
| `createInvestigationNotifications()` | `investigationNotifications.js` | Report notifications | No | Yes |
| `createInvestigationObservatory()` | `investigationObservatory.js` | Observatory view | No | Yes |

### Specialist Activity
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `specialistIdentity()` | `specialistIdentity.js:120-132` | Specialist lookup | Yes | No (pure function) |
| `SPECIALIST_IDENTITIES` | `specialistIdentity.js:30-111` | Identity definitions | Yes | No (data) |
| Agent terminal (3-column) | `dashboardSync.js` `renderAgentTerminal()` | Agent thought feeds | No | Yes |

### Timeline and Chronology
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `renderTimeline()` | `dashboardSync.js` | Chronograph timeline | No | Yes |
| `renderChronosRecovery()` | `dashboardSync.js` | Chronology engine | No | Yes |
| `buildChronosHourGrid()` | `ui.js` | Hour grid rendering | No | Yes |
| `createTempusExplorer()` | `tempusExplorer.js` | TEMPUS explorer | No | Yes |

### Ingestion
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `uploadSourceFile()` | `uploader.js` | File upload handler | No | Yes |
| `initChronosImportOverlay()` | `chronosImportOverlay.js` | Import overlay | No | Yes |
| Drop zone | `index.html:106-111` (static) + `app.js:183-256` (logic) | Upload drop target | No | Yes |

### Artifacts and Archive
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `createArtifactInventory()` | `artifactInventory.js` | Artifact inventory view | No | Yes |
| `subscribeToArtifacts()` | `artifactStore.js` | Firestore artifact subscription | No | Yes |

### Forms
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| Case name input | `ui/dialogs.js:9` | Temporary inline form | No | No |
| Ask Sherlock textarea | `dashboardSync.js` `renderAskSherlock()` | Chat input | No | Yes |

### Buttons and Controls
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `.nav-link` | `index.html` | Nav tabs | Yes | No |
| `.pane-action-btn` | `chronos.css:86-87` | Pane action buttons | Yes | No |
| `.login-btn` | `foundation.css:598-600` | Auth button | No | No |
| `.modal-btn` | `foundation.css:457-458` | Modal primary button | Yes | No |

### Dialogs and Drawers
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| Welcome modal | `index.html:28-60` | Privacy acceptance | No | No |
| Case prompt dialog | `ui/dialogs.js` | New case name | Yes | No |
| Console detail overlay | `ui.js:85-205` | Event detail modal | Yes | No |
| Data deletion dialog | `dashboardSync.js` | Delete confirmation | No | Yes |
| Investigation drawer | `investigationDrawer.js` | Investigation detail | No | Yes |
| Chronos import overlay | `chronosImportOverlay.js` | Import progress | No | Yes |

### Loading and Empty States
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `.empty-state` | `foundation.css:797-826` | Empty state display | Yes | No |
| `.loading-state` | `foundation.css:828-842` | Loading spinner | Yes | No |
| `.skeleton` | `foundation.css:786-795` | Skeleton loading | Yes | No |
| `.ops-empty` | `mission-control.css:33-44` | Dashboard empty state | No | No |

### Alerts and Errors
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `.error-state` | `foundation.css:844-871` | Error display | Yes | No |
| `.upsell-gate` | `chronos.css:90-93` | Premium upsell | Yes | No |

### Status Indicators
| Component | File | Purpose | Reusable? | Tightly Coupled? |
|---|---|---|---|---|
| `.status-badge` | `foundation.css:555-589` | Status badges | Yes | No |
| `.tier-badge` | `foundation.css:593-597` | User tier display | Yes | No |
| `.chronology-wave-seg` | `chronos.css:41-49` | Timeline waveform | Yes | No |

## 12. User Actions

| Action | Visible Control | Component | Handler | State Mutation | Backend Call |
|---|---|---|---|---|---|
| Select case | Case name in header | `dashboardSync.js` | `restoreActiveCase()` | `state.activeCaseId` | Firestore query |
| Create case | Drag-and-drop + prompt | `app.js:199-204`, `ui/dialogs.js` | `createCase()` | `state.activeCaseId` | Firestore `writeBatch` |
| Upload evidence | Drop zone / file input | `app.js:183-256` | `uploadSourceFile()` | Upload progress state | Firebase Storage + Firestore |
| Sign in | Google login button | `auth.js:86-111` | `signInWithPopup()` | `state.currentUserId` | Firebase Auth |
| Sign out | Google login button (toggle) | `auth.js:90-110` | `signOut()` | State cleared | Firebase Auth |
| Navigate views | Nav tab buttons | `navigation.js:6-22` | Click handler | `document.body.dataset.activeView` | None |
| Begin investigation | (via upload/implicit) | `dashboardSync.js` | Investigation lifecycle | `state` | Firestore writes |
| View specialist activity | Dashboard agent terminal | `dashboardSync.js` | `renderAgentTerminal()` | Read-only | Firestore `agentTelemetry` listener |
| View reconstruction | Dashboard ops summary | `dashboardSync.js` | `renderOpsSummary()` | Read-only | Firestore |
| Open artifact | Vault artifact card | `dashboardSync.js` | `handleVaultArtifactClick()` | `state.selectedVaultArtifactId` | None (DOM) |
| Filter artifacts | Evidence class buttons | `dashboardSync.js` | `handleVaultArtifactClick()` (delegation) | `state.evidenceFilter` | None |
| Search artifacts | Search input (`[data-chambers-search]`) | `dashboardSync.js` | `renderVault()` | `state.vaultSearchText` | None |
| Ask Sherlock | Chat textarea + send | `dashboardSync.js` | `sendSherlockMessage()` | Loading state | Firebase Cloud Function |
| Open investigation drawer | Tab button in Ask Sherlock | `investigationDrawer.js` | `setOpen(true)` | Drawer state | Firestore listeners |
| Approve plan | "Approve" button in drawer | `investigationDrawer.js` | `call("approvePlan")` | None | Firebase Cloud Function |
| Edit plan | "Edit" button in drawer | `investigationDrawer.js` | Edit mode toggle | Edit state | None |
| Save plan | "Save" button in drawer | `investigationDrawer.js` | `call("updatePlan")` | None | Firebase Cloud Function |
| Export | (via report/recovery) | Various | Various | Various | Firebase |
| Purchase recovery | (via recovery upsell) | `checkoutReturnModel.js` | Checkout flow | `state` | Stripe + Firebase |
| Copy identifiers | Various clickable `data-artifact-id` | Various | Various | None | None |
| Collapse nav | No nav collapse exists | — | — | — | — |
| Open settings | `renderConfig()` | `dashboardSync.js` | Config rendering | Read-only | Firestore |
| Delete all data | "Delete All Case Data" button | `dashboardSync.js` | `confirmDeleteAllData()` | Full state reset | Firebase Cloud Function |
| Recover stuck jobs | "Recover Stuck Jobs" button | `ui/navigation.js` | `onRecover` | `state.recoveryRunning` | Firebase |
| Sync Chronograph | "Sync Index" button | `app.js:266-271` | `initTimelineSync()` | Console log only | None (stub) |
| Clear console | "Clear" button | `app.js:258-264` | `initConsoleControls()` | Console feed cleared | None |
| Open Chronology Console | (from dashboard) | `dashboardSync.js` | Click handler | View switch | None |

## 13. Rendered Backend States

### Job states
- **Source:** `dashboardSync.js` `normalizeJob()`, Firestore `jobs` collection
- **Observed states in code:** `queued`, `building`, `complete`, `complete_with_warnings`, `failed`, `timed_out`, `cancelled`
- **Rendered by:** Agent terminal, ops metrics

### Investigation states
- **Source:** `investigationModel.js:1-35`
- **Terminal states:** `complete`, `complete_with_warnings`, `failed`, `cancelled`
- **Progressive phases:** `queued`, `running`, `synthesizing`, `generating_questions`, `investigating`, `refining`, `completed`
- **Derived phases:** `COMPLETE`, `PLAN_REVIEW`, `QUEUED`, `PAUSED`, `FAILED`, `CANCELLED`, `COMPLETE_WITH_WARNINGS`, `ACTIVE`, `CLOSED`
- **Rendered by:** Investigation drawer, dashboard banner

### Ingestion states
- **Source:** `ingestionProgress.js`, Firestore `cases/{caseId}/sources/{sourceId}`
- **Stages:** Documented in `ingestionProgress.js` — advances only when authoritative records exist
- **Rendered by:** Chronos import overlay, console feed

### Upload states
- **Source:** `app.js:183-256`, `uploader.js`
- **States:** Validating, uploading, processing, complete, failed
- **Rendered by:** Drop zone (aria-busy, visual feedback), console feed

### Tier states
- **Source:** `tiers.js`, `config.js:7-17`
- **Values:** `free` (10 previews), `premium` (99,999), `admin` (999,999)
- **Rendered by:** `#tier-badge`, premium upsell gate

### Reconstruction states
- **Source:** `dashboardSync.js` — recovery brief, agent logs
- **States:** Active, complete, warning, failed
- **Rendered by:** Dashboard ops summary, agent terminal

### Synthesis states
- **Source:** `dashboardSync.js` `subscribeToSynthesis()`, Firestore `investigations/{id}/synthesis/latest`
- **States:** `complete`, `failed`
- **Rendered by:** Ask Sherlock panel, investigation drawer

### Fallback behavior for unknown states
- `specialistIdentity.js:122-131` — unknown specialist IDs get a generic entry
- `investigationModel.js` — `readableConfidence()` returns "Not rated" for unknown values
- No explicit fallback for unknown job states; the code generally passes through raw values

## 14. Responsive Baseline

### General approach
- No mobile-first CSS. Responsive behavior is limited to specific breakpoints.
- The layout is designed for desktop (1280px+).

### Shell changes
- At `768px`: header logo shrinks from 60px to 44px (`foundation.css:533-535`)
- At `700px`: investigation drawer becomes fixed bottom sheet (`investigation.css:32`)

### Navigation changes
- No responsive nav changes — tabs remain horizontal at all widths
- No hamburger menu, no collapse

### Header wrapping
- `.header-top` uses `flex-wrap: nowrap` — will overflow on narrow screens
- `.header-case-value` uses `text-overflow: ellipsis` — truncation is the only overflow handling

### Panel stacking
- Dashboard left panel (280px) and right workspace are side-by-side via `flex-direction: row`
- No media query for stacking vertically

### Overflow
- `.mission-workspace` uses `overflow: hidden`
- Agent terminal has `max-height: 280px` with overflow

### Horizontal scrolling
- `.investigation-banner` uses `overflow-x: auto` (`investigation.css:82`)
- No other horizontal scroll containers

### Clipped text
- Console feed entries use `text-overflow: ellipsis` — long messages are clipped
- Header case name uses ellipsis

### Hidden actions
- No actions hidden responsively. All controls remain visible.

### Touch target issues
- `.nav-link` has `padding: 0.1rem 0.5rem` — very small touch target at 0.65rem font
- `.login-btn` has `padding: 0.15rem 0.45rem` — small touch target

### Modal behavior
- Console detail modal becomes full-width bottom sheet at `600px` (`mission-control.css:128-130`)
- Other modals have no responsive-specific styling

### Drawer behavior
- Investigation drawer at `700px` becomes `position: fixed; inset: auto 0 0; z-index: 80` with `max-height: min(82dvh, 720px)` and rounded top corners

### Timeline behavior
- No responsive-specific timeline handling

### Tables
- No HTML tables used. Layout is done with CSS grid and flexbox.

## 15. Accessibility Baseline

### Semantic landmarks
- `<header>` — `#mission-header` (`index.html:63`)
- `<main>` — `#mission-body` (`index.html:94`)
- `<nav>` — `#mission-nav`/`.header-nav` (`index.html:81`)
- No `<aside>`, `<footer>`, or `<section>` landmarks (except `role="dialog"` in drawer)

### Heading order
- `h2` in welcome modal (`index.html:32`), `h3` for pane titles, `h4` in drawer sections
- No `<h1>` element found

### Keyboard navigation
- Drop zone: `tabindex="0"`, Enter/Space triggers file input (`app.js:243-248`)
- Console entries: `tabindex="0"`, Enter/Space opens detail (`ui.js:41,74-78`)
- Drawer: Tab/Shift+Tab focus trapping on mobile (`investigationDrawer.js`)

### Focus indicators
- `button:focus-visible` — 2px solid `--color-info` outline (`foundation.css:874-876`)
- `.console-entry:focus-visible` — 1px solid watson outline (`mission-control.css:100`)
- `.sherlock-card:focus-within` — border + box-shadow (`foundation.css:721-724`)

### Accessible names
- Welcome modal: `aria-hidden="true"` when hidden
- Drop zone: `aria-label="Upload a SHERLOCK source file"`
- Console detail: `role="dialog"`, `aria-label="Console event details"`
- Investigation drawer: `role="dialog"`, `aria-labelledby`, `aria-modal`, `aria-hidden`, `aria-expanded`, `aria-live="polite"`

### Button labels
- All buttons have visible text content — no icon-only buttons without text
- Close buttons have `aria-label` where text is an "×" symbol

### Form labels
- Case prompt input has no `<label>` — placeholder serves as label
- Vault search input has no explicit label

### Dialog semantics
- Welcome modal: uses `.hidden` + `aria-hidden`
- Console detail: `role="dialog"`, `aria-label`
- Case prompt: no ARIA dialog role
- Data deletion: no ARIA dialog role
- Investigation drawer: `role="dialog"`, `aria-labelledby`, `aria-modal`

### Tooltip accessibility
- Theme selector buttons use `title` attributes — accessible via native browser tooltip
- No other tooltip implementation exists

### Color-only meaning
- Status badges use colored dot + border + text — not color-only
- Console entries use colored dot + badge text + type attribute
- Card variants use colored left border

### Contrast risks
- Dark theme: generally good contrast (light text on dark backgrounds)
- Light theme: muted/faint values on light backgrounds may have contrast issues
- Console text at `0.65rem` may be hard to read regardless of contrast

### Reduced-motion support
- `investigation.css:33` — `@media (prefers-reduced-motion: reduce)` disables transitions, animations, and custom scroll-behavior in the investigation drawer
- No other reduced-motion support detected

### Screen-reader announcements
- Investigation drawer uses `aria-live="polite"` for status updates

### Loading announcements
- No explicit `aria-busy` or `aria-live` for loading states
- Login button sets `aria-busy="true"` during auth (`auth.js:26`)

### Error announcements
- No live region announcements for errors
- Console feed prepends error entries but has no `aria-live` or `role="alert"` attributes

## 16. Test Baseline

### Test framework
- Node.js built-in test runner (`node --test`)
- Playwright for E2E tests

### Source-level test files
| File | Tests |
|---|---|
| `tests/ingestion-progress.test.mjs` | Ingestion lifecycle, stages, recovery |
| `tests/investigation-model.test.mjs` | Investigation phase, confidence, findings |
| `tests/artifact-inventory-model.test.mjs` | Inventory, totals, recovery |
| `tests/investigation-timeline.test.mjs` | Timeline events, sorting, grouping |
| `tests/workspace-presentation.test.mjs` | Case status, specialist presentation, sorting |
| `tests/report-materialization.test.mjs` | Reports lifecycle, sections, formatting |
| `tests/tempus-explorer-model.test.mjs` | TEMPUS calendar, hierarchy, summaries |
| `tests/study-model.test.mjs` | Study event sequence |
| `tests/specialist-identity.test.mjs` | Specialist resolution, aliases |
| `tests/narrative-pocket-watch.test.mjs` | Narrative timeline |
| `tests/investigation-observatory-model.test.mjs` | Observatory metrics |
| `tests/investigation-notifications-model.test.mjs` | Report notifications |
| `tests/checkout-return.test.mjs` | Stripe checkout return flow |
| `tests/archive-typography.test.mjs` | Archive CSS typography rules |

### Test results
- **Command:** `node --test tests/*.test.mjs`
- **Total suites:** 14
- **Total tests run:** 85
- **Passed:** 85
- **Failed:** 0
- **Skipped:** 0
- **Duration:** ~370ms total

### E2E tests
- **File:** `tests/e2e/production-workflow.spec.js`
- **Framework:** Playwright
- **Not run** (requires browser, Firebase emulator or live backend)
- **Fixtures:** `tests/e2e/fixtures/rich-investigation.zip`, `tests/e2e/fixtures/chatgpt-export/conversations.json`

### Coverage gaps
- No unit tests for: `dashboardSync.js`, `dashboardEnhancer.js`, `investigationDrawer.js`, `app.js`, `auth.js`, `navigation.js`, `ui.js`, `uploader.js`, `chronosImportOverlay.js`
- No accessibility tests
- No visual regression tests

## 17. Essential Behaviors to Preserve

| Behavior | Where Implemented | Why Essential |
|---|---|---|
| Authentication (Google OAuth) | `auth.js` — `onAuthStateChanged`, `signInWithPopup` | Security gating |
| Case selection via localStorage restoration | `dashboardSync.js` — `restoreActiveCase()`, `persistActiveCase()` | Session continuity |
| Case isolation per user | `dashboardSync.js` — Firestore queries scoped to user | Data privacy |
| Navigation via nav tabs | `navigation.js` — button click view switching | Primary interaction |
| File upload (drag/drop + browse) | `app.js:183-256`, `uploader.js` | Evidence ingestion |
| Upload progress feedback | Drop zone visual states, console feed | User trust |
| Investigation launch | `dashboardSync.js` lifecycle + Firestore | Core feature |
| Investigation status updates | `renderHeaderMetrics()` | User awareness |
| Specialist activity feed | Agent terminal 3-column layout | Transparency |
| Chronograph timeline | `renderTimeline()` | Temporal analysis |
| Chambers/Evidence vault | `renderVault()`, `buildChambersWorkspace()` | Artifact access |
| Ask Sherlock chat | `renderAskSherlock()`, `sendSherlockMessage()` | Investigation query |
| Investigation drawer | `mountInvestigationDrawer()` | Plan/review workflow |
| Chronology Engine | `renderChronosRecovery()` | Deep temporal analysis |
| Archive/Artifact inventory | `createArtifactInventory()` | Artifact management |
| TEMPUS Explorer | `createTempusExplorer()` | Read-only temporal overview |
| Study view | `createStudy()` | Live investigation monitoring |
| Observatory | `createInvestigationObservatory()` | Execution provenance |
| Reports | `createInvestigationNotifications()` | Completed investigations |
| Payment gating | Tier badge, premium upsell gate | Business model |
| Data deletion | `confirmDeleteAllData()` | User data control |
| Console event log | `createConsoleLogger()` | Debugging and transparency |
| Theme persistence | `localStorage('sherlock-theme')`, `data-theme` on `<html>` | User preference |
| Welcome modal privacy gate | `index.html:28-60`, `app.js:50-75` | Legal compliance |

## 18. Safe UI Refactoring Boundaries

### Safe to change (visual-only, no business logic coupling)
- **Shell layout** — `#mission-header`, `#mission-body`, flex/grid arrangements
- **Spacing** — padding, margin, gap values
- **Typography** — font size, weight, letter-spacing, line-height (keep existing weights loaded)
- **Borders and backgrounds** — border colors, widths, background colors, gradients
- **Visual hierarchy** — reorganization of visual weight without changing DOM structure
- **Panels structure** — grid column ratios, panel widths, responsive breakpoints
- **Navigation appearance** — nav link padding, colors, active indicator (keep DOM structure)
- **Empty states** — icon, title, description presentation
- **Loading states** — skeleton styling, spinner appearance
- **Button styling** — hover, active, disabled visual states
- **Focus indicators** — outline style, color (keep visible)
- **Scrollbar styling** — width, color, thumb appearance
- **Animation durations** — timing, easing, delay values

### Evidence for safety
- All business logic lives in Firestore listener callbacks and `dashboardSync.js` state mutations
- Components use `innerHTML` replacement — DOM structure can be modified without affecting data flow
- Navigation uses event delegation on stable selectors — nav visual changes won't break routing
- Styling is entirely CSS-driven — no JS-to-style coupling except inline `classList` toggles

### Unsafe (business logic tightly coupled to UI)
- **Agent terminal columns** — the 3-column grid (smith/47/watson) is coupled to specific `#agent-feed-*` IDs
- **Investigation drawer** — DOM structure is deeply coupled to Firestore document schemas
- **Chronos recovery panels** — the 3-column layout (rail/day/evidence) is tightly coupled to state selectors
- **Ask Sherlock panel** — specific DOM selectors are referenced by Firestore synthesis listeners
- **Navigation data attributes** — `data-target`, `data-title` are used for view switching and header updates
- **Case card enhancement** — `dashboardEnhancer.js` inserts into specific DOM positions after `#system-status-ticker`
- **Drop zone** — specific element IDs (`#drop-zone`, `#file-input`, `#drop-zone-content`) referenced by upload logic
- **Console feed** — `#live-console-feed` is relied upon by all `addConsoleLog` calls
- **View pane IDs** — `#view-dashboard`, `#view-vaults`, etc. are referenced by navigation and programmatic activation

## 19. Risks and Unknowns

### Risks
1. **Tailwind CDN dependency** — The app relies on a CDN-loaded Tailwind version. Any Tailwind class changes must be validated against what's available in the CDN version (no purge, no custom config).
2. **CSS duplication** — Multiple CSS files define overlapping tokens (foundation.css vs chambers.css). A redesign that consolidates tokens must not break chambers-specific overrides.
3. **No formal state management** — Module-level `state` objects in `dashboardSync.js`, `app.js`, etc. are mutated directly. A redesign that refactors these introduces high regression risk.
4. **DOM-dependent integration points** — `window.__sherlockEnhanceDashboard`, `window.__sherlockSelectInvestigation`, `window.__sherlockSelectReport` are global function references that cross module boundaries.
5. **Light theme** has less visual testing than dark mode — contrast and legibility should be verified in light mode.
6. **Mobile experience** is minimal — any responsive redesign will be starting from a near-desktop-only baseline.

### Unknowns
1. Whether the existing light-theme color palette is intentionally muted or simply under-tested.
2. Whether the Tailwind CDN version has been customized via `tailwind.config` inline script (not found in `index.html`).
3. Whether there are Firebase emulator-based integration tests beyond the E2E Playwright test.
4. The exact set of Firestore indexes required for all queries (though `firestore.indexes.json` exists in the root).
5. How the app behaves when Firebase is unreachable (offline mode).

## 20. Recommended Scope for Assignment 002

Assignment 002 should implement the new **application shell** — the header, navigation, and main content frame — without touching any view pane content, business logic, or backend state.

**Specific scope:**
1. Redesign the `#mission-header` layout: replace the current single-row header with a modern workspace shell (lighter visual weight, improved spacing, better information hierarchy).
2. Keep the existing horizontal navigation tabs with the same `data-target` / `data-title` attributes but update their visual presentation.
3. Add the Tempus temporal strip as a thin horizontal bar below the header (no functionality yet — just the visual container with month labels and density marks).
4. Ensure the shell is responsive at the four required breakpoints (1440, 1280, 1024, 768, 390px).

**Out of scope for Assignment 002:**
- Any changes to `dashboardSync.js`, `investigationDrawer.js`, or view pane content
- Any changes to Firestore queries, state management, or data flow
- Any changes to the CSS token system (retain `foundation.css` variables)
- Any changes to specialist identity or colors

## Appendix A — File Map

### Source entry
- `src/index.html` — HTML shell
- `src/styles.css` — CSS barrel import
- `src/app.js` — Application bootstrap

### Core JavaScript
- `src/navigation.js` — View switching
- `src/auth.js` — Firebase Authentication
- `src/authBootstrapModel.js` — Welcome modal state
- `src/config.js` — App configuration
- `src/firebaseClient.js` — Firebase initialization
- `src/firebaseConfig.js` — Firebase project configuration

### Dashboard & Workspace
- `src/dashboardSync.js` — Main workspace controller (2519 lines)
- `src/dashboardEnhancer.js` — Case card grid (295 lines)
- `src/dashboard/cards.js` — Card components
- `src/dashboard/shared.js` — Shared utilities
- `src/dashboard/telemetry.js` — Agent telemetry data
- `src/dashboard/trees.js` — Chronology tree rendering

### UI Components
- `src/ui.js` — Console logger, formatters, agent thought rendering (846 lines)
- `src/ui/navigation.js` — Dashboard header rendering
- `src/ui/shared.js` — `escapeHtml`
- `src/ui/formatters.js` — `formatBytes`, `extToClass`, `groupEventsByDate`, `readingTime`
- `src/ui/dialogs.js` — `showCasePrompt`
- `src/ui/chronos.js` — Chronos UI components
- `src/ui/chambers.js` — Chambers UI components

### Feature Components
- `src/uploader.js` — File upload
- `src/artifactStore.js` — Artifact Firestore subscription
- `src/artifactInventory.js` — Artifact inventory view
- `src/artifactInventoryModel.js` — Artifact inventory data model
- `src/chronosImportOverlay.js` — Chronos import overlay
- `src/chronosOperationOverlay.js` — Chronos operation overlay
- `src/tempusExplorer.js` — TEMPUS explorer view
- `src/tempusExplorerModel.js` — TEMPUS data model
- `src/investigationModel.js` — Investigation data model (80 lines)
- `src/investigationDrawer.js` — Investigation drawer (306 lines)
- `src/investigationNotifications.js` — Report notifications
- `src/investigationNotificationsModel.js` — Notifications model
- `src/investigationObservatory.js` — Observatory view
- `src/investigationObservatoryModel.js` — Observatory model
- `src/investigationTimelineModel.js` — Timeline model
- `src/study.js` — Study view
- `src/studyModel.js` — Study data model
- `src/specialistIdentity.js` — Specialist identity definitions (132 lines)
- `src/reportMaterializationModel.js` — Report data model
- `src/workspacePresentationModel.js` — Workspace presentation model
- `src/ingestionProgress.js` — Ingestion progress
- `src/ingestionLog.js` — Ingestion log
- `src/claimModel.js` — Claim model
- `src/caseReplay.js` — Case replay
- `src/checkoutReturnModel.js` — Checkout return model
- `src/consoleLayout.js` — Console layout
- `src/dashboardSync.js` — Dashboard data sync
- `src/tiers.js` — Tier resolution
- `src/soundArchitecture.js` — Sound architecture
- `src/liveInvestigationFeed.js` — Live investigation feed
- `src/componentLibrary.js` — Component library

### Stylesheets
- `src/styles.css` — Barrel import
- `src/styles/foundation.css` — Design tokens, reset, shell, modals, navigation, utilities (878 lines)
- `src/styles/mission-control.css` — Dashboard, ops panel, drop zone, console, agent terminal (484 lines)
- `src/styles/chronos.css` — Chronograph, chronology engine, timeline (577 lines)
- `src/styles/chambers.css` — Chambers evidence workspace (1106 lines)
- `src/styles/investigation.css` — Investigation drawer, banner, badges (346 lines)
- `src/styles/artifact-inventory.css` — Artifact inventory grid
- `src/styles/tempus-explorer.css` — TEMPUS explorer
- `src/styles/reports.css` — Reports view
- `src/styles/observatory.css` — Observatory view
- `src/styles/study.css` — Study view

### Tests
- See Section 16 for full test file inventory (14 unit test files, 1 E2E spec)

## Appendix B — Component Tree

```
#app
├── #welcome-modal (modal-overlay)
│   └── .modal-dialog > .modal-header + .modal-body + .modal-footer
├── #mission-header (header)
│   ├── .header-top
│   │   ├── .header-identity > img.header-logo
│   │   ├── .header-case-group > .header-case-label + #workspace-title
│   │   └── .header-right-group
│   │       └── .header-user > #google-login-btn + #tier-badge
│   └── #mission-nav (nav.header-nav)
│       ├── .nav-link[data-target="view-dashboard"] (My Cases)
│       ├── .nav-link[data-target="view-vaults"] (Evidence)
│       ├── .nav-link[data-target="view-chronos"] (Chronograph)
│       ├── .nav-link[data-target="view-tempus"] (TEMPUS)
│       ├── .nav-link[data-target="view-reports"] (Reports)
│       ├── .nav-link[data-target="view-observatory"] (Observatory)
│       ├── .nav-link[data-target="view-study"] (Study)
│       ├── .nav-link[data-target="view-artifact-inventory"] (Archive)
│       └── .nav-status > #mission-status.status-badge
└── #mission-body (main)
    ├── #view-dashboard.view-pane
    │   ├── .ops-panel (left sidebar, 280px)
    │   │   ├── .ops-header "OPERATIONAL SUMMARY"
    │   │   ├── #ops-content.ops-content > .ops-empty
    │   │   ├── #drop-zone.ops-drop-zone
    │   │   └── .ops-console > header + #live-console-feed
    │   └── .mission-workspace (right content)
    │       ├── #system-status-ticker (hidden)
    │       ├── .investigation-banner
    │       ├── #agent-terminal.agent-terminal
    │       │   └── .agent-terminal-columns
    │       │       ├── .agent-column.agent-column--smith > #agent-feed-smith
    │       │       ├── .agent-column.agent-column--47 > #agent-feed-evidence-association
    │       │       └── .agent-column.agent-column--watson > #agent-feed-watson
    │       ├── #ask-sherlock-panel + .investigation-workspace-shell
    │       │   └── .investigation-drawer
    │       └── .enhanced-case-cards
    ├── #view-vaults.view-pane (Evidence/Chambers)
    │   ├── .pane-header
    │   ├── #vault-content.pane-content > .chambers-workspace
    │   └── #premium-upsell-gate.upsell-gate
    ├── #view-chronos.view-pane (Chronograph)
    │   ├── .pane-header
    │   └── #timeline-bucket-list.pane-content
    ├── #view-tempus.view-pane (TEMPUS)
    │   ├── .pane-header
    │   └── #tempus-explorer-root.tempus-shell
    ├── #view-reports.view-pane
    │   ├── .pane-header
    │   └── #reports-root.reports-shell
    ├── #view-observatory.view-pane
    │   ├── .pane-header
    │   └── #observatory-root.observatory-shell
    ├── #view-study.view-pane
    │   ├── .pane-header
    │   └── #study-root.study-shell
    ├── #view-chronos-recovery.view-pane (hidden from nav)
    │   └── .chronos-console
    │       ├── .chronos-header
    │       ├── #recon-summary-strip
    │       └── .chronos-grid
    │           ├── .chronos-timeline-rail
    │           ├── .chronos-center
    │           └── .chronos-evidence-panel
    ├── #view-config.view-pane (hidden from nav)
    │   └── .pane-header + #config-content.pane-content
    └── #view-artifact-inventory.view-pane
        └── #artifact-inventory-root
```

## Appendix C — Route Table

| Route (Target ID) | Nav Label | Component | Static HTML ID | JS Module | Access |
|---|---|---|---|---|---|
| `view-dashboard` | My Cases | Dashboard | `#view-dashboard` | `dashboardSync.js` | Auth |
| `view-vaults` | Evidence | Chambers | `#view-vaults` | `dashboardSync.js` | Auth |
| `view-chronos` | Chronograph | Timeline | `#view-chronos` | `dashboardSync.js` | Auth |
| `view-tempus` | TEMPUS | TEMPUS Explorer | `#view-tempus` | `tempusExplorer.js` | Auth |
| `view-reports` | Reports | Reports | `#view-reports` | `investigationNotifications.js` | Auth |
| `view-observatory` | Observatory | Observatory | `#view-observatory` | `investigationObservatory.js` | Auth |
| `view-study` | Study | Study | `#view-study` | `study.js` | Auth |
| `view-artifact-inventory` | Archive | Artifact Inventory | `#view-artifact-inventory` | `artifactInventory.js` | Auth |
| `view-chronos-recovery` | (none) | Chronology Engine | `#view-chronos-recovery` | `dashboardSync.js` | Auth |
| `view-config` | (none) | Settings | `#view-config` | `dashboardSync.js` | Auth |

## Appendix D — State Table

| State Property | Module | Type | Persisted | Default |
|---|---|---|---|---|
| `currentUserId` | `app.js` | `string\|null` | No | `null` |
| `currentProjectId` | `app.js` | `string` | No | `appConfig.projectId` |
| `currentUserEmail` | `app.js` | `string\|null` | No | `null` |
| `userTier` | `app.js` | `string` | No | `"free"` |
| `maxPreviewItems` | `app.js` | `number` | No | `10` |
| `activeCaseId` | `dashboardSync.js` | `string\|null` | `localStorage` | `null` |
| `activeCaseName` | `dashboardSync.js` | `string\|null` | `localStorage` | `null` |
| `evidenceFilter` | `dashboardSync.js` | `string` | `localStorage` | `"primary"` |
| `vaultSearchText` | `dashboardSync.js` | `string` | No | `""` |
| `selectedDayKey` | `dashboardSync.js` | `string\|null` | No | `null` |
| `selectedHourKey` | `dashboardSync.js` | `string\|null` | No | `null` |
| `selectedArtifactId` | `dashboardSync.js` | `string\|null` | No | `null` |
| `selectedSourceId` | `dashboardSync.js` | `string\|null` | No | `null` |
| `selectedVaultArtifactId` | `dashboardSync.js` | `string\|null` | No | `null` |
| `selectedCandidateSessionId` | `dashboardSync.js` | `string\|null` | No | `null` |
| `chronosFeedMode` | `dashboardSync.js` | `string` | No | `"time"` |
| `recoveryRunning` | `dashboardSync.js` | `boolean` | No | `false` |
| `artifacts` | `dashboardSync.js` | `Array` | No | `[]` |
| `jobs` | `dashboardSync.js` | `Array` | No | `[]` |
| `sources` | `dashboardSync.js` | `Array` | No | `[]` |
| `scanResults` | `dashboardSync.js` | `Array` | No | `[]` |
| `timelineEvents` | `dashboardSync.js` | `Array` | No | `[]` |
| `agentLogs` | `dashboardSync.js` | `Array` | No | `[]` |
| Theme preference | `localStorage` | `string` | `localStorage` | `"system"` |
| Privacy accepted | `localStorage` | `string` | `localStorage` | — |
| Investigation ID | `localStorage` | `string\|null` | `localStorage` | `null` |

## Appendix E — Test Commands and Results

```
> Set-Location "D:\Sherlock_Copy"

> node --test tests/ingestion-progress.test.mjs tests/investigation-model.test.mjs tests/artifact-inventory-model.test.mjs tests/investigation-timeline.test.mjs tests/workspace-presentation.test.mjs tests/report-materialization.test.mjs
ℹ tests 47
ℹ suites 0
ℹ pass 47
ℹ fail 0
ℹ skipped 0
ℹ duration_ms 175.4902

> node --test tests/tempus-explorer-model.test.mjs tests/study-model.test.mjs tests/specialist-identity.test.mjs tests/narrative-pocket-watch.test.mjs tests/investigation-observatory-model.test.mjs tests/investigation-notifications-model.test.mjs tests/checkout-return.test.mjs tests/archive-typography.test.mjs
ℹ tests 38
ℹ suites 0
ℹ pass 38
ℹ fail 0
ℹ skipped 0
ℹ duration_ms 194.4086

Total: 85 passed, 0 failed, 0 skipped
```
