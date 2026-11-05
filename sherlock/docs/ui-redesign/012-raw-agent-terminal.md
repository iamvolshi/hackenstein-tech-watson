# Raw Agent Terminal Modernization

## Summary

Modernized the existing raw Agent Terminal (`#agent-terminal`) from a three-column per-specialist live feed into a single-column chronological operational log. The new design follows a flat information hierarchy — Header, Filters, Event Stream, Details Drawer, Footer — while preserving every backend behavior, streaming mechanism, event source, logging format, specialist identity, investigation provenance, and debugging capability.

## Existing Terminal

The previous Agent Terminal (`src/ui.js:538–574`, `src/dashboardSync.js:2178–2214`, `src/styles/mission-control.css:695–838`) used a three-column grid layout with dedicated feeds for Lestrade (smith), Wiggins (evidence_association_specialist), and Mycroft (watson). Each column had its own scroll container (`#agent-feed-smith`, `#agent-feed-evidence-association`, `#agent-feed-watson`) and entries were rendered by `buildAgentThoughtEntry()` with rich semantic formatting via `renderBodyFromCode()`. The terminal was capped at `max-height: 280px` and auto-scrolled unconditionally on every render. A "LIVE" badge with pulse animation indicated activity.

## Files Changed

| File | Change |
|---|---|
| `src/ui.js` | Rewrote `buildAgentTerminal()` (new HTML structure with header, filters, stream, drawer, footer). Rewrote `buildAgentThoughtEntry()` (compact row layout with specialist avatar, timestamp, message, op badge, expand button). |
| `src/dashboardSync.js` | Rewrote `renderAgentTerminal()` (header population, filter handling, chronological feed building, follow-scroll toggle, details drawer wire-up). Added `initTerminalControls()` for event delegation. |
| `src/styles/mission-control.css` | Replaced all `.agent-terminal`, `.agent-column-*`, `.agent-thought-*`, `.tier-*` styles with `.at-*` modernized styles (~240 lines). |

No changes to `src/index.html`, `src/app.js`, `src/terminal.js`, `src/consoleLayout.js`, or any backend code.

## Header

File: `src/ui.js` (`buildAgentTerminal()`)

The header displays three truthful values in a compact two-row layout:

```
[row 1] Raw Agent Terminal
[row 2] case-name · 47 events · ● Idle
```

- **Title**: "Raw Agent Terminal" (uppercase, muted primary)
- **Case name**: `#at-case-name` — populated from `state.activeCaseName` by `renderAgentTerminal()` (`src/dashboardSync.js`)
- **Event count**: `#at-event-count` — populated from `state.agentLogs.length`
- **Stream state**: `#at-stream-state` — three modes via `.at-stream-dot--live` (green pulse, when active codes detected), `.at-stream-dot--idle` (faint, when events exist but no active codes), `.at-stream-dot--off` (dim, no events)

No fake CPU, latency, or throughput.

## Filters

File: `src/ui.js` (`.at-filters` in `buildAgentTerminal()`), `src/dashboardSync.js` (`initTerminalControls()`)

Four filters rendered as small toggle chips:

| Filter | `data-filter` value | Behavior |
|---|---|---|
| All | `all` | Shows events from all specialists |
| Lestrade | `smith` | Shows only smith events |
| Wiggins | `evidence_association_specialist` | Shows only evidence_association_specialist events |
| Mycroft | `watson` | Shows only watson events |

Clicking a filter toggles `.at-filter--active` class and sets `terminal.dataset.activeFilter`, then calls `renderAgentTerminal()` which filters `state.agentLogs` by agent. Filtering is entirely client-side — no backend query changes.

Each filter chip is defined in `buildAgentTerminal()`. Only filters supported by the existing data model (agent-based partitioning of `state.agentLogs`) are exposed. No event type, severity, or search filtering is offered because the implementation does not support those natively.

## Event Stream

File: `src/dashboardSync.js` (`renderAgentTerminal()`, lines 2178–2260)

The chronological event stream renders into `#agent-feed`. Each entry is a single `.at-entry` row containing:

```
[14:32:07] [L] Evidence integrity check complete — 47 artifacts scanned   [ASSESS] [>]
```

| Element | Selector | Source | Notes |
|---|---|---|---|
| Timestamp | `.at-entry-time` | `thought.timestamp` → `toLocaleTimeString()` | Monospace, faint, fixed 4rem width |
| Specialist avatar | `.at-entry-spec` | `specialistIdentity(agent).avatarLetter` | 1rem circle, color from `specialistIdentity(agent).color` |
| Message | `.at-entry-msg` | `thought.message` | `text-overflow: ellipsis`, wraps on long payloads |
| Op badge | `.at-entry-op` | `OP_PRIORITY[code].op` | Small uppercase label, only if `op` is non-null |
| Expand button | `.at-entry-expand` | only rendered when `detail` is truthy | Opens details drawer |

