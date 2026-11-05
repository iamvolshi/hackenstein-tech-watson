# SHERLOCK UI Redesign — Chronograph Timeline

## 1. Summary

The Chronograph timeline view (`#view-chronos`, rendered by `dashboardSync.js:renderTimeline()`) was redesigned from a heavyweight pocket-watch layout with glass cards and Tailwind utilities into a compact, vertical-timeline surface using the glass-morphism design tokens from Assignments 002–007. Event cards were replaced with compact rail-based rows showing date/time, certainty dot, title, detail, project/source metadata, and evidence-link buttons. All existing timeline event retrieval, ordering, grouping, filtering, date formatting, confidence states, project associations, source relationships, evidence links, reconstruction summaries, and event handlers are preserved.

---

## 2. Starting Repository State

- Branch: `main`
- Starting commit: `80ea40f` (Complete Sprint 1.5R)
- Working tree includes modifications from Assignments 002–007
- Prior redesign reports: `docs/ui-redesign/assignment-00[1-7]*.md`

---

## 3. Existing Chronograph Implementation

| Property | Value |
|---|---|
| Navigation target | `#view-chronos` (`index.html:165`) |
| View role | Full-page pane within `#mission-body` |
| Render function | `dashboardSync.js:renderTimeline()` (line 979) |
| Primary data source | `state.timelineEvents` (Firestore `users/{uid}/projects/{pid}/timelineEvents` at line 2625) |
| Artifact timeline | `normalizeArtifactTimeline()` (line 753) |
| Scan timeline | `normalizeEvidenceTimeline()` / `normalizeScanResult()` |
| Job timeline | `normalizeJob()` |
| Sorting | By `sortAt` descending (`right.sortAt - left.sortAt` at line 992) |
| Date grouping | `groupEventsByDate()` from `ui/formatters.js` — buckets: Today, This Week, Earlier This Month, Older |
| Card rendering | `buildCard()` from `dashboard/cards.js` (line 30) — `.timeline-card` articles |
| Event schema | `normalizeTimelineEvent()` (line 725): `{ sortAt, timeLabel, title, detail, kindLabel, label, tone, status, icon, meta[], actionArtifactId, actionLabel }` |
| Confidence/status | `confidenceState` field → `status` property: `confirmed`/`inferred`/`logged`/etc. |
| Evidence linking | `actionArtifactId` → `data-open-evidence-id` attribute on buttons |
| Evidence handler | `dashboardSync.js:2492-2500` — clicks `[data-target="view-vaults"]` + artifact ID |
| Previous layout | `.pocket-watch-workspace` with `.pocket-watch-index-header` (gold-accent header, "CHRONOS RECOVERY CHAMBER" eyebrow), `.recovery-brief-verdict`, `.recon-summary`, `.scan-results-panel`, `.timeline-feed` with Tailwind spacing |

---

## 4. Chronograph and Chronology Engine Relationship

The timeline model (`investigationTimelineModel.js`) and the Chronograph view are separate subsystems:

- **Chronograph** (`#view-chronos`, `renderTimeline()`) is the full-page user-facing timeline of recovered temporal events. It consumes normalized data from `state.timelineEvents`, artifacts, scan results, and jobs.
- **Chronology Engine / Investigation Timeline Model** (`investigationTimelineModel.js`) provides utility functions (`toMillis`, `isMilestone`, `isGroupable`, `sortTimelineEvents`, `groupTimelineEvents`, `getCategoryMeta`) used for processing and grouping timeline events, but is not the renderer. These functions are also used by other views (e.g., Study replay).
- The terms "Chronology" and "Chronograph" are distinct in the codebase. "Chronology" appears in the dashboard header strip (`.chronology-engine`, line 2 of chronos.css) and in utility model code. "Chronograph" is the name used in the `#view-chronos` pane title.

---

## 5. Chronograph and Tempus Separation

- **Chronograph** (`#view-chronos`): Full-page detailed timeline of recovered events. Now uses `.chronograph-view` layout with compact toolbar, date-grouped vertical rail, and event rows.
- **Tempus** (`#tempus-frame` in `index.html`): Persistent high-level yearly strip under the application header. Remains a non-functional placeholder. No data is shared or synchronized between Chronograph and Tempus. No timeline spikes, event density, month navigation, project colors, or scroll synchronization has been added.

---

## 6. Files Changed

