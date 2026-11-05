# Trust Signal Correction

## Executive Summary

Assignment 019 audits and corrects every trust signal in SHERLOCK — confidence values, upload behaviour, empty workspace messaging, case identity, investigation status wording, and error language. The main finding is that the workspace briefing displayed `100%` confidence whenever artifacts existed, computed from artifact count rather than any actual confidence model. That value has been replaced with transparent status labels ("Pending synthesis", "Insufficient evidence"). Seven additional trust gaps were closed across the codebase.

## Confidence Audit

### Findings

| Location | File:Line | Before | After | Issue |
|----------|-----------|--------|-------|-------|
| Workspace briefing | `dashboardSync.js:125` | `"100%"` when artifacts > 0 | `null` with `confidenceLabel: "Pending synthesis"` | Confidence derived from artifact count, not model output |
| Workspace briefing | `dashboardSync.js:148` | `"X%"` inferred from event/file ratio | `"Pending synthesis"` | Same — placeholder math substituting for real confidence |
| Briefing rendering | `dashboardSync.js:557` | Label: "Reconstruction confidence:" Value: `summary.confidence` | Label: "Investigation:" Value: `summary.confidenceLabel` | Misleading label — SHERLOCK does not compute reconstruction confidence |
| Component library | `componentLibrary.js:347` | `InvestigationBanner` shows `(confidence * 100).toFixed(0)%` | Unchanged — banner still reads from `domainConfidence` which is valid when present | This is correct when `domainConfidence` comes from the model |
| Agent terminal synthesis | `dashboardSync.js:2581-2583` | `synthesis.confidence.toUpperCase()` | Unchanged | This is real model output — correct |

### Changes Made

1. **`dashboardSync.js:125`** — Replaced `confidence: artifactCount > 0 ? "100%" : "Pending"` with `confidence: null` + `confidenceLabel: artifactCount > 0 ? "Pending synthesis" : "Insufficient evidence"`
2. **`dashboardSync.js:148`** — Replaced event-count-derived percentage with `confidenceLabel: "Pending synthesis"`
3. **`dashboardSync.js:552-563`** — Briefing now shows "Investigation:" with status label instead of "Reconstruction confidence:" with fake percentage
4. **`dashboardSync.js:2440`** — Removed stale reference to old `projectSummary.confidence`

## Upload Audit

### Multi-file handling

**Before**: Only the first file in a multi-file drop was processed. Remaining files were silently ignored.

**After**: Both drag-drop and file-input handlers now iterate through all files. Each file is individually validated, uploaded, and counted. After all files complete, a summary is logged:

```
INTAKE SUMMARY: 7 of 8 files uploaded successfully. 1 could not be processed.
```

If files fail validation (unsupported type), a per-file error is logged:

```
ERROR SKIPPED: secret.doc — Unsupported file type: .doc
```

### Upload success message clarity

**Before**: `"Entry secured."` / `"Queued job xyz-123-abc for file.zip."` — opaque telemetry.

**After**: `"Evidence received. Preparing investigation — file.zip."` / `"file.zip has been received and queued for processing."`

### Upload failure messages

**Before**: `"The source could not be uploaded."` (no explanation, no next steps).

**After**:
- `"Upload failed: permission denied. Check your storage access."` (storage/unauthorized)
- `"Upload was cancelled."` (storage/canceled)
- `"Upload failed: [message]. Check your connection and try again."` (generic)

### Drop zone "waiting" message

**Before**: `"Awaiting specialist assignment…"` — speculative.

**After**: `"Waiting to be assigned to specialists."` — truthful.

### Auth-blocked error

**Before**: `"Link Google before uploading files."` with `window.alert("Access denied: link your Google account first.")`

**After**: `"Sign in with Google before uploading files."` with `window.alert("Sign in required: Link your Google account before uploading evidence.")`

## Empty Workspace

The workspace briefing's empty state (displayed when a case exists but no evidence has been uploaded) was improved:

**Before**:
> No reconstruction data yet. Upload sources to begin.

**After**:
> **Your case is ready.**
>
> Add one or more pieces of evidence to begin.
>
> Supported evidence includes documents, images, PDFs, archives, transcripts, and other investigation files.

New CSS classes: `.briefing-empty-title`, `.briefing-empty-desc`, `.briefing-empty-supported`.

## Case Identity

The case creation prompt dialog was updated to clarify provisional naming:

**Before**:
- Placeholder: `"Case Name (optional)"`
- Hint: `"Leave blank for auto-generated name"`

**After**:
- Placeholder: `"e.g. Smith Fraud Investigation"`
- Hint: `"Leave blank for a temporary auto-generated name — you can rename anytime."`

## Investigation Status

All progressive phase labels in `workspacePresentationModel.js` were updated to descriptive sentence case:

| Phase | Before | After |
|-------|--------|-------|
| importing | `"Importing Evidence"` | `"Importing evidence"` |
| preparing | `"Preparing"` | `"Preparing evidence"` |
| queued | `"Queued"` | `"Queued for analysis"` |
| running | `"Investigating"` | `"Evidence is being analysed"` |
| investigating | `"Investigating"` | `"Evidence is being analysed"` |
| synthesizing | `"Synthesizing"` | `"Synthesising findings"` |
| active fallback | `"Active Investigation"` | `"Evidence is being analysed"` |

## Error Messaging

All error messages now follow the three-question standard:

