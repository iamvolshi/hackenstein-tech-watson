# SHERLOCK UI Redesign — Study and Investigation Activity

## 1. Summary

Assignment 009 redesigned the Study view (`#view-study`) from a card-based timeline into a compact, glass-token-based operational investigation record. The `render()` function in `src/study.js` was rewritten to produce a vertical `.study-view` layout with toolbar, lifecycle context, controls, and a scrollable activity stream of `.study-activity-row` elements. All existing data contracts, subscriptions, sorting, filtering, event-building, specialist identity, and navigation behavior are preserved. The old `.study-narrative-*` CSS was removed from `src/styles/investigation.css` and replaced by new `.study-*` styles in `src/styles/study.css`. The pane header in `index.html` was updated to remove the "LIVE" badge and use an operational subtitle.

## 2. Starting Repository State

- Branch: main
- Commit: `7abc80d` — `ui: redesign primary sherlock investigation surfaces`
- Working tree: clean
- Remote: synchronized with `origin/main`
- Original repository (`D:\Sherlock`): not modified

## 3. Existing Study Implementation

The Study view existed as a standalone operational view rendered by `src/study.js`. Key characteristics discovered during inspection:

### Navigation and Mounting
- Nav button: `[data-target="view-study"]` at `src/index.html:114`
- Pane root: `#view-study` at `src/index.html:197`
- Mount container: `#study-root` at `src/index.html:199`
- Module initialization: `src/app.js:134` — `createStudy({ root: document.getElementById("study-root") })`
- Session hook: `src/app.js:317,325` — `study.setSession(null)` / `study.setSession(user)`
- Activation: `src/app.js:335-336` — URL param `?view=study` activates via `activateWorkspaceView("view-study")`

### Renderer (`src/study.js`, 381 lines)
- Factory function: `createStudy({ root })` at line 27
- Internal state: user, investigations[], selectedId, data{}, category, search, showReplay, loading
- Rendering pipeline: `render()` → `buildStudyEvents()` → `filterStudyEvents()` → `sortTimelineEvents()` → `groupTimelineEvents()` → cards via `TimelineCard()` + custom milestone cards + event groups
- Event helpers: `renderSingleEvent()` (line 229) and `renderEventGroup()` (line 274) produce card-based `.timeline-entry` markup via `componentLibrary.js`
- Replay: `createCaseReplay()` from `src/caseReplay.js`

### Data Sources (subscriptions in `subscribeInvestigation()`, lines 326-361)
| Stream | Type | Count |
|--------|------|-------|
| `investigations` collection | List query (where userId) | 1 |
| Investigation doc `rootRef` | Single doc snapshot | 1 |
| 11 subcollections: plans, assignments, tasks, evidence, findings, decisions, telemetry, llmCalls, questions, cycleEvents, claims | Collection snapshots | 11 |
| `synthesis/latest` doc | Single doc snapshot | 1 |
| 4 intelligence subcollections: priorityQueue, domainConfidence, evidenceWeights, informationGaps | Single doc snapshots | 4 |
| **Total** | | **18** |

### Event Schema (`src/studyModel.js:26-29`)
```js
{ id, category, timestamp, title, message, specialist, status, technical }
```
- Categories: lifecycle, questions, evidence, findings, specialists, llm, reports, reasoning, trust, errors
- Specialists mapped through `specialistIdentity()` (src/specialistIdentity.js): Mycroft (`watson`/`theco`), Wiggins (`agent_47`), Lestrade (`smith`), SHERLOCK (`sherlock`), reasoning_specialist, timeline_specialist, claim_specialist
- Events built by `buildStudyEvents()` (235 lines in studyModel.js)
- Filtered by `filterStudyEvents()` with category + search

### Previous CSS
- `src/styles/study.css` (4 lines): `.study-shell`, `.study-toolbar`, `.study-filters`, `.study-feed`, `.study-event` — bare-minimum Tailwind-style classes
- `src/styles/investigation.css` lines 588-615: `.timeline-entry` card-based styles
- `src/styles/investigation.css` lines 754-771: `.study-narrative`, `.study-narrative-header`, `.study-narrative-filter`

## 4. Study, Investigation Drawer, and Chronograph Boundaries

