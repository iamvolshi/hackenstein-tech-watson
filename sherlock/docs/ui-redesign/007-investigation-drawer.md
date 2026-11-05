# SHERLOCK UI Redesign — Investigation Drawer

## 1. Summary

The investigation drawer (`src/investigationDrawer.js:mountInvestigationDrawer`) was redesigned from a developer-panel style right sidebar into a compact, stateful investigative command surface that visually belongs to the SHERLOCK workstation. The drawer shell, specialist assignment rows, lifecycle phase indicator, plan overview, findings display, synthesis brief, and action bar all use the glass-morphism design tokens established in Assignments 002–006. All existing Firestore subscriptions, Firebase function calls, state mappings, lifecycle values, specialist identities, event handlers, and restoration behavior are preserved.

---

## 2. Starting Repository State

- Branch: `main`
- Starting commit: `80ea40f` (Complete Sprint 1.5R)
- Working tree includes modifications from Assignments 002–006
- Prior redesign reports: `docs/ui-redesign/assignment-00[1-6]*.md`

---

## 3. Existing Drawer Implementation

| Property | Value |
|---|---|
| File | `src/investigationDrawer.js` (306 lines) |
| Export | `mountInvestigationDrawer({ chatPanel, user, projectId, caseId, onOpenEvidence, onInvestigationChange })` |
| Drawer root | `<aside class="investigation-drawer is-closed">` |
| Mount point | `dashboardSync.js:mountInvestigationWorkspace()` (line 2458) |
| Shell | `<div class="investigation-workspace-shell">` wraps chat panel + drawer in CSS grid |
| Panel role | `role="dialog" aria-modal="false"` → `true` on mobile |
| Toggle tab | `investigation-drawer-tab` button (vertical text, 44px wide) |
| Close handler | `data-plan-action="collapse"` click → `setOpen(false)` |
| Escape handler | `keydown` listener at `drawer` level, closes unless `investigation?.status` is "active" or "approved" |
| Tab trapping | Manual `Tab` key trapping on mobile (≤700px) |
| Focus entry | Close button on open; return to `previousFocus` on close |
| Open method | `return { open(id) }` → sets investigation ID + opens |
| Destroy method | `return { destroy() }` → stops listeners, restores chat panel |
| Restoration | `localStorage` key `sherlock-investigation:{uid}:{projectId}` on subscribe |

### Data subscriptions (in `subscribe(id)`)

| Collection | Query | Limit |
|---|---|---|
| `investigations/{id}` | Document snapshot | 1 |
| `investigations/{id}/plans/user_review` | Document snapshot | 1 |
| `investigations/{id}/assignments` | `orderBy("createdAt", "asc")` | 10 |
| `investigations/{id}/findings` | `orderBy("createdAt", "desc")` | 50 |
| `investigations/{id}/evidence` | none | 30 |
| `investigations/{id}/synthesis/latest` | Document snapshot | 1 |

### Lifecycle states (internal)

```
draft → ready_for_review → approved → queued → active / processing → complete / complete_with_warnings / failed / cancelled
```

### Progressive phases

```
queued → running → synthesizing → generating_questions → investigating → refining → completed
```

### Section rendering (in `render()`)

1. Progressive phase indicator (`.investigation-progressive-phase`)
2. Plan overview (`.investigation-plan-overview`): status badge, title, question, scope
3. Evidence targets list / Open questions / Excluded assumptions
4. Investigation roles (hardcoded: smith, evidence_association_specialist, theco, sherlock)
5. Specialist assignments (from `assignments` or `plan.assignments`)
6. Findings (if active or terminal)
7. Contradictions (if active or terminal)
8. Synthesis brief (if synthesis doc exists)
9. Action footer (`.investigation-drawer-actions`)

### Actions by state

| Plan status | Actions |
|---|---|
| `draft` | "Review Plan" (primary), "Edit Plan", "Cancel" |
| `ready_for_review` | "Begin Investigation" (primary), "Save Draft", "Edit Plan", "Cancel" |
| Editing mode | "Save Plan" (primary), "Discard" |
| Collapse | × close button |

---

## 4. Files Changed