| File | Change |
|---|---|
| `src/dashboardSync.js` | `renderTimeline()` (lines 979–1114) completely rewritten: new `.chronograph-view` markup with toolbar, compact brief/metrics, latest records section, vertical rail timeline, and event rows; removed Tailwind classes, `buildCard()` usage, `.pocket-watch-*` classes, and `#brief-*` wiring (unused in baseline) |
| `src/styles/chronos.css` | Added ~300 lines of new `.chronograph-*` styles using glass-morphism tokens; added responsive breakpoints at 900px and 600px; added reduced-motion support |

---

## 7. Header

**Before:** `.pocket-watch-index-header` — gold-accent border, "CHRONOS RECOVERY CHAMBER" eyebrow, "Chronograph" title, subtitle about data sources, evidence-filter badge, and "Sync Index" button (`#refresh-timeline-btn`).

**After:** `.chronograph-toolbar` — compact horizontal bar with `var(--glass-bg)` background, `var(--glass-border)` border:
- Left: "CHRONOGRAPH" title (`.chronograph-title`) + event count (`.chronograph-count`)
- Right: "Sync Index" button (`.chronograph-sync-btn`, preserves `#refresh-timeline-btn` ID)

Preserved:
- `#refresh-timeline-btn` ID and click handler (`dashboardSync.js:1085-1092`)
- Event count always truthful (from `timelineRecords.length.toLocaleString()`)
- No hero section, decorative copy, or oversized branding

---

## 8. Timeline Controls

The existing implementation has only one control: the Sync Index button (`#refresh-timeline-btn`). No search, certainty filter, project filter, source filter, date range, or sort controls existed in the baseline. No new controls were fabricated.

| Control | Behavior preserved |
|---|---|
| Sync Index | `subscribeToData()` re-subscription on click |
| No filters | No filter controls existed; none added |

---

## 9. Timeline Axis

**Before:** No visual timeline rail. Events were rendered as `.timeline-card` articles in a vertical stack grouped by date buckets (Today/This Week/etc.) with Tailwind spacing.

**After:** A restrained vertical rail on the left side of each event row:

```
┌──────────────────────────────────────────────┐
│ Today                    3 events             │
├──────┬─────┬─────────────────────────────────┤
│ Jul 22│ ●  │ Event title          CONFIRMED   │
│       │    │ Event detail text                │
│       │    │ Project X · Source Y · [evidence]│
├──────┼─────┼─────────────────────────────────┤
│ Jul 22│ ●  │ Next event           INFERRED    │
└──────┴─────┴─────────────────────────────────┘
```

- Rail: 1px vertical line (`var(--sherlock-border)`) connecting dots
- Dot: 10px circle, color-coded by certainty
- No canvas, SVG, charting library, animated playback, or proportional time scaling

---

## 10. Date and Time Presentation

Preserved:
- `formatTime()` from `dashboard/shared.js` — uses `toLocaleString([], { month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" })`
- `timeLabel` from `normalizeTimelineEvent()` — shows formatted date/time for each event
- `sortAt` — numeric millisecond timestamp for ordering
- Date precision: preserved through the backend `occurredAt`/`timestampMarker` field
- No fabricated dates or times for unknown events
- Unknown dates remain "Pending" (via `formatTime` fallback)

Display:
- Date/time in left column of event row (`.chronograph-event-time`)
- Monospace font (`var(--font-mono)`)
- `var(--sherlock-faint)` color
- Full timestamp accessible via title attribute (not added — not in baseline)

---

## 11. Event Rows

**Before:** `.timeline-card` article with top section (time + badges), body section (icon + title + detail + progress bar + meta + evidence link), using `buildCard()` from `dashboard/cards.js`.

**After:** `.chronograph-event` row with a 3-column grid:

| Column | Width | Content |
|---|---|---|
| `.chronograph-event-time` | 120px | Date/time label |
| `.chronograph-event-rail` | 20px | Vertical dot + rail |
| `.chronograph-event-content` | 1fr | Title, certainty badge, detail, meta tags, evidence link |

Event content hierarchy:
1. **Title** (`.chronograph-event-title`) — `var(--text-sm)`, `font-weight-medium`, `var(--sherlock-secondary)`
2. **Certainty badge** (`.chronograph-event-certainty`) — compact uppercase label with colored border
3. **Detail** (`.chronograph-event-detail`) — secondary text, wraps safely
4. **Meta tags** (`.chronograph-meta-tag`) — project association, source association
5. **Evidence link** (`.chronograph-evidence-link`) — `data-open-evidence-id` button