- **Study** (`#view-study`): Operational investigation activity — specialist output, findings, contradictions, questions, synthesis, lifecycle phase. Distinct renderer in `src/study.js`. No overlap with `src/investigationDrawer.js`.
- **Investigation Drawer** (`src/investigationDrawer.js`): Plan review, approve/start, lifecycle state, assignment summaries, final synthesis. Shares no DOM or subscription state with Study.
- **Chronograph** (`#view-chronos` via `src/dashboardSync.js`): Reconstructed historical case events from evidence. No data sharing with Study.
- Specialist terminals: Separate navigation targets (Observatory).

## 5. Study and Main Workspace Activity Relationship

The opened-case workspace (`mission-workspace`) created by Assignment 004 contains an activity area placeholder. This placeholder is not linked to Study. The workspace uses `workspacePresentationModel.js` to extract `getLatestMeaningfulActivity()` for compact summary display only — it is not a full activity stream.

## 6. Files Changed

| File | Change |
|------|--------|
| `src/index.html` | Updated `#view-study` pane-header — removed "LIVE" badge, updated subtitle to "Operational investigation activity and specialist output" |
| `src/study.js` | Rewrote `render()`, `renderSingleEvent()`, `renderEventGroup()` — replaced card-based timeline with compact operational record layout; imported `getCaseStatusPresentation`, `progressivePhaseLabel`, `progressivePhaseDescription`, `formatRelativeTime`; added `getSpecialistColor()`, `getCategoryVariant()`, `formatTimestamp()` helpers |
| `src/styles/study.css` | Replaced 4 lines of minimal styles with ~450 lines of comprehensive `.study-view`, `.study-toolbar`, `.study-inv-context`, `.study-banner`, `.study-controls`, `.study-activity-stream`, `.study-activity-row`, `.study-group`, `.study-activity-body`, `.study-activity-header`, `.study-activity-rail`, `.study-tech-*`, `.study-empty`, `.study-summary`, responsive breakpoints, reduced-motion |
| `src/styles/investigation.css` | Removed `.study-narrative`, `.study-narrative-header`, `.study-narrative-filter` styles (lines 754-771); kept `.study-replay`, `.replay-*`, `.skeleton-*`, `.timeline-*` styles for backward compatibility with caseReplay.js and componentLibrary.js |

## 7. Study Shell

Root: `#view-study` (unchanged). Container: `#study-root` with class `.study-shell` (unchanged). Shell renders the new `.study-view` flex column layout.

The pane-header was updated:
- Removed: `<span class="status-badge status-active">LIVE</span>`
- Updated subtitle: "Watch SHERLOCK build the investigation in real time" → "Operational investigation activity and specialist output"

## 8. Study Header (Toolbar)

`.study-toolbar` — compact 36px strip with:
- **Left**: `.study-toolbar-title` ("STUDY" uppercase semibold) + `.study-toolbar-context` showing investigation objective/title and progressive phase label
- **Right**: `.study-count-badge` (event count) + `.study-action-btn` ("Replay" or "Live")

Below the toolbar, `.study-inv-context` shows:
- `.study-inv-state` — color-coded state badge (verified/active/info/reasoning/warning/contradiction/historical)
- `.study-inv-desc` — phase description from `progressivePhaseDescription()`
- `.study-inv-time` — relative time from `formatRelativeTime()`

## 9. Activity Stream

`.study-activity-stream` — scrollable `<section role="list">` containing:
- Date-grouped sections with `.study-date-header` sticky headers
- Activity rows (`.study-activity-row[role="listitem"]`)
- Event groups (`.study-group` with expandable children)
- `.study-summary` footer showing event count / day count

Preserved: `buildStudyEvents()` output, `filterStudyEvents()` filtering, `sortTimelineEvents()` ordering, `groupTimelineEvents()` grouping, date grouping by `toLocaleDateString()`.

## 10. Activity Row Anatomy

Each `.study-activity-row` uses a 3-column grid (`60px 14px 1fr`):

```
.study-activity-time   .study-activity-rail   .study-activity-body
    12:34 PM                  ●                [specialist · role · type · status]
                                                Primary message text
                                                [Technical details ▾]
                                                [Evidence: abc…] [Open Terminal]
```