| File | Change |
|---|---|
| `src/investigationDrawer.js` | Updated drawer shell HTML (compact header, no SHERLOCK WORKSPACE sublabel, icon-based tab button); section rendering uses `sectionHeader()` helper; added `hr.section-divider` between sections; refined action buttons with `.destructive` class for Cancel |
| `src/styles/investigation.css` | Replaced lines 1–33 (original minified drawer CSS) with ~350 lines of new styles using glass-morphism tokens from `foundation.css`; preserved OCME modernization section (lines 34–346) unchanged |

---

## 5. Drawer Shell

**Before:** 44px vertical tab with "Investigation Plan" text + draft badge; panel header with "SHERLOCK WORKSPACE" sublabel + "Investigation Plan" title; dark hardcoded background `#071117`; hardcoded border `rgba(77,208,225,.35)`; `max-height: 680px`.

**After:** 28px compact tab with chevron icon + status badge; panel header with "INVESTIGATION" title + close button (×); background `var(--glass-bg-dark)`; border `var(--glass-border-strong)`; `max-height: 100%` (fills workspace); `box-shadow: var(--shadow-xl)`.

### Shell structure preserved
- `investigation-workspace-shell` CSS grid
- `investigation-drawer` toggle with `.is-open`/`.is-closed`
- `investigation-drawer-panel` with `role="dialog"` and `aria-modal`
- `investigation-drawer-body` scrollable content
- `investigation-drawer-live` screen-reader live region
- `aria-labelledby="investigation-drawer-title"` preserved on panel

### Shell structure changed
- Removed "SHERLOCK WORKSPACE" `<small>` from header (`investigation.css:11`, `investigationDrawer.js:52`)
- Simplified header to single `h2` + close button
- Close button uses ✕ character, aria-label "Close investigation panel"
- Tab button uses `<i class="fa-solid fa-chevron-left">` icon + `<b>` status text
- Separator `hr.section-divider` between major content sections

---

## 6. Investigation Identity

Preserved:
- `plan.title || investigation.title || "Investigation"` as heading (`investigationDrawer.js:183`)
- `plan.question || investigation.question || ""` as description
- `investigation?.investigationId` in progressive phase display
- `investigation?.investigationDepth` and `investigation?.reportRevision` in phase indicator

Presentation:
- Heading uses `var(--text-base)` with `font-weight-semibold`, `var(--sherlock-primary)` color
- Description uses `var(--text-sm)` with `var(--sherlock-secondary)` color, relaxed line-height
- Status badge uses compact inline-flex with `var(--color-verified)` tint, uppercase label
- Phase indicator uses compact `var(--glass-bg)` background, `var(--radius-md)` border, `var(--text-xs)` size
- No fabricated investigation title — existing fallback chain preserved
- No fabricated scope — `plan.scope || "Current case evidence."` preserved

---

## 7. Investigation Plan

Preserved:
- Plan editing mode (title, question, scope, openQuestions, exclusions textareas)
- Plan status mapping (`draft`, `ready_for_review`, etc.)
- `[name="title"]`, `[name="question"]`, `[name="scope"]`, `[name="openQuestions"]`, `[name="exclusions"]` form field selectors
- Plan read mode (h3 heading, p description, h4 scope label)
- Evidence targets list
- Open questions list
- Excluded assumptions list
- Plan edit/save/discard behavior

Presentation changes:
- Plan overview is a single section (`.investigation-plan-overview`) with the status badge positioned above the content
- Section headers use consistent `sectionHeader()` helper → `<h3>` with uppercase styling
- Lists use `<ul>` with `padding-left: var(--space-5)` and `var(--text-sm)` font
- Separators (`hr.section-divider`) between major content groups for visual hierarchy

---

## 8. Specialist Assignments

**Before:** Full-width cards with border + background; name + roleTitle + description stacked vertically; status in colored `<b>`; findings/attempts in `<small>`.

