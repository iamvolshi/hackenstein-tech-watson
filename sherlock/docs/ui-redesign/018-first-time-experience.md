# First-Time Experience

## Executive Summary

Assignment 018 redesigns SHERLOCK's first-time experience so a new user can successfully create their first investigation without documentation, guesswork, or prior knowledge. Five gaps identified in 017 were addressed: the dead "Create a Case" button is now functional, the welcome modal introduces SHERLOCK and its specialists, case creation is explicitly available from the dashboard, upload messaging is improved, and the investigation startup now explains what specialists do.

The backend, investigation pipeline, evidence engine, and all specialist/report/study/terminal/chronograph surfaces remain untouched.

## Welcome Experience

**Before**
- Title: "Privacy & Workspace Setup"
- Two privacy rule cards
- Single CTA: "Continue with Google"
- No product description, no specialist introduction
- Modal dismisses silently on action

**After**
- Title: "Welcome to SHERLOCK"
- Product introduction paragraph: *"SHERLOCK reconstructs investigations from your evidence. Upload files, and specialists examine every detail — from integrity and associations to contradictions and conclusions."*
- "How it works" section with numbered steps (Create Case → Upload → Specialists Analyse → Review)
- "Your investigation team" section with four specialist cards in a 2x2 grid
- Privacy section moved to supporting role (expandable/always visible)
- Primary action: "Continue with Google" produces a `sherlock:create-case` CustomEvent so app.js can open the case creation prompt

## Product Introduction

Two paragraphs. No AI marketing. No buzzwords. The modal intro paragraph and the "How it works" steps explain SHERLOCK's purpose without implementation jargon:

> SHERLOCK reconstructs investigations from your evidence.
> 1. Create a case for your investigation
> 2. Upload evidence — documents, images, archives
> 3. Specialists analyse each piece of evidence
> 4. Review findings, activity, and the final report

## Investigation Team

The welcome modal now includes a 2x2 grid of specialist cards with icons, names, and one-sentence role descriptions:

| Specialist | Role |
|------------|------|
| Lestrade | Verifies evidence quality and integrity |
| Wiggins | Associates evidence across sources |
| Mycroft | Coordinates the investigation workflow |
| SHERLOCK | Delivers the final investigative conclusion |

Each card uses the specialist's identity color (`--color-info`, `--color-verified`, `--color-investigating`, `--color-reasoning`).

## New Case Flow

**Before**: Cases were only created implicitly when uploading evidence. The empty dashboard showed an unclickable "Create a Case" button (`dashboardEnhancer.js:93`).

**After**:
- **Welcome modal** — "Continue with Google" triggers case creation prompt after authentication
- **Dashboard empty state** — "Create a Case" button is now wired with a click handler that dispatches `sherlock:create-case`
- **app.js** — listens for `sherlock:create-case`, calls `showCasePrompt`, then `dashboardSync.createCase`, logs confirmation
- The existing case-name prompt dialog remains unchanged (name field, optional, auto-naming)

## Confirmation States

A new **case-created confirmation banner** appears at the top of the dashboard immediately after case creation:

```
✓ Case created. Drop evidence to begin.
```

The banner:
- Appears for 5 seconds then auto-hides
- Uses `role="alert"` and `aria-live="polite"` for screen reader announcement
- Styled with `--color-verified` (green) background and border
- Uses a slide-down animation via a new `@keyframes slide-down`

## Upload Messaging

**Before**: Only the first file in a multi-file drop was processed. Unsupported file types failed silently. Post-upload message was opaque ("Entry secured.").

**After**:
- **Multi-file drop**: Now iterates through all files in `event.dataTransfer.files`; validates each and uploads sequentially; logs a console message when >1 file is received
- **Unsupported files**: Caught during validation with a per-file console error: `"SKIPPED — file.xyz — Unsupported file type: .xyz"`
- **Post-upload message**: Changed from `"Entry secured."` to `"Evidence received. Preparing investigation."` and the drop-zone overlay from `"Case XYZ queued for processing"` to `"Evidence received. Preparing investigation — filename.zip"`
- File input change also updated to handle multiple files

## Investigation Startup

Added an explanation line to the workspace briefing when jobs are still in `queued` or `processing` state:

> Your evidence is now being reviewed. Each specialist examines a different aspect of the investigation. Results will appear as processing completes.