- **Time**: `font-mono`, right-aligned, shows time (today) or date+time (older)
- **Rail**: 1px vertical line + colored dot (`--dot-color` from specialist color). Milestone events get a larger dot with glow. Error events get a red-tinted background.
- **Body**: Header row with specialist name (accent color via `--spec-color`), role title, activity type, category-variant status badge. Below: message text (word-wrap safe). Expandable technical details section. Action links for evidence and terminal navigation.

## 11. Specialist Identity and Roles

Preserved exactly: `specialistIdentity()` mapping from `src/specialistIdentity.js`.

| Specialist | ID(s) | Display | Color |
|-----------|-------|---------|-------|
| Lestrade | `smith` | Lestrade, Evidence Integrity Specialist | `#5ee6a8` |
| Wiggins | `evidence_association_specialist` | Wiggins, Evidence Association Specialist | `#d8b85a` |
| Mycroft | `watson`, `theco` | Mycroft, Investigation Coordinator | `#55d6e8` |
| SHERLOCK | `sherlock` | SHERLOCK, Investigative Conclusion | `#e8eef7` |
| Reasoning | `reasoning_specialist` | Moriarty & Adler, Reasoning & Challenge Engine | `#c084fc` |
| Chronos | `timeline_specialist` | Chronos Specialist, Chronological Sequence Analyst | `#f2b84b` |
| Knowledge | `claim_specialist` | Knowledge Specialist, Claim & Knowledge Synthesizer | `#38bdf8` |

Specialist color rendered as:
- Colored badge in `.study-activity-specialist` via CSS `--spec-color`
- Colored dot in the rail via CSS `--dot-color`
- No full-card fills, no avatars, no pulsing indicators

## 12. Findings

Findings rendered by `buildStudyEvents()` from `data.findings[]`, `data.decisions[]`, `data.hypotheses[]`, `data.assumptions[]`, `data.reasoningSessions[]`, etc. Each becomes a study event with:
- Category: `findings`
- Title: "Finding", "Hypothesis updated", "Alternative hypothesis", etc.
- Message: finding summary or text
- Specialist: agent field
- Status: `recorded`, `active`, `produced`, etc.
- Technical: `{ evidenceIds, artifactIds, confidence, taskId }`

Preserved: finding IDs, text, agent ownership, evidence IDs, confidence. No truncation of essential meaning, no fabricated source counts, no checkmarks implying verification.

## 13. Contradictions and Challenges

Contradictions appear through:
- `data.challengeQueue[]` → "Challenge queued" events (category: findings)
- `data.challengeSessions[]` → "Challenge passed/identified issues" events (category: findings)
- `data.stressTests[]` → "Stress test completed" events (category: findings)

Preserved: claim IDs, challenge status (`passed`, `attention`), specialist (`reasoning_specialist`), hypothesis/assumption counts, timestamps, ordering. Contradiction state visible via status badge and category variant. Not presented as system errors.

## 14. Questions and Unresolved Work

Questions from `data.plans[]` (category: questions) and `data.questions[]` (category: questions). Each rendered as study events with:
- Title: "Question" or "New {category} question"
- Message: question text, priority score
- Status: `unanswered`, `answered`, etc.
- Technical: `{ questionId, category, depth, rationale, priority, priorityScore }`

Preserved: question IDs, text, ordering, generation rounds, status, assignment relationship. Unresolved questions remain visible alongside answered ones.

## 15. Investigation Lifecycle Context

Displayed via `.study-inv-context` below the toolbar. Uses `getCaseStatusPresentation()` from `src/investigationModel.js` to map raw investigation state to canonical presentation:

- `INVESTIGATING` (`active`/`info`) → "Investigating" / "Deepening Investigation"
- `SYNTHESIZING` (`reasoning`) → "Synthesizing" / "Aggregating findings..."
- `GENERATING_QUESTIONS` (`reasoning`) → "Generating Questions"
- `REFINING` (`active`) → "Refining"
- `QUEUED` (`info`) → "Queued"
- `COMPLETE` (`verified`) → "Complete"
- `COMPLETE_WITH_WARNINGS` (`warning`) → "Complete with Warnings"
- `FAILED` (`contradiction`) → "Failed"
- `CANCELLED` (`contradiction`) → "Cancelled"
- `TIMED_OUT` (`warning`) → "Timed Out"