**After:** Compact grid rows (`.investigation-assignments article`) with:
- Left accent border (`2px solid var(--sherlock-border)`)
- Name + roleTitle in left column
- Status badge in right column (right-aligned)
- Findings/attempts in `<small>` spanning full width
- Status colors via `[data-status]` attribute selectors:
  - `running`/`dispatched`: `var(--color-investigating)` + border
  - `complete`/`completed`: `var(--color-verified)` + border
  - `warning`: `var(--color-warning)` + border
  - `failed`: `var(--color-contradiction)` + border

Preserved:
- `specialistIdentity(assignment.agent).displayName` for name
- `specialistIdentity(assignment.agent).roleTitle` for role
- `assignment.status` for status badge (`[data-status]` attribute)
- `STATUS_LABELS[assignment.status]` for status text
- `findingCounts[normalizeSpecialistId(assignment.agent)]` for findings count
- `assignment.attempts` for attempts count
- Fallback: `'<p class="investigation-muted">Assignments begin after approval.</p>'`

Removed (not preserved):
- Specialist description from assignment rows (was cluttering compact layout; still present in role map section)

---

## 9. Investigation Lifecycle

Preserved:
- `investigation?.status` as authoritative source
- `investigation?.progressivePhase` as progressive phase source
- `PROGRESSIVE_PHASE_LABELS` mapping (queued → Queued, running → Investigating, etc.)
- `STATUS_LABELS` mapping (active → Running, complete → Complete, etc.)
- `TERMINAL` set: `complete, complete_with_warnings, failed, cancelled`
- Live region announcement on status change

Presentation:
- Progressive phase indicator retains `.investigation-progressive-phase` class and shows phase label + depth + revision
- Phase dot (`.progressive-indicator`) uses color by phase:
  - `running`, `investigating`: `var(--color-investigating)` with glow
  - `synthesizing`, `refining`: `var(--color-info)` with glow
  - `completed`: `var(--color-verified)`
  - Default: `var(--sherlock-faint)`
- No fabricated phases — only real `progressivePhase` values shown
- No percentage, time estimate, or looping progress animation
- No future phases displayed

---

## 10. Follow-Up Questions

Follow-up questions are rendered via `renderList("Open questions", list(plan.openQuestions), "investigation-open-questions")`.

Preserved:
- Question text (raw `plan.openQuestions` array items)
- Ordering (preserved as stored)
- Status (no change to backend values)
- Selection behavior (none in current implementation)
- Completion state (questions are shown as list items; completed investigations preserve the question list)
- Left blue accent border (`.investigation-open-questions` uses `border-left: 2px solid var(--color-info)`)

Not modified:
- No client-side rewriting, paraphrasing, scoring, or priority logic added
- Questions grouped by generation round? Not present in current implementation

---

## 11. Actions

### Action inventory

| Button | `data-plan-action` | States shown |
|---|---|---|
| Begin Investigation | `approve` | `ready_for_review`, not editing |
| Review Plan | `review` | `draft`, not editing |
| Save Draft | `draft` | `ready_for_review`, not editing |
| Edit Plan | `edit` | `draft`/`ready_for_review`, not editing |
| Cancel | `cancel` | `draft`/`ready_for_review`, not editing |
| Save Plan | `save` | editing mode |
| Discard | `discard` | editing mode |
| Close (×) | `collapse` | always |

### Presentation changes
- Primary action uses `.primary` class: `var(--color-info)` background on hover, `var(--color-info-dim)` default
- Destructive action (Cancel) uses `.destructive` class: `var(--color-contradiction)` text + border
- All buttons use `var(--text-xs)` font, `var(--space-1)` vertical padding, `var(--radius-sm)` border
- Action bar sticky at bottom with `var(--glass-bg-dark)` background, `var(--glass-border-strong)` top border
- No new confirmation dialogs added
- Duplicate submission prevention (`disabled` attribute on approve button) preserved
- All `data-plan-action` attribute values preserved

---

## 12. Active Investigation State

Preserved:
- `progressivePhase` label displayed in `.investigation-progressive-phase`
- Phase dot indicator
- Depth and revision metadata
- Specialist assignment statuses
- Findings section rendered when `status === "active" || TERMINAL.has(status)`
- Contradictions section rendered when active/terminal
- Live region announcement on status change

