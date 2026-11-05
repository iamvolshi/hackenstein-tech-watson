# SHERLOCK UI Redesign — Opened Case Workspace

## 1. Summary

Assignment 004 redesigns the primary workspace shown when an active case is selected in SHERLOCK. The `#view-dashboard` pane is the central operating surface — it previously contained case cards (Assignment 003), the agent terminal (Mycroft/Wiggins/Lestrade), and the SHERLOCK investigation console as flat, un-structured children of `.mission-workspace-content`. This assignment introduces a structured case workspace with a clear visual hierarchy: workspace header, SHERLOCK briefing as primary content, specialist activity as supporting content, investigation controls, case activity feed, and metadata bar. All existing IDs, event handlers, data contracts, and backend behavior are preserved.

## 2. Starting Repository State

- **Branch:** `main`
- **Starting commit:** `80ea40f`
- **Working tree:** 7 modified files from Assignments 001–003 (`src/app.js`, `src/dashboardEnhancer.js`, `src/index.html`, `src/styles/chronos.css`, `src/styles/foundation.css`, `src/styles/mission-control.css`)
- **Untracked:** `docs/ui-redesign/` (Assignment 001–003 reports)
- **Original repository modified:** No (`D:\Sherlock` untouched)
- **Tests passing before:** 43 (6 workspace, 10 ingestion, 4 investigation, 7 timeline, 4 reports, 16 artifact-inventory)

## 3. Existing Workspace Implementation

### View Pane Structure (`src/index.html:129-156`)

```html
<div id="view-dashboard" class="view-pane">
    <aside class="ops-panel">...</div>
    <div class="mission-workspace"></div>
</div>
```

### Runtime DOM (`src/dashboardSync.js:396-414` / `ensureDashboardHost()`)

The `.mission-workspace` div is populated by `ensureDashboardHost()` which creates:

```
#dashboard-live-status.mission-workspace-content  (created once, cached in state.dashboardHostEl)
├── #system-status-ticker            (created by renderDashboard(), line 818)
├── .enhanced-case-cards             (created by dashboardEnhancer addCaseCardsContainer, via __sherlockEnhanceDashboard)
├── #agent-terminal                  (created by renderAgentTerminal(), line 1781)
│   ├── .agent-column--smith         (Lestrade — Evidence Integrity)
│   ├── .agent-column--47            (Wiggins — Evidence Association)
│   └── .agent-column--watson        (Mycroft — Investigation Coordinator)
└── #ask-sherlock-panel              (created by renderAskSherlock(), line 2262)
    ├── .ask-sherlock-header         (SHERLOCK label + status)
    ├── .ask-sherlock-messages       (conversation messages)
    └── .ask-sherlock-composer       (textarea + send button)
```

### Rendering Pipeline (`renderAll()`, line 2337)

```javascript
renderAll = → renderHeaderMetrics → renderOpsSummary → renderDashboard → renderVault → renderTimeline → renderAgentTerminal → renderAskSherlock
```

### Key Data Sources