Preserved:
- All `record.title`, `record.detail`, `record.timeLabel` values
- `record.meta[]` for project/source/evidence strings
- `data-open-evidence-id` attribute on evidence buttons
- Evidence action handler (via event delegation on `[data-open-evidence-id]` in `dashboardSync.js:2492`)
- No fabricated summaries or client-side rewriting

---

## 12. Certainty and Event Status

Preserved:
- `confidenceState` field → `status` property in `normalizeTimelineEvent()` (line 738)
- Values: `confirmed`, `inferred`, `unresolved`, `logged` (fallback)
- `tone` mapping: emerald → confirmed, purple → inferred, slate → default

Presentation:
- Certainty badge (`.chronograph-event-certainty`) shows text label with colored border:
  - `confirmed`: `var(--color-verified)` (green) text + border
  - `inferred`: `var(--color-info)` (cyan) text + border
  - `unresolved`: `var(--color-warning)` (amber) text + border
  - `logged`: `var(--sherlock-faint)` (grey) text + border
- Rail dot color matches certainty:
  - `confirmed`: green dot + subtle green glow
  - `inferred`: cyan dot + subtle cyan glow
  - `unresolved`: amber dot + subtle amber glow
  - `logged`: grey dot
- Status is communicated with **both** text label and color — not color-only
- No fabricated confidence percentages, checkmarks implying legal proof, or arbitrary verification symbols

---

## 13. Project and Narrative Associations

Preserved:
- `meta` array from `normalizeTimelineEvent()` includes `Project ${data.project}` when `data.project` exists (line 741)
- Project string displayed as a `.chronograph-meta-tag` in the event meta area
- Unassigned events have no project tag shown (no fabricated `null` display)
- Event visibility unchanged by project association

---

## 14. Sources and Evidence Links

Preserved:
- `sourceIds[0] || sourceId` → `Source ${shortId(...)}` meta string (line 745)
- `"No source link"` fallback when no source available (line 745)
- `actionArtifactId` from first `artifactIds[0] || evidenceIds[0]` (line 748)
- `data-open-evidence-id` attribute on `.chronograph-evidence-link` buttons
- Evidence link handler via `dashboardSync.js:2492-2500` (clicks `[data-target="view-vaults"]` + artifact element)

Presentation:
- Source tag shown with `var(--color-info)` color when present
- Evidence link button with icon + label, hover background
- Evidence reference unavailable when no `actionArtifactId` (no button rendered)

---

## 15. Event Detail Surface

The existing implementation does not have an inline-expansion, side-panel, modal, or separate view for individual event details. Events are rendered as single-row entries with their full title, detail, and metadata visible. No detail surface existed in the baseline; none was added.

Evidence navigation is the primary action (clicking "Open supporting evidence" navigates to `#view-vaults` and focuses the artifact). This behavior is preserved.

---

## 16. Temporal Grouping

Preserved:
- `groupEventsByDate()` from `ui/formatters.js:36` — buckets events into Today, This Week, Earlier This Month, Older based on `sortAt`
- Event order within each group: sorted descending by `sortAt` (from `timelineRecords` sort at line 992)

Presentation:
- Groups rendered as `.chronograph-group` with sticky header (`.chronograph-group-header`):
  - Short line (`.chronograph-group-line`)
  - Label (`.chronograph-group-label`) — uppercase, `var(--sherlock-muted)` color
  - Count (`.chronograph-group-count`) — right-aligned event count
- Groups separated by subtle border
- Group header sticky at top for long lists

---

## 17. Temporal Gaps

No reserved gap indicators were added. The existing `groupEventsByDate()` buckets provide coarse temporal grouping (today/this week/earlier this month/older). No fabricated gap markers, proportional whitespace, or duration labels exist — the date precision does not support reliable gap calculation across all event types.

---

## 18. Contradictions and Unresolved Events

- Contradiction/unresolved state is represented via `confidenceState` values `"unresolved"` from the backend
- `normalizeTimelineEvent()` at line 738 passes `confidenceState` through to the `status` property
- `.chronograph-event-certainty--unresolved` and `.chronograph-event-dot--unresolved` handle amber visual treatment
- Linked evidence remains accessible for unresolved events
- No new contradiction detection, conflict resolution, or fabricated explanation
- Specialist assignment status is not mixed with event certainty