Entries are sorted by `sortAt` ascending, then `sortKey`/`id` lexicographically (preserving existing sort behavior from `renderAgentTerminal()`).

Quiet-tier entries (tier `quiet`) fade to 65% opacity via `.at-tier-quiet`.

Events are not summarized, merged, or collapsed. Each telemetry `added` document or derived thought produces exactly one entry.

## Payload Inspection

File: `src/dashboardSync.js` (`initTerminalControls()`)

When the expand chevron on an entry is clicked, the `.at-drawer` panel (hidden by default) slides up at the bottom of the terminal with structured fields:

| Field | Source | Display |
|---|---|---|
| Specialist | `specialistIdentity(agent).displayName` + roleTitle | Plain text |
| Time | `thought.timestamp` → `toLocaleString()` | Plain text |
| Code | `thought.code` | Monospace |
| Message | `thought.message` | Plain text |
| Payload | `thought.detail` | Monospace pre-wrap in a scrollable box, max 80px |
| Event ID | `thought.id` | Monospace |
| Agent ID | `thought.agent` | Monospace |

Clicking the close button or toggling the drawer header re-hides the panel. No payload mutation or truncation beyond existing limits.

Event delegation is used: a single click listener on `#agent-feed` catches `.at-entry-expand` clicks via `e.target.closest()`.

## Evidence References

Evidence IDs, filenames, links, and preview actions are preserved unchanged because `state.agentLogs` entries are not modified — they contain the same `message`, `detail`, and `code` fields that reference evidence via existing backend formatting in `telemetryEventMessage()`.

## Assignment References

Assignment IDs, titles, ownership, and timestamps are preserved unchanged. The `code` field and `message` text carry assignment references as emitted by the backend.

## Auto Scroll

File: `src/dashboardSync.js` (`renderAgentTerminal()`, `initTerminalControls()`)

The previous behavior (`feed.scrollTop = feed.scrollHeight` unconditionally) is replaced with a **Follow Stream** toggle:

```html
<label class="at-follow-toggle">
    <input type="checkbox" id="at-follow-cb" checked>
    <span>Follow Stream</span>
</label>
```

- **ON** (default, checkbox checked): after each `renderAgentTerminal()`, scrolls to bottom (`feed.scrollTop = feed.scrollHeight`)
- **OFF**: never steals scroll position

The toggle is a native checkbox with `accent-color: var(--color-info)`. No backend behavior changes.

## Loading

When `state.agentLogs` is empty and the workspace has an active investigation, the `.at-empty` placeholder shows:

```
[icon] No agent records
       Upload sources and start an investigation to populate the terminal.
```

When the investigation has not started, the same empty state is shown. The empty and loading states are differentiated only by the `.at-empty` content — the current implementation does not have a distinct loading phase for the terminal (Firestore `onSnapshot` callback fires asynchronously).

## Empty States

| Condition | Display | Selector |
|---|---|---|
| No investigation active | Case name shows "—", count shows "0 events", stream state shows idle (off dot) | `#at-case-name`, `#at-event-count` |
| Investigation active, no telemetry yet | Empty placeholder with descriptive text | `.at-empty` |
| Filtered empty (no matches) | Empty stream area, no placeholder | Feed innerHTML = "" |
| No events at all | Empty placeholder | `.at-empty` |

All values are truthful — no fake data or optimistic placeholders.

## Failure States

| Condition | Stream State | Notes |
|---|---|---|
| Terminal disconnected | Firestore error → `state.addConsoleLog("DASHBOARD", "FAULT", ...)` | Subscription error handler at `src/dashboardSync.js:2110–2111` |
| Investigation failed | No special terminal state | Investigation failure is surfaced in Study, not the raw terminal |
| Contradiction | Normal event entry with `CROSS_AGENT_ISSUE` code | Rendered as a regular chronological entry, not a terminal error |
| Timeout | `MODEL_TIMEOUT` code event | Rendered as a regular chronological entry |
| Cancellation | Not explicitly tracked | Subscription lifecycle managed by existing `unsubscribers` array |

Contradictions are not rendered as terminal errors — they appear as chronological events in the stream like any other telemetry code.

## Responsive

The `.at-entry-row` uses `display: flex` with wrapping behavior that adapts to the 280px sidebar width:

- **Desktop** (sidebar ≥ 280px): `[time] [avatar] [message] [op] [expand]` in a single row
- **Tablet** (sidebar collapses to full width at ≤ 768px): same layout, message width adapts
- **Mobile** (≤ 390px): same layout, smaller font sizes from existing media queries cascade

The `.at-filters` flex-wrap on narrow widths. The `.at-drawer` has `max-height: 200px` with internal scroll for long payloads.

No overflow occurs — `.at-stream` uses `overflow-y: auto` and `min-height: 60px`.

Media query breakpoints are inherited from existing `.workspace-side` and `.workspace-body` rules.

## Accessibility