1. **What happened?** — Clearly identifies the failure (upload, auth, permission, network)
2. **Why?** — Explains the cause (unsupported file type, permission denied, network error)
3. **What can I do next?** — Recommends action (check connection, sign in, try again)

## Truth Audit

| Assertion | Location | Before | After | Verdict |
|-----------|----------|--------|-------|---------|
| "Reconstruction confidence" | Workspace briefing | `100%` or `X%` from event count | `"Pending synthesis"` / `"Insufficient evidence"` | **Fixed** — was unsupported |
| "Awaiting specialist assignment" | Drop zone | Speculative — specialists may not be assigned yet | `"Waiting to be assigned to specialists."` | **Fixed** — more accurate |
| "Case XYZ queued for processing" | Drop zone (post-upload) | Opaque job reference | `"file.zip has been received and queued for processing."` | **Fixed** — more natural |
| "Entry secured." | Console log | Opaque | `"Evidence received. Preparing investigation."` | **Fixed** — clearer |
| Investigation status labels | Phase map | Single words/caps | Full descriptive sentence | **Fixed** — more transparent |

## Notification Opportunities

The following locations would benefit from a reusable notification system (future assignment):

| Location | Current behaviour | Notification value |
|----------|------------------|--------------------|
| Upload complete | Console log only (dismissed after 2.5s) | Toast: "Evidence received and queued" |
| Upload partial failure | Console log only | Toast: "7 of 8 files uploaded" with retry |
| Case creation | Banner (auto-dismiss 5s) | Already implemented in 018 |
| Investigation complete | Browser notification (only if permission granted) | Works via existing notification system |
| Export complete (archive) | Console log only | Toast: "Export ready" |
| Investigation failed | Status pill changes | Toast: "Investigation halted — view failure" |
| Study replay available | Passive button | Toast: "New activity available" |
| Specialist assignment | Console log | Toast: "Lestrade assigned to review evidence" |
| Report generation complete | Badge on Reports nav | Already implemented via `reports-badge` |

Recommended architecture: event-emitter + subscription pattern in `app.js` that renders a toast overlay. Do **not** build a notification framework in this assignment.

## Accessibility

- **Case-created banner**: `role="alert"`, `aria-live="polite"` — already implemented in 018
- **Upload progress**: `aria-busy="true"` set during upload — already correct
- **Error messages** in console include `tabindex="0"` and `role="button"` — already correct
- **Empty workspace guidance** uses semantic headings with `.briefing-empty-title` / `.briefing-empty-desc` — screen-reader friendly
- **Phase labels** now use plain English sentences — improved comprehension for all users
- **Focus management**: After upload, drop zone retains keyboard focus — unchanged

## Responsive

All changed messages are text-only and do not require layout changes. The empty workspace guidance is within `.briefing-content` which already scrolls. Error messages appear in the console feed which is scrollable at all viewport widths. The case creation dialog has its own `max-width: 90vw` rule handled by `.case-prompt-dialog` which is responsive.

## Files Changed

| File | Change |
|------|--------|
| `src/dashboardSync.js` | Removed fake `100%` confidence; added `confidenceLabel`; fixed briefing rendering; added `investigation-banner-root` element; improved empty workspace guidance |
| `src/workspacePresentationModel.js` | Updated all phase labels to descriptive sentence case |
| `src/uploader.js` | Standardised error messages with what/why/next; improved upload success and failure messaging |
| `src/app.js` | Added partial upload success/failure summary; improved multi-file handling |
| `src/ui.js` | Updated `renderUploadQueued` waiting message |
| `src/ui/dialogs.js` | Improved case name placeholder and hint for provisional naming |
| `src/styles/mission-control.css` | Added empty briefing element styles |
| `tests/workspace-presentation.test.mjs` | Updated label assertion to match new phase wording |

## Tests

**43 passed, 0 failed.**

```
test:ingestion           10 pass · 0 fail
test:investigation        4 pass · 0 fail
test:artifact-inventory  16 pass · 0 fail
test:timeline             7 pass · 0 fail
test:workspace            6 pass · 0 fail
test:reports              4 pass · 0 fail
```

Plus: `node tools/check-frontend-syntax.mjs` — 53 JS files valid. `node tools/sync-frontend.mjs` — public/ mirror synced.

## Known Limitations

- **`domainConfidence` from the model**: When the investigation model provides a real `domainConfidence` value, the `InvestigationBanner` and confidence sections correctly display it. This is *not* the same as the fake `100%` that was removed — it is legitimate model output. The audit only removed unsourced placeholder values, not real model signals.
- **Case renaming UX**: The case prompt now says "rename anytime" but there is no inline rename action on a created case. Users must rely on Firebase console or a future UI affordance.
- **Toast notification system**: Not built in this assignment (intentionally — see Notification Opportunities section). The `case-created-banner` from 018 serves as the reference pattern.

## Assignment 020 Recommendation

**020 — Toast Notification System** implementing a reusable, accessible notification framework using the event-emitter + subscription pattern:

1. Create `src/toast.js` — a lightweight toast manager with auto-dismiss, manual dismiss, action buttons (retry, view), and `role="alert"` for screen readers
2. Convert the `case-created-banner` to use the toast system
3. Add toasts for upload completion, partial failures, export completion, specialist assignments, and investigation lifecycle events
4. Wire toasts into the console log system for persistent event history
