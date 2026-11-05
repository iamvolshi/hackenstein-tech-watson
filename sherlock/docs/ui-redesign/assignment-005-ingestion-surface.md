# Assignment 005 — Ingestion Entry Surface Redesign

## Objective

Redesign the evidence ingestion entry point — the drop zone, file review, upload progress, and all terminal states — to match the minimal, glass-morphism aesthetic established in Assignments 003 (case dashboard) and 004 (case workspace). Eliminate Font Awesome icon clutter, simplify copy, and add accessibility affordances throughout.

---

## Files Changed

| File | Change |
|---|---|
| `src/index.html` | Initial drop zone markup updated to new design |
| `src/ui.js` | `resetDropZone`, `renderUploadProgress`, `renderUploadQueued`, `renderUploadFailure`, `renderStatusTicker` rewritten |
| `src/app.js` | Drag event handlers switched from Tailwind classes to `.drag-over` CSS class; `resetDropZone()` call-site updated |
| `src/styles/mission-control.css` | Full replacement of drop zone, progress, status ticker CSS with glass-morphism variables |

---

## Design Decisions

### 1. Minimal drop zone

**Before:** Three elements — icon, text line, hint line — using Font Awesome cloud icon.

**After:** Three elements — label (`Add evidence to this case`), text with link, hint — no icon. The label replaces the generic "Upload" with a case-contextual action. Font Awesome removed entirely from the idle state. (The icon also no longer appears in uploading/complete/failure states, keeping the interface text-only.)

### 2. Drag-over overlay

A `.drag-over` CSS class replaces the prior Tailwind utility approach (`border-cyan-500 bg-cyan-950/10`). The overlay shows a centred `Release to upload` message via `::after`, creating a clear affordance without relying on colour alone. Applied in `app.js:318-333`.

### 3. Upload progress

**Before:** Icon + file name + "Uploading to Storage" label + progress bar + byte text.

**After:** "Transferring to protected storage" label (aligns with SHERLOCK's security posture) + file name + progress bar with `role="progressbar"`, `aria-valuenow` updated via `updateUploadProgress` + byte text. The progress bar is shorter (3px vs 4px), rounded, and uses `--color-info` instead of `--agent47`.

### 4. Terminal states

| State | Before | After |
|---|---|---|
| **Queued (complete)** | Green checkmark icon + message + "QUEUED" uppercase | `ops-drop-complete` class, green text, "Queued for processing" sentence case, no icon |
| **Failed** | Red X icon + "Upload Failed" + error message | `ops-drop-failed` class, `aria-invalid="true"` on drop zone, retry hint text ("Click to retry, or drag a file here"), no icon |
| **Partial / multi-file** | Not explicitly handled | Retained existing queued logic but with cleaner markup |

### 5. Status ticker

The ticker in the ingestion panel footer was updated:

- Standby text: `"SYSTEM STANDBY // NO ACTIVE INGESTION RUNNING"` → `"System standby — no active ingestion"`
- Status labels: Emoji-prefixed uppercase (`🔄 INGESTED`, `⚙️ EXTRACTING`, `🧠 MAPPING`, `✅ RECOVERED`) → plain sentence case (`"Ingested"`, `"Extracting"`, `"Processing"`, `"Recovered"`)
- Dividers: `" | "` text → thin CSS-styled `<span>` separators

### 6. Accessibility

- Drop zone has `role="button"`, `tabindex="0"`, descriptive `aria-label="Add evidence to the active case"`
- Uploading state: `aria-busy="true"` set on drop zone
- Progress bar: `role="progressbar"`, `aria-valuenow`/`aria-valuemin`/`aria-valuemax` with `aria-label="Upload progress"`
- Failure state: `aria-invalid="true"` on drop zone
- Focus-visible outline added to drop zone

---

## CSS Architecture

All new styles live in `mission-control.css` under the `/* --- Evidence Intake (Drop Zone) --- */` section. They consume the existing glass-morphism design tokens from `foundation.css` (`--glass-bg`, `--glass-bg-dark`, `--glass-bg-card-hover`, `--glass-border-strong`, `--color-info`, `--color-info-dim`, `--color-verified`, `--color-contradiction`, `--color-contradiction-dim`, `--font-weight-semibold`, `--font-mono`).

No new CSS custom properties were introduced. The glass tokens deployed for the dashboard redesign were sufficient.

---

## Verification

All 43 existing tests pass across all six test suites:

```
test:workspace        — 6/6 pass
test:ingestion        — 10/10 pass
test:investigation    — 4/4 pass
test:timeline         — 7/7 pass
test:reports          — 4/4 pass
test:artifact-inventory — 16/16 pass
```

Syntax check: `npm run syntax:frontend` passes (52 files).