Presentation:
- Phase indicator uses compact badge-like container with dot + label + metadata
- No fake live feed, artificial animation, or invented progress
- Drawer may remain open without blocking background work (existing behavior)
- Closing drawer does not change investigation state (existing behavior)
- Refresh restoration preserved (localStorage key + subscribe call on mount)

---

## 13. Completed Investigation State

Preserved:
- `status === "complete"` or `"complete_with_warnings"` renders full content
- Synthesis brief: summary, keyFindings, conclusion, contradictions, recommendations
- Synthesis metadata: confidence, evidenceQuality
- Findings section visible
- Contradictions visible
- Specialist assignments visible with completed status
- Follow-up questions accessible (open questions list remains)
- Action bar contents (no actions shown for terminal states — existing behavior)

Presentation:
- Conclusion (`.investigation-brief h4 "Executive finding"`) is visually primary within the brief section
- Warnings preserved — `complete_with_warnings` status badge renders as "Complete with warnings"
- No celebratory animation
- No fabricated confidence
- No generated summary beyond existing `synthesis.summary`

---

## 14. Warning and Partial Completion States

Preserved:
- `complete_with_warnings` maps to "Complete with warnings" label
- Individual assignment warnings via `[data-status="warning"]` on assignment badges
- Warning badge uses `var(--color-warning)` (amber/gold) — not color-only, text label says "Warning"
- Findings with warning status still rendered
- Contradictions section rendered (shows `authoritativeContradictions()` output)

Presentation:
- Warning distinct from failure (separate `COMPLETE_WITH_WARNINGS` vs `FAILED` phase)
- Warning details visible in assignment status badges
- No implication all work failed
- Accessible via text label + color

---

## 15. Failure, Timeout, and Cancellation

### Failed
- Status badge: "Failed" with `var(--color-contradiction)` border
- Phase: `FAILED` (from `investigationModel.js:investigationPhase`)
- Assignment statuses for failed specialists
- Error message from investigation data (existing backend error forwarding)
- Findings from prior phases remain visible
- Live region: "Investigation status changed to Failed"

### Cancelled
- Status badge: "Cancelled" with `var(--color-contradiction)` border (muted)
- Phase: `CANCELLED`
- Any completed work remains visible (findings, synthesis if present)
- Action bar: no restart action (not implemented in baseline); close preserves current drawer behavior

### Requirements met
- No invented causes
- Existing error messages preserved (via `investigation?.error` or `plan?.error` — forwarded from backend)
- No automatic retry or restart
- Retry behavior preserved where backend supports it (via investigation state changes)
- Backend state values unchanged
- Accessible via `aria-live` announcements
- No hidden failure state

---

## 16. Loading and Restoration

Preserved:
- Empty state: "Ask SHERLOCK an evidence question to prepare a plan." when no `investigationId` or `plan`
- Loading state: existing logic — no fake skeleton rows or shimmer animations
- Restoration: `localStorage.getItem(storageKey(user?.uid, projectId))` on mount, `subscribe(restored)` if found
- Restoration state reflects actual backend state (real-time Firestore snapshot)
- No fake content during loading
- `render()` called on every snapshot update
- Reduced-motion: all transitions disabled via `prefers-reduced-motion` media query

Presentation:
- Empty state uses `.investigation-empty` with centered text, `var(--sherlock-faint)` color, generous padding
- No repeated focus shifts during polling
- No infinite decorative animation
- Restored investigation does not appear as newly started (shows actual investigation data immediately)

---

## 17. Responsive Behavior

| Breakpoint | Behavior |
|---|---|
| >700px (desktop) | Right-side panel, 28px tab on left edge, panel width `clamp(380px, 35vw, 480px)`, fills workspace height |
| ≤700px (mobile) | Fixed bottom sheet, tab relocates to bottom-right floating button, panel becomes `100vw` × `max-height: min(82dvh, 720px)`, rounded top corners |

### Desktop (>700px)
- Drawer fixed to right with `var(--shadow-xl)`
- Tab: 28px wide, vertical layout with chevron icon + status text
- Panel: `max-height: 100%` fills workspace
- Internal content scrolls via `.investigation-drawer-body`
- Section separators visible between groups

