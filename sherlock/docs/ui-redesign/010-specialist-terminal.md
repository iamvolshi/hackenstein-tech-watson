# Specialist Terminal Redesign

## Summary

Assignment 010 created a dedicated Specialist Terminal view (`#view-terminal`) as a new standalone workspace pane, replacing the embedded 3-column agent thought feed in the workspace. A new `src/terminal.js` module renders per-specialist operational records — header, assignment summary, operational record, findings, evidence, contradictions, questions, decisions, technical detail, and SHERLOCK-specific synthesis — using data from the existing Firestore subscriptions shared via `window.__sherlockCurrentData`. Navigation flows from Study ("Open Terminal" button) to terminal view and back via a "Back to Study" button. Specialist identities, colors, evidence links, assignment contracts, and all backend subscriptions are preserved.

## Existing Terminal

The previous terminal implementation was an embedded 3-column grid inside `#workspace-specialists` (the mission workspace):

- **Shell**: `buildAgentTerminal()` in `src/ui.js:538-574` — static HTML template with columns for Lestrade, Wiggins, Mycroft
- **Renderer**: `renderAgentTerminal()` in `src/dashboardSync.js:2000-2036` — populates `#agent-feed-smith`, `#agent-feed-evidence-association`, `#agent-feed-watson` with chronological `agent-thought-entry` rows from `state.agentLogs`
- **No SHERLOCK terminal**: Only three specialist columns, no SHERLOCK view
- **No standalone view**: The terminal lived inside the workspace, not a separate pane
- **Study integration**: Study dispatched `sherlock:open-terminal` with `{ specialist, investigationId }` (`src/study.js:393-398`), but no listener existed for this event before Assignment 010
- **CSS**: `src/styles/mission-control.css:696-751` — `.agent-terminal`, `.agent-column`, `.agent-column-feed` styles with monospace, glass tokens, specialist color accents

The existing workspace terminal (`#agent-terminal`) remains in place and unchanged for backward compatibility.

## Files Changed

| File | Change |
|------|--------|
| `src/index.html` | Added `#view-terminal` pane with pane-header ("SPECIALIST TERMINAL"), subtitle, and "Back to Study" button |
| `src/terminal.js` | New module — `createTerminal()` factory rendering per-specialist operational view |
| `src/styles/terminal.css` | New stylesheet (~450 lines) for terminal layout, sections, header, records, findings, evidence, contradictions, tech grid, responsive |
| `src/app.js` | Imported `createTerminal`, initialized module, added `sherlock:open-terminal` event listener, wired terminal back button |
| `src/study.js` | Added `window.__sherlockCurrentData = state.data` in `render()` to expose investigation data globally |
| `src/styles.css` | Added `@import url("./styles/terminal.css")` |
| `public/styles.css` | Added `@import url("./styles/terminal.css")` (synchronization with production bundle) |

## Header

- Specialist badge (circular icon with `--spec-color` from `specialistIdentity()`)
- Specialist name (`identity.displayName`) + role (`identity.roleTitle`)
- Investigation title/objective on the right
- Investigation phase badge

All values from existing data only. No fake uptime, CPU, or model names.

## Assignment Summary

Rendered in `.terminal-section` with `.terminal-assignment-row` elements:
- Assignment type/name
- Status badge (color-coded)
- Created/updated timestamps
- Duration (computed from startedAt → completedAt)
- Attempts/retry count
- Evidence reference links (`data-open-evidence-id`)
- Assignment ID stored in `dataset.assignmentId`

Empty state: "No assignment records available for this specialist."

## Operational Record

Chronological event list filtered by specialist (using `buildStudyEvents()` + filter by `ev.specialist`):
- Each event: time, category badge, title, message, status badge
- Evidence links from `technical.evidenceIds` / `technical.artifactIds`
- Maximum 50 events shown (newest first)
- Categories mapped through `getCategoryMeta()` for variant styling

For SHERLOCK: events where `specialist === "sherlock"` or no specialist assigned.

## Findings

Filtered from `data.findings[]` by `f.agent`:
- Finding text (`summary` / `statement` / `message`)
- Timestamp, confidence, status
- Evidence links (`evidenceIds`, `artifactIds`)
- Finding ID stored in `dataset.findingId`
- No summarization or rewriting

## Evidence

Evidence links rendered inline within sections (assignments, findings, operational record, decisions):
- `<button data-open-evidence-id="...">Evidence: id…</button>`
- Same `data-open-evidence-id` convention used by Evidence view
- Maximum 5 links per record (3 for operational record entries)

## Contradictions

From `challengeSessions[]` and `challengeQueue[]`:
- Distinctive red-tinted background (`--color-contradiction-dim`)
- Challenge status badge: "Passed" (verified) or "Open" (contradiction)
- Statement text, timestamp, hypothesis count, assumption count, priority, claim ID
- **Never** mixed with system errors

## Questions

Filtered from `data.questions[]`:
- Question text
- Status badge ("answered" → verified, other → info)
- Depth, category
- Timestamp

## Technical Detail