Internal state values unchanged. No percentage, no time estimate, no animated progress.

## 16. Active Specialist Work

Active assignments rendered as study events by `buildStudyEvents()`:
- Specialist assignment ("started" status) events with `humanPurpose()` description
- Specialist completion events
- Active work distinguished by status badge (`searching`, `waiting`) and category (`specialists`)

No fake "working now" animation, no typing indicators, no pulsing dots, no inferred activity from elapsed time.

## 17. Completed Specialist Work

Completed assignments rendered as events with:
- Title: "{role} completed"
- Status: `complete`
- Technical: `{ startedAt, completedAt, durationMs, evidenceIds, taskId, retryCount }`
- Specialist color from identity mapping

Completion state truthful. No celebratory animation. Failed attempts visible with `errors` category.

## 18. SHERLOCK Synthesis Activity

Synthesis events from `data.synthesis`:
- Title: "Report updated"
- Specialist: `sherlock`
- Message: from `data.synthesis.summary`
- Technical: `{ provider, model, reportId }`

Investigation completion event: "Investigation completed" at `data.investigation.completedAt`.
Session and trust metrics events also associated with `sherlock` specialist.

SHERLOCK synthesis visually distinct via the specialist name color (`--spec-color`). Underlying specialist work remains accessible above.

## 19. Terminal and Detail Navigation

Preserved actions in `.study-activity-actions`:
- **Evidence links**: `<button data-open-evidence-id="...">Evidence: id…</button>` — preserves `data-open-evidence-id` convention
- **Terminal links**: `<button>Open Terminal</button>` — dispatches `sherlock:open-terminal` custom event with `{ specialist, investigationId }` detail
- Handlers unchanged, IDs unchanged, case/investigation context preserved

## 20. Grouping and Ordering

- Default ordering: chronological descending (newest first), via `sortTimelineEvents(events, timelineOrder)`
- Date grouping: `groupedByDate` object keyed by `toLocaleDateString()` — same as previous implementation
- Event grouping: `groupTimelineEvents()` with 2-minute window — preserved from previous implementation
- User can toggle between "Newest First" and "Oldest First"
- "Jump to Newest" scrolls to top (newest) or bottom (oldest)

## 21. Filters and Controls

- **Category filter**: `.study-filters` — 11 buttons: All, Lifecycle, Questions, Evidence, Findings, Specialists, LLM, Reports, Reasoning, Trust, Errors
- **Search**: `.study-search-input` — full-text search across JSON-serialized event data
- **Sort**: "Newest First ▾" / "Oldest First ▴" toggle
- **Jump**: "Jump to Newest" scroll button
- All filter/search/sort state preserved across re-renders (state.category, state.search, timelineOrder)

## 22. Loading and Empty States

### Loading
- Initial load: `.study-loading` with loading text + 3 `SkeletonCard` elements
- No fake content, no fake specialist names, no fake timestamps

### No User
- `EmptyState` with "Sign in required" title

### No Selection
- `EmptyState` with "Select an investigation" title

### No Activity
- `EmptyState` with "No investigation activity yet" (no search/filter active)

### No Results
- `EmptyState` with "No matching events" + suggestion to adjust search/filter

### Terminal investigation still shows its events
- Events remain visible even after terminal state (failed/cancelled/complete)

## 23. Warning, Partial, and Failure States

- **Terminal state banner**: `.study-banner--error` for failed/cancelled; `.study-banner--warning` for complete_with_warnings
- **Error events**: `.study-activity-row--error` with red-tinted background for `errors` category
- **Milestone events**: `.study-activity-row--milestone` with green-tinted background
- Warning distinct from error. Technical error distinct from contradiction. Partial output remains visible.
- `.study-banner--error` shows failure reason from `inv.failureReason || inv.message`

## 24. Real-Time Updates and Restoration

