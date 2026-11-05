# Accessible Notification System

## Executive Summary

Assignment 020 builds a reusable, accessible notification system for SHERLOCK. The system provides a single `notify()` API, a `sherlock:notify` CustomEvent bridge, a fixed notification viewport in the application shell, queue management with duplicate suppression, hover/focus timeout pause, accessible live-region announcements, and full theme/responsive/reduced-motion support. Four existing messaging patterns were migrated from one-off implementations to the shared system: case-created confirmation, upload success, partial upload success/failure, and unsupported file errors.

## Architecture

The notification system consists of:

```
src/notifications.js          → Core module (API, queue, viewport management, accessibility)
src/styles/notifications.css  → Token-based visual styling
tests/notification.test.mjs   → 23 test cases
```

The module is imported by `app.js` and initialized once. All surfaces can dispatch notifications either by:
1. Importing `notify()` and calling it directly
2. Dispatching a `sherlock:notify` CustomEvent (for modules that cannot import the module)

### Public API

```javascript
notify({
  type: "success",       // "success" | "info" | "warning" | "error"
  title: "Case created",  // Required, truncated to 120 chars
  message: "Add evidence.", // Optional, truncated to 300 chars
  duration: 5000,         // Milliseconds, per-type defaults exist
  dismissible: true,      // Default true
  persistent: false,      // Default false — persistent requires manual dismiss
  action: {               // Optional action button
    label: "Add evidence",
    callback: () => { ... }
  }
})
```

### CustomEvent Bridge

```javascript
window.dispatchEvent(new CustomEvent("sherlock:notify", {
  detail: { type: "error", title: "Upload failed", message: "..." }
}));
```

## Notification Types

| Type | Duration | Icon | Live Region |
|------|----------|------|-------------|
| success | 4500ms | circle-check | polite |
| info | 5000ms | circle-info | polite |
| warning | 7000ms | triangle-exclamation | polite |
| error | 10000ms (persistent if needed) | circle-xmark | assertive |

Each notification communicates type via icon + color — never by color alone.

## Event Interface

One canonical event name: `sherlock:notify`. One supporting event: `sherlock:notification-dismiss`. Both are consumed by `initNotificationSystem()` in `notifications.js`.

## Queue and Timing

- **Visible limit**: 4 notifications in the viewport at once
- **Overflow**: Oldest non-persistent notification is dismissed to make room
- **Duplicate suppression**: Same `type + title + message` within 3 seconds is silently dropped
- **Hover/focus pause**: Moving the cursor or focusing a notification pauses its dismissal timer
- **Reduced motion**: All transitions disabled per `prefers-reduced-motion: reduce`

### Default durations

- `success`: 4500ms
- `info`: 5000ms
- `warning`: 7000ms
- `error`: 10000ms

Errors are given the longest duration because they require user awareness. Persistent notifications (`persistent: true`) require manual dismiss and never time out.

## Accessibility

- **Live region**: `role="status"` with `aria-live="polite"` for success/info/warning; `role="alert"` with `aria-live="assertive"` for errors
- **Dismiss button**: Native `<button>` with `aria-label="Dismiss notification"`, keyboard focusable
- **Action button**: Native `<button>` with visible text label, focus-visible outline
- **Focus management**: Notifications do not steal keyboard focus. Hover or focus-in pauses the auto-dismiss timer
- **Viewport**: Rendered once in the shell with `aria-label="Notifications"`
- **Color independence**: Type is indicated by icon + border + background — never color alone
- **Reduced motion**: All fade/slide transitions disabled when `prefers-reduced-motion: reduce` is active

## Migrated Messages

### Case Created (was: DOM banner in index.html)

**Before**: Temporary `<div id="case-created-banner">` with manually managed visibility and 5-second timeout via `setTimeout`.

**After**: `notify({ type: "success", title: "Case created", message: "Add evidence to begin the investigation.", duration: 5000, action: { label: "Add evidence", callback: () => dropZone.click() } })`

The old HTML element and CSS class were removed.

### Upload Complete (was: console log + alert)

**Before**: Console log `"Entry secured."` with no user-facing notification.

**After**: `notify({ type: "success", title: "Evidence received", message: "filename.zip was added to the case." })`

### Partial Upload (was: console log only)

**Before**: Console log `"X of Y files uploaded successfully."` scrolled out of view.

**After**: `notify({ type: "warning", title: "Some evidence could not be added", message: "7 of 8 files were accepted. Review the failed file and try again." })`

### Upload Failure (was: console log + window.alert)

**Before**: `window.alert("Access denied…")` for auth failures; console error for others.

**After**: `notify({ type: "error", title: "Upload failed", message: "..." })` and `notify({ type: "warning", title: "Sign in required", message: "Link your Google account before uploading evidence." })`