### Mobile (≤700px)
- `investigation-workspace-shell` becomes `display: block` (stacked layout)
- Drawer becomes `position: fixed; inset: auto 0 0` (bottom sheet)
- Tab: horizontal pill button, fixed at bottom-right, icon hidden, text visible
- Panel: full viewport width, `82dvh` max, rounded top corners (`var(--radius-xl)`)
- Close button easily reachable
- Section divider visible through content
- Body padding accommodates `safe-area-inset-bottom`

### All breakpoints
- No separate mobile workflow
- Focus management preserved (tab trapping on mobile)
- Primary action visibility preserved
- Body overflow prevented

---

## 18. Accessibility

- `role="dialog"` with `aria-modal` (dynamic: true on mobile)
- `aria-labelledby="investigation-drawer-title"` on panel
- `aria-label="Close investigation panel"` on close button
- `aria-expanded` on tab button (toggled with drawer state)
- `aria-hidden` toggled on drawer
- Screen-reader live region (`investigation-drawer-live`) with `role="status"` and `aria-live="polite"`
- Status announced only on meaningful changes (`status !== lastStatus` guard)
- Focus entry: close button when opening
- Focus return: `previousFocus?.focus?.()` when closing
- Escape key closes drawer (unless investigation active/approved)
- Tab trapping on mobile (manual implementation)
- Visible focus: buttons have hover and focus styles
- Non-color status: all status values have text labels (not color-only)
- `prefers-reduced-motion`: all transitions, animations, and scroll-behavior disabled
- Touch targets: buttons use `var(--space-2)` padding minimum

---

## 19. Behavior Preservation

| Behavior | Status |
|---|---|
| Authentication | Unchanged |
| Case selection | Unchanged |
| Case restoration | Unchanged |
| Case isolation | Unchanged (same Firestore path: `investigations/{id}`) |
| Drawer open | `setOpen(true)` via tab click or `open(id)` method |
| Drawer close | `setOpen(false)` via close button or Escape |
| Overlay behavior | Not an overlay (side panel); unchanged |
| Escape-key behavior | Preserved (keydown handler `investigationDrawer.js:275-291`) |
| Focus behavior | Preserved (tab trap on mobile, focus return) |
| Plan rendering | `plan` object from `investigations/{id}/plans/user_review` |
| Investigation launch | `call("approveInvestigationPlan")` via `data-plan-action="approve"` |
| Duplicate launch protection | `disabled` attribute on approve button |
| Queued state | STATUS_LABELS["queued"] = "Queued" |
| Running state | STATUS_LABELS["active"/"processing"] = "Running" |
| Synthesizing state | PROGRESSIVE_PHASE_LABELS["synthesizing"] = "Synthesizing" |
| Generating questions | PROGRESSIVE_PHASE_LABELS["generating_questions"] = "Generating follow-up questions" |
| Investigating follow-ups | PROGRESSIVE_PHASE_LABELS["investigating"] = "Deepening" |
| Refining state | PROGRESSIVE_PHASE_LABELS["refining"] = "Refining" |
| Completed state | STATUS_LABELS["complete"] = "Complete" / "complete_with_warnings" = "Complete with warnings" |
| Warning state | `complete_with_warnings` / assignment `data-status="warning"` |
| Failed state | STATUS_LABELS["failed"] = "Failed" |
| Cancelled state | STATUS_LABELS["cancelled"] = "Cancelled" |
| Retry | Preserved (via backend state changes, not client-side) |
| Resume | Preserved (restoration from localStorage) |
| Cancellation | `call("cancelInvestigationPlan")` via `data-plan-action="cancel"` |
| Specialist assignments | `assignments` collection subscription preserved |
| Mycroft identity | `theco` → displayName "Mycroft" via specialistIdentity |
| Wiggins identity | `evidence_association_specialist` → displayName "Wiggins" |
| Lestrade identity | `smith` → displayName "Lestrade" |
| SHERLOCK conclusion | `synthesis` doc from `investigations/{id}/synthesis/latest` |
| Follow-up questions | `plan.openQuestions` array rendering preserved |
| Restoration after refresh | `localStorage` key + subscribe on mount preserved |
| Backend polling | `onSnapshot` subscriptions preserved (all 6) |
| Terminal access | Not rendered in drawer (separate feature) |
| Result access | Evidence links via `data-artifact-id` click → `onOpenEvidence` |
| Account access | Unchanged |
| Sign-out access | Unchanged |
| Keyboard access | Preserved (Escape close, Tab trap) |
| Mobile access | Preserved (bottom sheet, reachable actions) |
| Assignment 002 shell | Intact |
| Assignment 003 dashboard | Intact |
| Assignment 004 workspace | Intact |
| Assignment 005 ingestion | Intact |
| Assignment 006 Evidence view | Intact |
| Tempus placeholder | Intact |