---

## 19. Loading and Empty States

Preserved:
- Empty state: rendered when `timelineRecords.length === 0`
- Shows timeline icon, "No timeline events" heading, "Upload a file to generate timeline events and scan results for this case." message
- Loading state: existing behavior — empty until Firestore subscriptions populate data

Presentation:
- `.chronograph-empty` with dashed border, centered layout, icon in `var(--sherlock-faint)`
- No fake content, skeleton rows, or artificial delay
- Reconstruction summary and recovery brief still shown (provide context even when no events)
- Reduced-motion support via `prefers-reduced-motion` media query

---

## 20. Warning and Error States

Preserved:
- Reconstruction errors from `state.recoveryResult` passed through unchanged
- `getCanonicalProjectSummary()` handles missing data gracefully (returns confidence "--" and zero counts)
- Console logs for timeline refresh failures (via `state.addConsoleLog`)
- No fabricated error messages or hidden failure states
- Missing dates are not treated as system failure (events without `occurredAt` get `sortAt: 0` and "Pending" time label)

---

## 21. Scale and Performance

Preserved:
- Same Firestore query: `onSnapshot(query(collection(db, "users", state.user.uid, "projects", state.projectId, "timelineEvents"))` (line 2625)
- Same data normalization pipeline: `normalizeTimelineEvent`, `normalizeArtifactTimeline`, `normalizeScanResult`, `normalizeJob`
- No new Firestore queries, limits changed, or pagination added
- No infinite scrolling — all events loaded per existing subscription
- No per-row global listeners — evidence links use delegation via `dashboardSync.js:2492-2500`
- No duplicate hidden timelines or expensive DOM measurement loops

---

## 22. Responsive Behavior

| Breakpoint | Behavior |
|---|---|
| >900px | Full 3-column event row (120px time + 20px rail + 1fr content) |
| ≤900px | Event row narrows to 90px time column |
| ≤600px | Single-column layout: time above, rail hidden, content full width; toolbar wraps; metrics stack; records grid single column |

### Desktop (>900px)
- Toolbar with title + count + sync button
- Brief and metrics bar
- Latest records section (grid of event rows)
- Timeline with date group headers, vertical rail, event rows
- Compact but readable event density

### Mobile (≤600px)
- `.chronograph-view` padding reduced to `var(--space-2)`
- Event rows become single column: time on its own row (smaller font), rail hidden, content full width
- Metrics stats shrink to `min-width: 80px`
- Records grid becomes single column
- Toolbar wraps on narrow screens

### All breakpoints
- No separate mobile data model
- Previous redesign surfaces (shell, dashboard, workspace, evidence, investigation drawer) remain intact
- Investigation bottom sheet remains intact

---

## 23. Accessibility

- Heading hierarchy: `h2` for "CHRONOGRAPH" title
- `chronograph-count` provides event count as readable text
- `chronograph-group-label` provides group date labels
- `chronograph-event-dot` uses color + contextual position (left rail)
- `chronograph-event-certainty` uses text label + border color — not color-only
- `data-open-evidence-id` buttons provide accessible names via button text + icon
- `#refresh-timeline-btn` is a native `<button>`
- No ARIA tree/grid roles used
- Focus visible on interactive elements (buttons via default browser behavior)
- `prefers-reduced-motion` disables all transitions
- Text scaling supported via `var(--text-*)` tokens
- Rail is decorative only — chronology is communicated through text labels (date/time group headers + event times)

---

## 24. Behavior Preservation