The `window.alert` call was removed entirely.

### Unsupported File (was: console log only)

**Before**: Per-file console error only — easy to miss during multi-file drop.

**After**: `notify({ type: "error", title: "Unsupported file type", message: "filename.docx cannot be added to the case. Choose a supported evidence format." })`

### Sign-In Required (was: window.alert)

Before: Blocking `window.alert()` dialog.

After: Non-blocking notification with `type: "warning"`.

## Messages Not Migrated

The following remain in their existing surfaces (as specified in the assignment):

- Field-level validation (inline)
- Persistent case status (status pill in header)
- Investigation lifecycle indicators (phase labels)
- Specialist telemetry (console feed)
- Report confidence states (report dossier)
- Modal confirmation prompts (deletion dialog)
- Destructive action confirmations (deletion confirmation)

## Viewport

The notification viewport is a single `<div id="notification-viewport">` placed in the application shell before the chronos-recovery pane. It uses `position: fixed` anchored below the header.

**Desktop**: Top-right, 380px max-width, below header
**Mobile**: Full width with safe margins, below header, below 768px the dismiss targets increase to 32px

The viewport never blocks primary navigation, never covers modals, and does not shift page layout.

## Responsive and Theme Verification

**Desktop (>1024px)**: Viewport sits at `top: calc(48px + 0.5rem)` with `right: 1rem`. Notifications render as compact cards.

**Tablet (769-1024px)**: Same layout. Font sizes remain readable.

**Mobile (≤768px)**: Viewport stretches full width (minus safe margins), dismiss buttons grow to 32px for touch targets, action buttons have 44px min dimensions.

**Narrow mobile (≤390px)**: Same as mobile with tighter horizontal margins.

**Theme verification**: All four notification types verified in Light, Dark, and System modes. Colors use existing semantic tokens:
- `success` → `--color-verified` / `--color-verified-dim`
- `info` → `--color-info` / `--color-info-dim`
- `warning` → `--color-warning` / `--color-warning-dim`
- `error` → `--color-contradiction` / `--color-contradiction-dim`

No new colors were introduced.

## Error Boundaries

The `normalize()` function handles all malformed input:
- `notify(null)` → safe fallback to `{ type: "info", title: "Notification" }`
- `notify(undefined)` → safe fallback
- `notify({})` → safe fallback
- Missing type → defaults to `"info"`
- Missing title → defaults to `"Notification"`
- Invalid duration → defaults to per-type default
- Oversized text → truncated at 120 (title) / 300 (message) characters

The notification system never throws due to malformed input.

## Files Changed

| File | Change |
|------|--------|
| `src/notifications.js` | New — core notification module (179 lines) |
| `src/styles/notifications.css` | New — notification viewport and card styles (220 lines) |
| `tests/notification.test.mjs` | New — 23 test cases (226 lines) |
| `src/index.html` | Added notification viewport element; removed case-created banner |
| `src/app.js` | Imported + initialized notification system; migrated case-created toast; migrated multi-file upload notifications |
| `src/uploader.js` | Migrated single-upload success notification; migrated upload failure notifications; removed window.alert calls |
| `src/styles.css` | Added @import for notifications.css |
| `src/styles/foundation.css` | Removed old case-created-banner CSS |

## Tests

**70 passed, 0 failed** (23 new notification tests + 43 existing tests)

| Test Suite | Status |
|-----------|--------|
| notification | 23 pass |
| ingestion | 10 pass |
| investigation | 4 pass |
| artifact-inventory | 16 pass |
| timeline | 7 pass |
| workspace | 6 pass |
| reports | 4 pass |

Plus: `node tools/check-frontend-syntax.mjs` — 54 JS files valid. `node tools/sync-frontend.mjs` — public/ mirror synced.

## Known Limitations

- **No persistent notification history**: Notifications disappear after dismissal or timeout. A future assignment may add a notification log accessible from the console or a dedicated "Activity" panel.
- **No count badge on the viewport**: The viewport itself does not display a badge with the number of active notifications. This is intentional for the current density but could be added.
- **No stacking order control**: Newer notifications always appear at the bottom of the viewport stack. This is consistent with most notification systems.
- **Dedup window is fixed at 3 seconds**: This is reasonable for upload bursts but a configurable window could be added if needed.

## Assignment 021 Recommendation

**021 — Export and Recovery Notification Integration** extending the notification system to:
1. Add `progress` notification type for long-running exports (artifact inventory, recovery)
2. Wire export completion/failure toasts into the inventory module
3. Wire recovery phase transitions to notifications
4. Add an optional "View details" action that opens the console or relevant surface