| Data | Source | State Key |
|------|--------|-----------|
| Case name | `mountDashboardHeader()` (line 250) | `state.activeCaseName` |
| Case ID | `persistActiveCase()` (line 279) | `state.activeCaseId` |
| Artifacts | artifactStore subscription (line 2451+) | `state.artifacts`, `state.artifactTotals` |
| Sources | Firestore sources collection (line 2376+) | `state.sources` |
| Timeline events | Firestore timelineEvents collection (line 2406+) | `state.timelineEvents` |
| Agent logs | `subscribeToAgentTelemetry()` | `state.agentLogs` |
| Investigation ID | `sendSherlockMessage()` / `mountInvestigationWorkspace()` (line 2241+) | `state.investigationId` |
| Synthesis | Firestore investigations/*/synthesis/latest (line 2129+) | `state._synthesisInjected` |
| Reconstruction summary | `getCanonicalProjectSummary()` (line 103) | computed from state |

### Existing Investigation Controls

- "Open Case" / "View Live Investigation" / "Review Findings" / "Inspect Failure" / "View Report" — from case cards via `getPrimaryAction()` in `workspacePresentationModel.js:38`
- SHERLOCK chat (`sendSherlockMessage()`, line 2173)
- Investigation drawer (`mountInvestigationDrawer()`, line 2241)
- Agent terminal feeds (populated by `renderAgentTerminal()`, line 1781)
- Ops panel metrics, drop zone, console (in `.ops-panel`)

## 4. Files Changed

| File | Change | Type |
|------|--------|------|
| `src/dashboardSync.js` | Modified `ensureDashboardHost()` to create structured workspace; added `renderCaseWorkspace()`; modified `renderAgentTerminal()` to target workspace specialists area; modified `renderAskSherlock()` to target workspace main column | Source |
| `src/styles/mission-control.css` | Added ~290 lines of case workspace styles (`.case-workspace`, `.workspace-header`, `.workspace-body`, `.workspace-main`, `.workspace-side`, `.workspace-briefing`, `.workspace-activity`, `.workspace-specialists`, `.workspace-controls`, `.workspace-bottom`) | Styles |

### Not Modified

- `src/app.js`
- `src/index.html`
- `src/dashboardEnhancer.js`
- `src/componentLibrary.js`
- `src/ui.js`
- `src/investigationDrawer.js`
- `src/investigationModel.js`
- `src/study.js`
- `src/specialistIdentity.js`
- `src/workspacePresentationModel.js`
- `src/styles/foundation.css`
- `src/styles/chronos.css`

## 5. Case Workspace Header

The workspace header (`#workspace-header`) is rendered dynamically by `renderCaseWorkspace()` in `src/dashboardSync.js:429-467`.

**Structure:**
```
.ws-header-top
    .ws-header-name      ← state.activeCaseName
    .status-badge        ← clone of #mission-status (STABLE/PROCESSING/IDLE)
.ws-header-meta
    .ws-meta-item × N   ← artifact count, source count, event count
```

- Shows case name with truncation for long names
- Status badge is a clone of the existing shell `#mission-status` badge (preserves existing rendering)
- Metadata items (artifact count, sources, events) shown only when non-zero
- No fabricated metadata — only renders `state.artifactTotals`, `state.sources.length`, `state.timelineEvents.length`
- Separated from content by a thin bottom border
- Avoids duplicating the shell header's case name at equal visual weight (uses `--text-base` vs shell's `--text-base` for case value)
- Collapses gracefully on mobile

## 6. SHERLOCK Briefing

The briefing region (`#workspace-briefing`) is the visual center of the workspace. Rendered by `renderCaseWorkspace()` in `src/dashboardSync.js:470-508`.

**Structure:**
```
.briefing-header
    .briefing-eyebrow    "SHERLOCK Briefing"
    .briefing-status     message/reconstruction count or "No data"
.briefing-content
    .briefing-summary    ← reconstruction narrative from getCanonicalProjectSummary()
    .briefing-confidence ← confidence indicator (shown when confidence !== "--")
```

- Briefing text is built from `getCanonicalProjectSummary().summary` fields (filesProcessed, artifactRecords, timelineEvents, chronologyBuckets, artifactMessages, artifactCharacters, recoveredSessions, unresolvedFragments) — no fabricated content
- Content uses white-space: pre-wrap, max-width 65ch for readable line length
- Confidence indicator with `--color-verified` green when available
- Empty state shows "No reconstruction data yet. Upload sources to begin."
- Status line in the header shows " N messages · N records" for quick reference
- If `state._synthesisInjected` or `state.investigationId`, status updates to "Synthesis ready" / "Investigation in progress"

## 7. Specialist Activity

Specialist terminals (Lestrade, Wiggins, Mycroft) are rendered inside `.workspace-specialists` (the side column) by `renderAgentTerminal()` in `src/dashboardSync.js:1781-1818`.

**Key change:** `renderAgentTerminal()` now targets `#workspace-specialists` instead of inserting into the host root. The agent terminal DOM structure, feed logic, sorting, and styling remain unchanged.

- Specialist names retained: Lestrade, Wiggins, Mycroft
- Specialist colors retained: --smith, --agent47, --watson
- Terminal heading style with accent top border per specialist
- Timestamps preserved in agent thought entries
- Live/waiting states preserved
- Screen-reader labels preserved
- Inactive specialists appear naturally quieter (no activity = no thought entries)
- Falls below the briefing in the side column

## 8. Investigation Status and Controls

Investigation controls are rendered in `.workspace-controls` within the side column. The SHERLOCK console (`#ask-sherlock-panel`) is moved to the main column between the briefing and activity surface.

**Controls preserved (unchanged behavior):**

| Control | Function | Location |
|---------|----------|----------|
| SHERLOCK chat | `sendSherlockMessage()` (line 2173) | `#ask-sherlock-panel` in `.workspace-main` |
| Investigation drawer | `mountInvestigationDrawer()` (line 2241) | Initiated from SHERLOCK panel |
| Agent thought feeds | `renderAgentTerminal()` (line 1781) | `.workspace-specialists` |
| Case card CTAs | `dashboardEnhancer.js` case cards | `.enhanced-case-cards` below workspace |
| Case-level actions | Ops panel buttons | `.ops-panel` (unchanged) |

No loading states, empty states, or status wording were fabricated. The primary action remains on the case cards below. Investigation drawer access remains through the SHERLOCK chat panel.

## 9. Case Activity Surface

The case activity surface (`#workspace-activity`) provides a placeholder for case-level events. Located in the main column below the SHERLOCK briefing.

**Structure:**
```
.activity-header
    .activity-eyebrow    "Case Activity"
.activity-feed
    ← populated by future event rendering
```

Currently renders as an empty container with a header, ready for the timeline/event-feed content that will be wired in Assignment 005. The existing timeline events remain available in `state.timelineEvents` and are rendered in the Timeline (Chronograph) view pane (`#view-chronos`).

## 10. Supporting Metadata

The metadata bar (`#workspace-bottom`) is rendered by `renderCaseWorkspace()` in `src/dashboardSync.js:511-537`.

**Elements shown (only when data is available):**
- `ws-meta-id` — Case ID (`state.activeCaseId`) in monospace
- `ws-meta-detail` — Artifact totals (`state.artifactTotals.artifacts`, `.messages`, `.characters`)
- `ws-meta-warning` — "Processing…" spinner when `state.activeUploads` has active uploads
- `ws-meta-sync` — "Synced" indicator when a named case is active

All metadata is derived from existing state data. No fabricated totals.

## 11. Empty and Loading States

### No Case Selected
- `.case-workspace` has class `is-active` removed — it becomes `display: none`
- The case cards (from Assignment 003) remain visible below
- Ops panel shows its own empty state

### Case With No Reconstruction Data
- Briefing content shows "No reconstruction data yet. Upload sources to begin."
- Metadata bar shows only case ID
- No fabricated evidence or suggestions of data loss

### Workspace Loading
- `getCanonicalProjectSummary().hasData` being false causes the briefing to show empty state
- The existing loading states in case cards, agent terminal, and SHERLOCK panel remain intact

## 12. Warning and Failure States

Existing warning and failure states preserved:
- Ops panel shows deletion and upload failure dialogs (unchanged)
- Case cards show failed/cancelled status via `getCaseStatusPresentation()`
- SHERLOCK panel shows investigation failure messages via `appendSynthesisResult()`
- Agent terminal shows error-level thoughts with `.sem-error` class
- Status badge in shell header shows PROCESSING/STABLE/IDLE via `renderHeaderMetrics()`
- No warning or failure information is fabricated
- Non-color communication: status text, labels, icons supplement color indicators

## 13. Tempus Relationship

The Tempus frame (`#tempus-frame`) is maintained as a non-functional placeholder between the shell header and the workspace body. It remains:
- Below `#mission-header`, above `#sherlock-body`
- Controlled by MutationObserver in `src/app.js:296-299` (hidden when no case active)
- Visually quiet with `.tempus-placeholder` text
- Free of fabricated event data
- The case workspace aligns naturally beneath it (both are children of `#sherlock-body`)
- No duplicate Tempus placeholder inside the case workspace

## 14. Responsive Behavior

| Breakpoint | Layout | Details |
|------------|--------|---------|
| >1024px | Two-column | `.workspace-main` (flex:1) + `.workspace-side` (280px) |
| 1024px | Two-column, narrower side | `.workspace-side` width 220px |
| 768px | Single column | `.workspace-body` flex-direction: column; both sections stack |
| 390px | Single column, compact | Reduced padding/text sizes, header collapses |

CSS in `src/styles/mission-control.css:652-691`.

## 15. Accessibility

- Headings: `.briefing-eyebrow`, `.activity-eyebrow` provide region labels
- Non-color state communication: status badges with text, activity indicators with `title` attributes
- Focus-visible outlines preserved (inherited from `foundation.css:1065-1068`)
- Keyboard navigation: case cards have `tabindex="0"` and keydown handlers
- Loading announcements: `role="status"` and `aria-live="polite"` on case card loading states
- No nested interactive controls created by this assignment
- DOM order matches visual reading order (left-to-right, top-to-bottom)
- Touch targets: workspace controls have sufficient padding at mobile breakpoints

## 16. Behavior Preservation

| Behavior | Status | Verification |
|----------|--------|-------------|
| Authentication | Preserved | `src/app.js:304-339` unchanged |
| Case selection | Preserved | `dashboardEnhancer.js` card clicks unchanged |
| Case restoration | Preserved | `restoreActiveCase()` (line 289) unchanged |
| Case isolation | Preserved | State key `activeCaseId` unchanged |
| Opened-case title | Preserved | `mountDashboardHeader()` (line 250) unchanged |
| Reconstruction rendering | Preserved | `getCanonicalProjectSummary()` (line 103) unchanged |
| Investigation launch | Preserved | `sendSherlockMessage()` (line 2173) unchanged |
| Investigation retry | Preserved | Via case cards `getPrimaryAction()` unchanged |
| Investigation cancellation | Preserved | Via existing ops panel deletion flow |
| Investigation drawer | Preserved | `mountInvestigationDrawer()` (line 2241) unchanged |
| Specialist terminal | Preserved | `renderAgentTerminal()` logic unchanged, only target changed |
| Mycroft identity | Preserved | `AGENT_NAMES`, `AGENT_COLORS` in `telemetry.js` unchanged |
| Wiggins identity | Preserved | Same |
| Lestrade identity | Preserved | Same |
| SHERLOCK output | Preserved | `appendSynthesisResult()` unchanged |
| Case events | Preserved | Timeline event rendering in `#view-chronos` unchanged |
| Artifact count | Preserved | From `state.artifactTotals`, raw state value unchanged |
| Case identifier | Preserved | `state.activeCaseId` unchanged |
| Synchronization state | Preserved | `renderOpsSummary()` unchanged |
| Upload access | Preserved | Drop zone in `.ops-panel` unchanged |
| Navigation destinations | Preserved | `data-target` attributes unchanged |
| Shell collapse | Preserved | `#sherlock-nav` collapse toggle unchanged |
| Tempus placeholder | Preserved | `#tempus-frame` visibility controlled by existing observer |
| Account/sign-out | Preserved | Login button in `#mission-header` unchanged |
| Keyboard access | Preserved | Existing focus-visible styles |
| Case cards (Assignment 003) | Preserved | Full card grid renders below workspace |

## 17. Tests

- **Command:** `npm run test:workspace && npm run test:ingestion && npm run test:investigation && npm run test:timeline && npm run test:reports && npm run test:artifact-inventory`
- **Passed:** 43
- **Failed:** 0
- **Skipped:** 0
- **Syntax checks:** `node --check src/dashboardSync.js` + `node --check src/app.js` + `npm run syntax:frontend` (52 files) — all pass

No existing tests were modified. The new workspace structure does not change any DOM IDs or selectors referenced by tests. No new tests were added because no new business logic was introduced — only markup structure and styling changed.

## 18. Screens and States Inspected

Sections below reference the specific implementation details:

### Workspace Structure
- `src/dashboardSync.js:401-417` — `ensureDashboardHost()` creates `#case-workspace` with `#workspace-header`, `.workspace-body` (`.workspace-main` + `.workspace-side`), `#workspace-bottom`, and `#system-status-ticker`
- `src/dashboardSync.js:429-620` — `renderCaseWorkspace()` updates headers, briefing, and metadata

### SHERLOCK Briefing
- `src/dashboardSync.js:470-508` — Briefing content built from `getCanonicalProjectSummary()`
- `src/styles/mission-control.css:578-620` — Briefing styles (glass surface, bordered, readable max-width)

### Agent Terminal in Side Column
- `src/dashboardSync.js:1781-1792` — `renderAgentTerminal()` targets `#workspace-specialists`
- `src/styles/mission-control.css:644-647` — `.workspace-specialists` container

### SHERLOCK Panel in Main Column
- `src/dashboardSync.js:2262-2286` — `renderAskSherlock()` targets `#workspace-briefing` parent, inserts before `#workspace-activity`
- Original `#ask-sherlock-panel` structure, events, and drawer wiring unchanged

### Metadata Bar
- `src/dashboardSync.js:511-537` — Bottom bar with case ID, artifact totals, processing/synced indicators
- `src/styles/mission-control.css:660-682` — Styling

## 19. Known Limitations

1. **Case activity feed** (`#workspace-activity`) is empty — the existing timeline events are rendered in `#view-chronos`, not duplicated here. Assignment 005 could populate this from `state.timelineEvents`.
2. **Investigation controls** (`#workspace-controls`) is empty — existing controls remain on case cards and in the ops panel. Assignment 005 could add state-aware action buttons here.
3. **Briefing text** is computed from reconstruction stats rather than drawn from a dedicated API. This matches the no-fabricated-data constraint.
4. **Synthesis status** in the briefing header uses `state._synthesisInjected` as a proxy for completion — this matches existing logic in `subscribeToSynthesis()` (line 2143).
5. **No dedicated error state** renderer within the case workspace — errors continue to surface through the existing ops console and SHERLOCK panel.
6. **Two-column layout** at 768px may feel tight for some content — the single-column stack at 768px is the safe path; a narrower side-column could be tuned in a follow-up.

## 20. Recommended Scope for Assignment 005

**Ingestion entry surface.** The ops panel drop zone and upload console are the primary way evidence enters SHERLOCK, but they currently sit in a narrow sidebar with minimal visual hierarchy. Redesigning the ingestion experience — progress tracking, file validation feedback, post-upload reconciliation, and the relationship between uploads and the Chronology Engine — would significantly improve the first-time user experience and the evidence pipeline's perceived reliability. This surface is also well-bounded: it touches `src/ui.js` (upload progress rendering), the drop zone in `src/index.html`, and the Chronos recovery workflow, but does not require changes to Firestore schemas, investigation logic, or specialist systems.