Preserved exactly:
- 18 Firestore listeners: 1 list query + 1 investigation doc + 11 subcollections + 1 synthesis + 4 intelligence
- `subscribeInvestigation()` subscribes/unsubscribes correctly on investigation switch
- `setSession()` subscribes/unsubscribes list on login/logout
- `stopStreams()` cleans up all subcollection listeners
- `stop()` cleans up all listeners including list
- Case switch: new `subscribeInvestigation()` call → `stopStreams()` → new subscriptions
- Refresh restoration: `setSession()` restores from `localStorage` via `selectedId` and URL param
- No duplicate subscriptions, no listener leaks, no duplicate activity insertion
- Re-render on every snapshot change unless `state.showReplay` is true

## 25. Scale and Performance

- No new Firestore limits introduced
- Bounded queries preserved (existing implementation does not paginate; all events built client-side from subscribed data)
- No per-row global listeners (event delegation used for filter/search/sort controls)
- No virtual-list dependency, no infinite scrolling
- Scroll position not forcibly changed by activity updates
- Technical details panels are lazy-rendered (hidden by default)

## 26. Responsive Behavior

### Desktop (≥900px)
- 3-column activity row grid: time | rail | body
- Toolbar with context visible
- Full filter bar visible

### Tablet (650-900px)
- Narrower row grid (50px | 12px | 1fr)
- Reduced padding
- Context area visible

### Mobile (<650px)
- Single-column layout: time above, body below, rail hidden
- Toolbar context hidden
- Investigation description hidden
- Filters horizontally scrollable
- Search and sort stacked vertically
- Activity status badge inline (not right-aligned)

### Small Mobile (≤390px)
- Event count badge hidden
- Action buttons at minimum size

### Reduced Motion
- All transitions disabled when `prefers-reduced-motion: reduce`

## 27. Accessibility

- `.sr-only` announcer `#timeline-live-announcer` with `aria-live="polite"` preserved
- Activity stream: `<section role="list" aria-label="Investigation activity">`
- Activity rows: `role="listitem"` with `data-activity-id` for unique identification
- Status: text labels (not color-only)
- Filter buttons: semantic `<button>` elements
- Search input: semantic `<input type="search">`
- Technical details: `aria-expanded` + `aria-controls` pattern
- Groups: `aria-expanded` + `aria-controls` pattern
- Keyboard navigation preserved (native button/section semantics)
- Reduced-motion media query respected
- Touch targets remain practical on mobile

## 28. Behavior Preservation

Verified unchanged:
- [x] Authentication flow
- [x] Case restoration
- [x] Case isolation
- [x] Study navigation (`data-target="view-study"`)
- [x] View mounting (`#view-study` → `#study-root`)
- [x] Investigation selection
- [x] Activity loading and ordering
- [x] Activity IDs (via `studyModel.js:28` — `sourceType:source.id:eventName`)
- [x] Timestamps (via `toMillis()`)
- [x] Specialist identity (`specialistIdentity()`)
- [x] Specialist colors
- [x] Mycroft/Wiggins/Lestrade/SHERLOCK mappings
- [x] Assignment associations (agent, taskId, evidenceIds)
- [x] Findings (text, evidence IDs, confidence)
- [x] Contradictions (claim IDs, status, specialist)
- [x] Questions (question IDs, text, status, depth)
- [x] Synthesis (report text, status)
- [x] Conclusion (investigation completed)
- [x] Warnings (complete_with_warnings banner)
- [x] Failure (failed status banner)
- [x] Timeout (TIMED_OUT status)
- [x] Cancellation (CANCELLED status)
- [x] Terminal access via custom event
- [x] Evidence links via `data-open-evidence-id`
- [x] Investigation drawer links (via workspacePresentationModel)
- [x] Result links (via workspacePresentationModel)
- [x] 18 Firestore subscriptions
- [x] Subscription cleanup
- [x] Restoration after refresh
- [x] Case switching
- [x] Investigation switching
- [x] Loading state
- [x] Empty states (4 distinct)
- [x] Search/filter
- [x] Sort (newest/oldest)
- [x] Keyboard access
- [x] Chronograph separation
- [x] Tempus remains inactive
- [x] Assignment 002 shell intact
- [x] Assignment 003 dashboard intact
- [x] Assignment 004 workspace intact
- [x] Assignment 005 ingestion intact
- [x] Assignment 006 Evidence intact
- [x] Assignment 007 investigation drawer intact
- [x] Assignment 008 Chronograph intact

