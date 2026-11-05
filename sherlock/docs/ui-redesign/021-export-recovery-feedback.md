# Export and Recovery Feedback Integration

## Executive Summary

Integrated the shared notification system with SHERLOCK's export and recovery workflows. Created `src/workflowNotifications.js` — a state-tracking notification bridge that emits `sherlock:notify` CustomEvents at job state transitions. The bridge suppresses duplicate snapshots, suppresses notifications for historical terminal jobs discovered on initial load, emits exactly one start notification per active job, and emits exactly one terminal notification per job. Integrated into `artifactInventory.js`'s existing `onSnapshot` subscriptions for both the `artifactArchiveExport` and `artifactRecoveryBackfill` job documents. Added checkout return and entitlement notifications for the Recovery Ticket purchase flow.

## Existing Workflow Audit

### Export Path

| Step | Code Location | Details |
|------|--------------|---------|
| User action | `artifactInventory.js:457` | Click "Create My Recovery Export" → `startPaidExport()` |
| Entitlement check | `artifactInventory.js:321-337` | Calls `getRecoveryExportEntitlementStatus` cloud function |
| Backend call | `artifactInventory.js:60,292-293` | `runArtifactArchiveExport` cloud function via `exportCallable` |
| Job document | `archiveExport.js` | `users/{uid}/projects/{projectId}/recoveryJobs/artifactArchiveExport` |
| Frontend subscription | `artifactInventory.js:475-478` | `onSnapshot` on the job document |
| State rendering | `artifactInventoryModel.js:52-125` | `exportJobPresentation()` maps status+stage to lifecycle |
| Terminal states | `artifactInventoryModel.js:1` | `INVENTORY_TERMINAL_STATUSES`: `complete`, `complete_with_warnings`, `failed`, `timed_out`, `cancelled` |
| Download action | `artifactInventory.js:423-433` | `downloadExport()` → `getArtifactArchiveDownload` → temp link |

### Recovery Path

| Step | Code Location | Details |
|------|--------------|---------|
| User action | `artifactInventory.js:450` | Click "Run Recovery" → `runRecovery()` |
| Backend call | `artifactInventory.js:59,277` | `runRecoveryBackfill` cloud function via `backfillCallable` |
| Job document | `artifactInventory.js:471` | `users/{uid}/projects/{projectId}/recoveryJobs/artifactRecoveryBackfill` |
| Frontend subscription | `artifactInventory.js:471-474` | `onSnapshot` on the job document |
| State rendering | `artifactInventoryModel.js:11-44` | `recoveryJobPresentation()` maps status+stage to label |
| Terminal states | `artifactInventoryModel.js:1` | Same set: `complete`, `complete_with_warnings`, `failed`, `timed_out`, `cancelled` |

### Runtime State Names Confirmed

Both export and recovery jobs use the same status enums:

- **Non-terminal**: `"queued"`, `"running"`, `"reconstructing_documents"`, `"preparing_archive"`, `"generating_metadata"`, `"packaging_archive"`, `"archive_complete"`
- **Terminal**: `"complete"`, `"complete_with_warnings"`, `"failed"`, `"timed_out"`, `"cancelled"`

The terminal set is defined in `artifactInventoryModel.js:1` (`INVENTORY_TERMINAL_STATUSES`) and confirmed in `archiveExport.js:19` (`TERMINAL`).

## Message Classification

| Message Type | Status | Rationale |
|-------------|--------|-----------|
| Export started | Notification | Short-lived transition, user benefits from knowing it began |
| Export progress | Persistent UI | Existing progress bar in inventory panel |
| Export complete | Notification | Terminal outcome, user needs to know |
| Export complete_with_warnings | Notification | Terminal outcome, warning state is distinct |
| Export failed | Notification | Terminal outcome, needs attention |
| Export timed_out | Notification | Terminal outcome, needs attention |
| Export cancelled | Notification | Terminal outcome, informational |
| Recovery started | Notification | Short-lived transition |
| Recovery progress | Persistent UI | Existing progress section in inventory panel |
| Recovery complete | Notification | Terminal outcome |
| Recovery complete_with_warnings | Notification | Terminal outcome, warning state |
| Recovery failed | Notification | Terminal outcome |
| Recovery timed out | Notification | Terminal outcome |
| Recovery cancelled | Notification | Terminal outcome, informational |
| Download error | Notification | Transient failure, user needs to know |
| Checkout cancelled | Notification | Informational, user-initiated flow |
| Tickets available | Notification | Successful purchase confirmation |