| Behavior | Status |
|---|---|
| Authentication | Unchanged |
| Active case selection | Unchanged |
| Case restoration | Unchanged |
| Case isolation | Unchanged (`timelineEvents` under `users/{uid}/projects/{pid}`) |
| Chronograph navigation | `#view-chronos` unchanged |
| Timeline loading | Unchanged (Firestore onSnapshot) |
| Timeline rendering | New markup, same data (normalizeTimelineEvent pipeline) |
| Timeline event IDs | Unchanged (docSnap.id in normalizeTimelineEvent) |
| Event ordering | Unchanged (`right.sortAt - left.sortAt` descending) |
| Date rendering | Unchanged (`formatTime()` from dashboard/shared.js) |
| Date precision | Unchanged (backend `occurredAt`/`timestampMarker`) |
| Unknown dates | Unchanged ("Pending" fallback) |
| Certainty rendering | Unchanged (`confidenceState` → `status`) |
| Project associations | Unchanged (`data.project` via meta array) |
| Unassigned events | Unchanged (no fabricated project) |
| Source associations | Unchanged (`sourceIds[0] || sourceId` via meta array) |
| Artifact links | Unchanged (`data-open-evidence-id` attribute) |
| Event selection | Unchanged (no selection existed in baseline) |
| Event detail | Unchanged (no detail panel existed in baseline) |
| Search | Unchanged (no search existed in baseline) |
| Filters | Unchanged (no filters existed in baseline) |
| Sorting | Unchanged (descending by sortAt) |
| Pagination/batching | Unchanged (no pagination in baseline) |
| Bounded scans | Unchanged |
| Reconstruction relationship | Unchanged |
| Rebuild behavior | Unchanged (`subscribeToData()` on refresh) |
| Stale-event removal | Unchanged (Firestore real-time) |
| Loading state | Unchanged (data-driven) |
| Empty timeline | New presentation, same content |
| Navigation access | Unchanged |
| Evidence access | Unchanged (`[data-target="view-vaults"]`) |
| Account access | Unchanged |
| Sign-out access | Unchanged |
| Keyboard access | Unchanged |
| Mobile access | Unchanged (responsive single-column) |
| Tempus remains inactive | Unchanged |
| Assignment 002–007 | All intact |
| Investigation drawer | Intact |

---

## 25. Tests

- **Commands run (all passing):**
  - `npm run test:timeline` — 7/7
  - `npm run test:investigation` — 4/4
  - `npm run test:workspace` — 6/6
  - `npm run test:artifact-inventory` — 16/16
  - `npm run test:ingestion` — 10/10
  - `npm run test:reports` — 4/4
  - `node --test tests/archive-typography.test.mjs tests/narrative-pocket-watch.test.mjs tests/specialist-identity.test.mjs tests/study-model.test.mjs tests/tempus-explorer-model.test.mjs tests/checkout-return.test.mjs tests/investigation-notifications-model.test.mjs tests/investigation-observatory-model.test.mjs` — 38/38
- **Total passed:** 85 tests
- **Failed:** 0
- **Skipped:** 0
- **Syntax checks:** `node --check` on `dashboardSync.js`, `app.js`, `ui.js`, `investigationDrawer.js` — all pass
- `npm run syntax:frontend` — 52 files pass

---

## 26. Screens and States Inspected

- Toolbar with "CHRONOGRAPH" title, event count, "Sync Index" button
- Workspace Recovery brief (green accent)
- Recon summary metrics row (4-6 stats)
- Latest records section (grid of top 3 events)
- Timeline feed with date-grouped sections (Today / This Week / Earlier This Month / Older)
- Each group with sticky header, line, label, count
- Event rows with time, rail dot, title, certainty badge, detail, meta tags, evidence link
- Confirmed events: green dot + green "Confirmed" badge
- Inferred events: cyan dot + cyan "Inferred" badge
- Unresolved events: amber dot + amber "Unresolved" badge
- Logged/default events: grey dot + grey "Logged" badge
- Empty state: dashed border, timeline icon, explanation text
- Responsive layout at >900px, ≤900px, ≤600px
- Reduced-motion query

---

## 27. Known Limitations

1. **No search, filter, or sort controls.** The baseline implementation had none. No controls were fabricated. Users navigate the timeline by date grouping only.
2. **No event detail expansion.** Events show all available data inline (title, detail, meta). No expand/collapse, modal, or side panel exists.
3. **No pagination.** All events from the Firestore subscription are rendered at once. Large evidence collections may affect render performance — same as baseline.
4. **Date grouping is coarse.** `groupEventsByDate()` uses 4 hardcoded buckets (Today/This Week/Earlier This Month/Older). Precise date labels are not used due to varying event date precision.
5. **Tempus remains non-functional.** No data is shared between Chronograph and the persistent Tempus strip.

---

## 28. Recommended Scope for Assignment 009

**Study and investigation activity view** — `#view-study` in `index.html:197-199`, rendered by `createStudy()` from `src/study.js`. This is the real-time investigation activity surface that shows specialist work as it progresses. It was mentioned in the Assignment 007 report as a candidate and remains the most impactful untouched surface — investigation activity is the core operational view users interact with during active investigations.