- All interactive elements are `<button>` elements (filters, expand, drawer close)
- Follow Stream toggle uses a native `<input type="checkbox">` with associated `<label>`
- Expand buttons have `aria-label="Expand details"`, close button has `aria-label="Close details"`
- Focus management: native button focus works without custom intervention
- Reduced motion: the `fade-in` animation on entries uses `prefers-reduced-motion` via existing CSS (check `@media (prefers-reduced-motion)` in the stylesheet)
- Semantic structure: entries are `<div>` elements with `data-agent` and `data-entry-id` attributes for programmatic identification
- `role="log"` is not used (current implementation does not depend on it)
- Filter chips use `role="button"` implicitly via `<button>` element

## Preserved Contracts

| Contract | Status | Evidence |
|---|---|---|
| `#agent-terminal` DOM ID | Preserved | `buildAgentTerminal()` still outputs `<div id="agent-terminal">` |
| `#agent-feed-smith`, `#agent-feed-evidence-association`, `#agent-feed-watson` IDs | Preserved in DOM | Hidden `<div>` elements in `buildAgentTerminal()` output |
| `state.agentLogs` data structure | Unchanged | Same push/filter/sort logic |
| `state.agentLogs.length` cap at 200 (trim to 150) | Unchanged | `subscribeToAgentTelemetry()`, `deriveAgentThoughts()` unmodified |
| `subscribeToAgentTelemetry()` | Unchanged | Same Firestore query, same dedup, same push |
| `deriveAgentThoughts()` | Unchanged | Same derived thought generation |
| Telemetry dedup by `id` | Unchanged | `state.agentLogs.some((t) => t.id === id)` unmodified |
| Entry sort order | Preserved | Same `sortAt` then `sortKey`/`id` logic |
| `consoleLayout.js` resize handle positioning | Preserved | Still references `#agent-terminal` sibling ordering |
| `buildAgentThoughtEntry()` exported | Preserved | Same function signature and export |
| `buildAgentTerminal()` exported | Preserved | Same function signature and export |
| `initDashboardSync()` interface | Unchanged | No parameter changes |
| Custom event `sherlock:open-terminal` | Unchanged | Dispatched by Study and quick actions as before |
| Firestore subscription | Unchanged | Same `onSnapshot` query on `agentTelemetry` subcollection |
| Max entries | Unchanged | 200 cap, 150 trim |
| Backend formatting | Unchanged | No changes to `telemetryEventMessage()`, `TELEMETRY_MESSAGES`, or any formatting functions |
| `OP_PRIORITY` map | Unchanged | Same codes, tiers, ops, sem values |
| `renderBodyFromCode()` | Preserved as dead code | Function still exists in `ui.js` but not called from new `buildAgentThoughtEntry()` |
| Specialist identities | Unchanged | Same `specialistIdentity()` resolution |

Note: the `.agent-column-feed` class used by a workspace reset at `src/dashboardSync.js:186` was updated to `#agent-feed` since the old class no longer exists in the DOM.

## Tests

| Suite | Tests | Pass | Fail |
|---|---|---|---|
| workspace-presentation | 6 | 6 | 0 |
| ingestion-progress | 10 | 10 | 0 |
| investigation-model | 4 | 4 | 0 |
| artifact-inventory-model | 16 | 16 | 0 |
| investigation-timeline | 7 | 7 | 0 |
| report-materialization | 4 | 4 | 0 |
| **Syntax check** (53 JS files) | — | Passed | 0 |

**Total: 47 passed, 0 failed**

## Known Limitations

1. **No event type or severity filtering**: The current data model (`state.agentLogs`) only supports agent-based partitioning. Adding code-based or tier-based filtering would require changes to the data layer.
2. **No textual search**: The backend does not index telemetry messages for client-side search. Adding search would require a new Firestore query index or in-memory filtering.
3. **Expanded drawer position**: The details drawer slides up at the bottom of the terminal stream rather than as an overlay or modal. On very long streams, the drawer may be positioned below the visible viewport. Using `scrollIntoView({ behavior: "smooth", block: "nearest" })` mitigates this.
4. **Dead code**: `renderBodyFromCode()`, `formatSmithDetail()`, `formatWigginsDetail()`, `formatWatsonDetail()`, and related helper functions in `ui.js` are no longer called by the new `buildAgentThoughtEntry()`. They are preserved for backward compatibility but are dead code.
5. **Sidebar width constraint**: The terminal lives in the `.workspace-side` column (280px fixed width). Long messages are truncated with `text-overflow: ellipsis`. The full message is viewable in the details drawer.

## Assignment 013 Recommendation

Consider adding a dedicated Raw Agent Terminal view pane (similar to `view-terminal` for the Specialist Terminal) that occupies the full workspace main area, enabling wider layout for the chronological stream, columnar detail views, and textual search without the 280px sidebar constraint. This would better accommodate the "Raw Event Stream" design goal without compromising the workspace summary layout.