This appears before the processed-records count, providing context for the investigation phase. It only shows when there are active/queued jobs.

## Language Review

The following brief language improvements were made:
- Empty dashboard description: unchanged but now features a working CTA
- Welcome modal: replaced opaque "Privacy & Workspace Setup" with descriptive product introduction
- Upload status: "Entry secured" → "Evidence received. Preparing investigation."
- Specialist descriptions: one actionable sentence each (no implementation jargon)

## Accessibility

- **Welcome modal**: Uses proper heading hierarchy (`h2`), `aria-hidden` attribute toggles with visibility, `role="alert"` on confirmation banner, `aria-live="polite"` for banner announcements
- **Dashboard empty state**: "Create a Case" is a native `<button>` element (was already correct but was unclickable)
- **Case-created banner**: Uses `role="alert"` for screen reader announcement
- **Modal navigation**: `sherlock:create-case` event is dispatched on `document.body` for reliable capture
- **Theme selector**: Unchanged — retains `role="radio"` with `aria-checked`
- **Drop zone**: Keyboard accessible (Enter/Space), multi-file drop handled

**Accessibility gaps remaining from 017** (not in scope for 018):
- Console detail modal focus trap
- Case card `role="button"` divs vs native `<button>`
- Theme toggle sub-44px tap target on mobile
- Status badge `aria-label`s

## Responsive

Added responsive handling for the welcome modal:
- `.modal-dialog--welcome` max-width: 560px (wider than standard 480px) to fit the specialist 2x2 grid
- max-height: `min(90vh, 700px)` with `overflow-y: auto` for mobile
- Specialist grid uses `grid-template-columns: 1fr 1fr` — collapses to single column naturally on narrow viewports via standard CSS grid wrapping (no explicit breakpoint needed for 2-col → 1-col)

The confirmation banner is full-width within the dashboard pane and works at all viewport widths.

## Files Changed

| File | Change |
|------|--------|
| `src/index.html` | Welcome modal redesigned; case-created banner element added; inline script dispatches create-case event |
| `src/app.js` | Listens for `sherlock:create-case` event; multi-file drop zone support; case creation confirmation log |
| `src/dashboardEnhancer.js` | "Create a Case" button now wired with working click handler |
| `src/uploader.js` | Upload confirmation message improved |
| `src/dashboardSync.js` | Investigation startup explanation added to briefing |
| `src/styles/foundation.css` | Welcome modal component styles; case-created banner styles; team card CSS variables; light/dark theme variables |

No backend changes. Original repository untouched.

## Tests

**Baseline: 43 passed, 0 failed. Current: 43 passed, 0 failed.**

```
test:ingestion           10 pass · 0 fail
test:investigation        4 pass · 0 fail
test:reports              4 pass · 0 fail
test:artifact-inventory  16 pass · 0 fail
test:timeline             7 pass · 0 fail
test:workspace            6 pass · 0 fail
```

Plus: `node tools/check-frontend-syntax.mjs` — 53 JS files valid. `node tools/sync-frontend.mjs` — public/ mirror synced.

## Known Limitations

- **No sample investigation**: The welcome modal mentions a "Learn More" secondary button (hidden) and the assignment suggests an "Open Sample Investigation" button, but this requires a pre-seeded Firebase investigation document which does not exist. The feature is omitted rather than faked.
- **No browser notification permission prompt**: The welcome modal asks users to sign in but does not request notification permissions at onboarding time. The notification system (`investigationNotifications.js`) handles this later.
- **Mobile-specific drop zone**: The assignment suggests a full-width "+ Add evidence" tile for mobile. Current implementation uses the existing sidebar drop zone which is narrow on mobile. A dedicated mobile CTA would require layout changes beyond the first-time experience scope.
- **Theme selector icon inconsistency**: The welcome modal uses Unicode characters (◐ ☀ ☾), the header uses Font Awesome icons. Both work correctly.
- **Existing `investigation-banner-root` reference**: The app.js still references `document.getElementById("investigation-banner-root")` which does not exist in the DOM. A future assignment should either add the element or remove the dead code.

## Assignment 019 Recommendation

**019 — Trust Signal Correction** focused on:
1. Replacing the misleading confidence display in the workspace briefing (currently `100%` derived from artifact count rather than a real computation)
2. Adding a toast/notification system for inline error messages (unsupported file types, upload failures, network errors)
3. Improving the empty workspace state with clearer next-action guidance