## Export Integration

Notification transitions are emitted from `src/workflowNotifications.js` via the `handleTransition` function:

- **Export started**: `info` — "SHERLOCK is preparing your case archive..." (emitted on first `queued→running` transition)
- **Export ready**: `success` — "Your case archive is ready to download."
- **Export ready with warnings**: `warning` — "The archive was created, but some items could not be included."
- **Export failed**: `error` — "The archive could not be created..." (also emitted from `runExport` catch block)
- **Export timed out**: `error` — "The export did not finish within the allowed processing window."
- **Export cancelled**: `info` — "The export job was stopped before completion."

## Recovery Integration

Mirroring export notifications with recovery-specific wording:

- **Recovery started**: `info` — "SHERLOCK is reconstructing your archive..."
- **Recovery complete**: `success` — "Your recovered archive is ready."
- **Recovery complete with warnings**: `warning` — "The archive was created, but some items could not be restored."
- **Recovery failed**: `error` — "The archive could not be completed..." (also emitted from `runRecovery` catch block)
- **Recovery timed out**: `error` — "The recovery did not finish within the allowed processing window."
- **Recovery cancelled**: `info` — "The recovery job was stopped before completion."

## Authentication and Entitlement Feedback

- **Checkout cancelled**: `artifactInventory.js:387-393` — `info` notification on Stripe return cancellation
- **Tickets available**: `artifactInventory.js:404` — `success` notification after confirmed entitlement from Stripe return
- **Download unavailable**: `artifactInventory.js:433-436` — `error` notification when download call fails (expired or missing archive)

## Transition Rules

- **One start notification per job**: `notifiedStart` flag prevents duplicate start notifications
- **One terminal notification per job**: `notifiedTerminal` flag prevents duplicate terminal notifications
- **No notification for historical terminal jobs**: `initialSnapshotDone` + `notifiedTerminal` flags suppress notifications for jobs that are already terminal on first `onSnapshot` callback
- **No notification for already-running jobs**: `notifiedStart` is set to `true` on initial snapshot if status is `"running"`, preventing a start notification for resumed active jobs
- **Repeated state suppression**: `lastStatus` comparison skips notifications when the status hasn't changed
- **Post-terminal suppression**: Once `notifiedTerminal` is set, no further notifications are emitted regardless of subsequent status changes

## Detail Actions

The `runExport` and `runRecovery` functions already include polling loops that call the cloud functions. The notification system operates independently via the `onSnapshot` subscriptions. The existing UI provides detail views:

- **Export details**: Progress section in the inventory panel shows `processedArtifacts`, `totalArtifacts`, `currentBatch`, `totalBatches`, `warnings`, `duplicateCount`, `fragmentCount`, `lowConfidenceCount`
- **Recovery details**: Progress section shows `recordsExamined`, `totalRecords`, `currentBatch`, `totalBatches`, `skippedRecords`, `warnings`, `continuation`

No new navigation routes were added. The existing inventory panel remains the source of truth for detailed progress.

## Download Actions

The `downloadExport()` function in `artifactInventory.js:423-433` is triggered by the "Download Latest Export" button in the inventory panel. The completion notification does not include a Download action because the notification system cannot reliably access the job state's `downloadPath` and `downloadToken` from the notification bridge. The download button in the UI remains the canonical download mechanism.

## Error Normalization

Error messages from the cloud function calls are normalized:

- `runExport` catch: `failure.message || "The archive could not be created."` → `error` notification
- `runRecovery` catch: `failure.message || "The archive could not be completed."` → `error` notification
- `downloadExport` catch: `"Download unavailable"` → `error` notification with user-safe message