`.terminal-tech-grid` 2-column grid showing:
- Specialist ID
- Event count
- Findings count
- Assignments count
- Contradictions count
- Questions count
- Decisions count
- LLM requests + total cost (from `llmCalls[]` filtered by specialist)

Only fields with values > 0 are shown. Labels in monospace.

## SHERLOCK Terminal

Distinct `.terminal-section--sherlock` with green left border:
- **Synthesis**: summary text, status, last updated, provider, model
- **Investigation completion**: completion timestamp, status
- **Unresolved questions**: from `data.questions[]` where `status !== "answered"`, max 10
- **Session metrics**: totalFindings, totalClaims, totalCostUsd from `data.session`

Underlying specialist work remains accessible through the Study activity stream.

## Navigation

| Action | Mechanism |
|--------|-----------|
| Open from Study | Study dispatches `sherlock:open-terminal` with `{ specialist, investigationId }` (`src/study.js:393-398`) |
| Event listener | `src/app.js` — `window.addEventListener("sherlock:open-terminal", ...)` activates `#view-terminal` and calls `terminal.open(specialist, data)` |
| Back to Study | `#terminal-back-btn` click → `activateWorkspaceView("view-study")` + `terminal.close()` |
| Evidence links | `data-open-evidence-id` attribute preserved — handled by existing Evidence view (vaults) |
| Data sharing | `window.__sherlockCurrentData` set by Study's `render()` on every subscription update |

## Responsive

- **Desktop (≥900px)**: Full layout with 2-column tech grid
- **Tablet (650-900px)**: Reduced padding, single-column tech grid, context label hidden
- **Mobile (≤650px)**: Stacked header, single column, smaller specialist badge
- **Small mobile (≤390px)**: 26px badge, smaller phase badge
- **Reduced motion**: All transitions disabled via `@media (prefers-reduced-motion: reduce)`

## Accessibility

- Semantic `<section>` elements with `aria-label` for each section
- List semantics via section structure
- Evidence links are `<button>` elements with `data-open-evidence-id`
- Status shown with text labels (not color-only)
- Focus management via native view-pane tabindex
- Reduced motion support

## Preserved Contracts

- [x] Specialist identities (Mycroft, Wiggins, Lestrade, SHERLOCK)
- [x] Specialist colors (`#55d6e8`, `#d8b85a`, `#5ee6a8`, `#e8eef7`, etc.)
- [x] Opening behavior (`sherlock:open-terminal` custom event)
- [x] Closing behavior (`terminal.close()` + view navigation)
- [x] Study integration (Open Terminal button remains in study.js)
- [x] Evidence links (`data-open-evidence-id`)
- [x] Assignment IDs (`dataset.assignmentId`)
- [x] Finding IDs (`dataset.findingId`)
- [x] Contradiction IDs (claimId reference)
- [x] Timestamps (via `toMillis()` → `formatTimestamp()`)
- [x] Ordering (newest-first, same as Study)
- [x] Backend contracts (no new subscriptions, data via shared `state.data`)
- [x] Restoration (data persists via Study subscription, terminal re-renders on open)
- [x] Subscriptions (no new listeners, reuses Study's 18 Firestore subscriptions)
- [x] Existing workspace terminal intact (`#agent-terminal` in workspace not modified)
- [x] Assignment 002 shell intact
- [x] Assignment 003 dashboard intact
- [x] Assignment 004 workspace intact
- [x] Assignment 005 ingestion intact
- [x] Assignment 006 Evidence intact
- [x] Assignment 007 investigation drawer intact
- [x] Assignment 008 Chronograph intact
- [x] Assignment 009 Study intact

## Tests

- **Syntax checks**: 53 files, all pass (including new `src/terminal.js`)
  - `node --check src/terminal.js` → OK
  - `npm run syntax:frontend` → OK (53 files)
- **Full test suite**: 85 passed, 0 failed, 0 skipped
  - workspace-presentation: 6
  - ingestion-progress: 10
  - investigation-model: 4
  - investigation-timeline: 7
  - study-model: 4
  - reports: 4
  - artifact-inventory: 16
  - specialist-identity: 4
  - narrative-pocket-watch: 2
  - checkout-return: 8
  - archive-typography: 5
  - tempus-explorer: 7
  - investigation-observatory: 4
  - investigation-notifications: 4
- **Test commands**: `node --test tests/*.test.mjs`

## Known Limitations

- Terminal renders a snapshot of data at open time; it does not subscribe to live updates (data is shared from Study's subscriptions, which are live, but the terminal re-renders only on `open()`)
- No pagination — operational record limited to 50 most recent events
- No dedicated "no evidence" empty state (evidence links appear inline when data exists)
- Technical details show aggregated counts only; per-event technical metadata is visible in the operational record expandable sections within Study
- SHERLOCK's unresolved questions section shows questions from all specialists (not exclusively SHERLOCK-generated) since `data.questions[]` doesn't carry a specialist owner field in all cases

## Recommended Assignment 011

**Main Workspace Activity Summary** — The opened-case workspace currently has an activity placeholder. A compact, at-a-glance summary showing the current investigation state, latest meaningful activity, and quick actions (open Study, open Terminal, open Evidence) would connect the workspace to the deeper investigation surfaces without duplicating them.