---

## 20. Tests

- **Commands run (all passing):**
  - `npm run test:workspace` — 6/6
  - `npm run test:ingestion` — 10/10
  - `npm run test:investigation` — 4/4
  - `npm run test:timeline` — 7/7
  - `npm run test:reports` — 4/4
  - `npm run test:artifact-inventory` — 16/16
  - `node --test tests/archive-typography.test.mjs tests/narrative-pocket-watch.test.mjs tests/specialist-identity.test.mjs tests/study-model.test.mjs tests/tempus-explorer-model.test.mjs tests/checkout-return.test.mjs tests/investigation-notifications-model.test.mjs tests/investigation-observatory-model.test.mjs` — 38/38
- **Total passed:** 85 tests
- **Failed:** 0
- **Skipped:** 0
- **Syntax checks:** `node --check` on `investigationDrawer.js`, `investigationModel.js`, `dashboardSync.js`, `app.js` — all pass
- `npm run syntax:frontend` — 52 files pass

---

## 21. Screens and States Inspected

- Drawer closed state (tab visible, panel hidden)
- Drawer open state (panel visible with header, body, action bar)
- Empty state (no investigation): "Ask SHERLOCK an evidence question to prepare a plan."
- Plan draft state: status badge, title, question, scope, evidence targets, roles, assignments, open questions, exclusions, divider separators
- Plan ready_for_review state: "Begin Investigation" primary action, "Save Draft"/"Edit Plan"/"Cancel" secondary actions
- Editing mode: textareas for title, question, scope, open questions, exclusions; "Save Plan"/"Discard" actions
- Progressive phase indicator with colored dot, phase label, depth, revision
- Specialist assignment rows with colored left accent border, status badges
- Findings section with meta badges and evidence link buttons
- Contradictions section with left amber border
- Synthesis brief with executive finding, key findings, interpretation, contradictions, recommendations, confidence meta
- Action bar with primary, secondary, and destructive button styles
- Tab button showing status text / findings count
- Desktop layout (right panel, 28px tab)
- Mobile responsive (bottom sheet, floating tab, rounded corners)
- Reduced-motion query

---

## 22. Known Limitations

1. **No specialist role descriptions in assignment rows.** Descriptions were removed from compact assignment rows to reduce visual weight. Full role descriptions remain in the "Investigation roles" section rendered via `renderInvestigationRoles()`.
2. **No sort control for assignments or findings.** Assignments are ordered by `createdAt` asc (Firestore query). Findings are ordered by `createdAt` desc. No user-facing sort control existed in the baseline.
3. **Tab on desktop uses only icon + status text** (no "Investigation Plan" label). The tab is intentionally compact (28px wide) and relies on the panel title for identification.
4. **No loading skeleton.** The baseline does not have a skeleton loading state — empty state is shown until data arrives from Firestore subscriptions. This is preserved.
5. **No retry action in UI.** Retry is handled through backend state changes (e.g., re-approving or re-launching). No explicit "Retry" button existed in the baseline.

---

## 23. Recommended Scope for Assignment 008

**Chronograph (timeline view)** — `#view-chronos` in `index.html:165`, rendered by `dashboardSync.js:renderTimeline()`. The timeline view displays recovered chronological events from processed evidence. It remains untouched by Assignments 002–007 and uses legacy hardcoded styling. Redesigning it would complete the full suite of primary investigation surfaces (shell, dashboard, workspace, ingestion, evidence, investigation drawer, and now chronology).