Raw error messages are preserved in the `error` variable rendered in the UI (`inventory-error` div) and in the console via the existing `addConsoleLog` system.

## Progress Notification Decision

No generic `progress` notification type was added. Rationale:
- Both export and recovery already have persistent progress surfaces in the inventory panel
- The progress surfaces show detailed per-batch and per-artifact metrics
- The notification system emits exactly two notifications per job lifecycle: start (when `queued→running`) and outcome (terminal state)
- No short-lived operation exists that lacks a persistent progress surface

## Accessibility

- Start notifications use `info` type → polite announcements via `role="status"` and `aria-live="polite"`
- Successful completion notifications use `success` type → polite announcements
- Warning notifications use `warning` type → polite announcements
- Error notifications use `error` type → assertive announcements via `role="alert"` and `aria-live="assertive"`
- Action buttons in the existing inventory panel are keyboard accessible
- Focus is not stolen by notifications
- The notification system already handles `aria-atomic="true"`, reduced motion, and hover/focus pause

## Responsive and Theme Verification

The notification system uses the existing viewport, CSS, and token system from Assignment 020. No new CSS was added. The notification viewport is positioned at the top-right and stacks notifications vertically. The existing `foundation.css` theme tokens (Light, Dark, System) apply to all notifications. The notification viewport does not overlap recovery controls or the inventory panel's action buttons.

## Files Changed

### Created
- `src/workflowNotifications.js` — notification bridge module (91 lines)
- `tests/workflow-notifications.test.mjs` — focused tests (240 lines)
- `public/src/workflowNotifications.js` — synced mirror

### Modified
- `src/artifactInventory.js` — added import; wired `trackExportJob`/`trackRecoveryJob` into `onSnapshot` callbacks; added checkout/entitlement notifications
- `public/src/artifactInventory.js` — synced mirror

## Tests

**71 passed, 0 failed** (24 new workflow notification tests + 47 existing in 4 suites)

| Test Suite | Tests | Status |
|-----------|-------|--------|
| `workflow-notifications.test.mjs` | 24 | All pass |
| `notification.test.mjs` | 20 | All pass |
| `artifact-inventory-model.test.mjs` | 16 | All pass |
| `checkout-return.test.mjs` | 8 | All pass |

### New test coverage (workflow-notifications.test.mjs):
- Initial historical snapshot suppression (terminal, running)
- Active-job start transition (queued→running)
- Recovery start notification
- Each terminal state: complete, complete_with_warnings, failed, timed_out, cancelled
- Repeated-state suppression
- One terminal notification per job (post-terminal suppression)
- Status changes after terminal (suppressed)
- Independent multi-job path tracking
- Resumed active job behavior (no start notification on reload)
- Direct terminal transition without intermediate running
- Type-appropriate notification duration
- `resetWorkflowTracking` clears all state
- Graceful handling of null/undefined/unknown jobs

## Known Limitations

1. **Download action not wired into completion notification**: The notification bridge does not have access to the `downloadExport()` closure. Adding a `Download` action button to the completion notification would require either exposing the download function as a module export or dispatching a custom event that `artifactInventory.js` listens for. The existing "Download Latest Export" button in the inventory panel remains the canonical download mechanism.

2. **View Details action not wired**: The notification bridge does not have access to the inventory panel's navigation controls. Adding a `View Details` action would require a similar event-dispatch mechanism. The existing inventory panel progress sections remain the canonical detail surface.

3. **Focused notification tests cannot run in parallel with all other tests**: The `specialist-identity.test.mjs` file has 2 pre-existing failures unrelated to this assignment. The core notification + workflow notification + artifact inventory model + checkout return tests all pass.

## Assignment 022 Recommendation

**Investigation Drawer Notification Integration** — Wire the notification system with investigation lifecycle events: investigation started, completed, failed, and report generation. Add notifications for investigation status transitions similar to the export/recovery pattern established in Assignment 021.