## 29. Tests

### All suites (85 tests, 0 failed, 0 skipped)

| Suite | Tests | Result |
|-------|-------|--------|
| workspace-presentation | 6 | Pass |
| ingestion-progress | 10 | Pass |
| investigation-model | 4 | Pass |
| investigation-timeline | 7 | Pass |
| study-model | 4 | Pass |
| reports | 4 | Pass |
| artifact-inventory | 16 | Pass |
| specialist-identity | 4 | Pass |
| narrative-pocket-watch (Chronograph) | 2 | Pass |
| checkout-return | 8 | Pass |
| archive-typography | 5 | Pass |
| tempus-explorer | 7 | Pass |
| investigation-observatory | 4 | Pass |
| investigation-notifications | 4 | Pass |

### Syntax checks
```
node --check src/study.js → OK
node --check src/studyModel.js → OK
npm run syntax:frontend → 52 files, all pass
```

### Test commands
```
npm run test:workspace
npm run test:ingestion
npm run test:investigation
npm run test:timeline
npm run test:reports
npm run test:artifact-inventory
node --test tests/study-model.test.mjs
node --test tests/specialist-identity.test.mjs
node --test tests/narrative-pocket-watch.test.mjs
node --test tests/checkout-return.test.mjs
node --test tests/archive-typography.test.mjs
node --test tests/tempus-explorer-model.test.mjs
node --test tests/investigation-observatory-model.test.mjs
node --test tests/investigation-notifications-model.test.mjs
```

## 30. Screens and States Inspected

| State | Implementation |
|-------|---------------|
| No user | EmptyState "Sign in required" |
| No selected investigation | EmptyState "Select an investigation" |
| Loading | `.study-loading` + SkeletonCard(3) |
| Replay mode | `.study-replay` via caseReplay.js |
| Queued investigation | State badge "Queued" + phase description |
| Running investigation | State badge "Investigating" + phase description |
| Synthesizing | State badge "Synthesizing" + phase description |
| Generating questions | State badge "Generating Questions" |
| Completed investigation | State badge "Complete" + "Investigation completed" event |
| Complete with warnings | Warning banner + state badge "Complete with Warnings" |
| Failed investigation | Error banner with failure reason |
| Cancelled investigation | Error banner "Cancelled" |
| Timed out investigation | State badge "Timed Out" |
| No activity yet | EmptyState "No investigation activity yet" |
| Filter active, no results | EmptyState "No matching events" |
| Search active, no results | EmptyState "No matching events" |
| Findings | Activity rows with specialist identity + evidence links |
| Contradictions | Activity rows with challenge status + source links |
| Questions | Activity rows with question text + priority |
| Synthesis | Activity rows with SHERLOCK specialist + report link |
| Specialist work | Activity rows with specialist color + role + status |
| Long text | Word-wrap via `word-wrap: break-word; overflow-wrap: break-word` |
| Large activity set | No new limits; scrollable stream |

## 31. Known Limitations

- Technical details section shows a curated subset of fields (evidenceIds, artifactIds, taskId, durationMs, confidence, depth, revision, score, priority); all technical data is preserved in the event object but only common fields are displayed by default
- Group expand/collapse state is not preserved across re-renders (groups reset to collapsed on each Firestore update)
- No dedicated "filters active" indicator — filter state visible via active button highlighting and event count change
- Mobile view hides the vertical rail entirely at ≤650px, reducing visual specialist association on small screens
- No pagination — all events rendered client-side from subscribed data (same as previous implementation)

## 32. Recommended Scope for Assignment 010

**Specialist Terminal Surface** — The investigation observatory (`#view-observatory`) currently provides a technical execution chronology. A dedicated specialist terminal view per specialist (Mycroft, Wiggins, Lestrade, SHERLOCK) would give users a focused deep-inspection surface for each specialist's assignments, findings, evidence associations, and raw output. This is the natural next surface after Study because Study surfaces specialist contributions at the activity level while the terminal would provide per-specialist depth, matching the conceptual flow: Study (operational record) → Terminal (specialist detail) → Conclusion.
