# SHERLOCK Handoff Sheet

## Current Working Area
- Primary worktree: `C:\Users\thero\.codex\worktrees\1820\Sherlock`
- Live deploy repo: `D:\Sherlock`
- Hosting serves from `D:\Sherlock\public`

## What Has Been Done
### 1) Upload flow now works
- Storage uploads are succeeding.
- The upload flow now:
  - uploads the file to Firebase Storage
  - writes a `sources` doc
  - writes a matching `jobs` doc with `status: "queued"`
- The client upload logic lives in:
  - `src/uploader.js`
  - mirrored to `D:\Sherlock\src\uploader.js`
  - mirrored to `D:\Sherlock\public\src\uploader.js`

### 2) Live UI now reads Firestore instead of mock arrays
- Dashboard / Vaults / Timeline / Config are driven from Firestore snapshots.
- The UI now emphasizes the active job with a hero card.
- Empty states and labels were rewritten in Sherlock-flavored copy.
- Key file:
  - `src/dashboardSync.js`

### 3) Upload tray feedback improved
- Uploading now shows:
  - filename
  - stage text
  - byte progress
  - percent complete
- When the job doc is created, the tray switches to a queued success state.
- Key file:
  - `src/ui.js`

### 4) Welcome modal was fixed
- The modal no longer auto-dismisses from storage/local state.
- It stays visible until the user clicks the button.
- Button copy now reads:
  - `Begin Investigation`
- Live file:
  - `D:\Sherlock\public\index.html`

### 5) Live worker exists
- Cloud Function worker file:
  - `functions/worker.js`
- It listens for queued jobs and simulates the processing path:
  - queued -> processing -> complete
  - writes canonical `artifacts` (historical `scanResults` are read-only compatibility)
  - writes `timelineEvents`

## Important File Map
- `src/uploader.js`
  - handles file upload, source doc creation, and job creation
- `src/dashboardSync.js`
  - Firestore listeners and rendering for dashboard, vaults, timeline, config
- `src/ui.js`
  - upload tray states, progress UI, failure UI, queued UI
- `functions/worker.js`
  - queued-job worker / extraction simulation
- `public/index.html`
  - live hosting shell and modal copy
- `public/src/*`
  - Hosting-facing JS copies

## Current Deployment State
- Hosting was successfully redeployed with:
  - `firebase deploy --only hosting`
- Live site:
  - `https://sherlock-xprize.web.app`

## Current Behavior To Expect
- Uploading a file should now:
  - succeed in Storage
  - create a `sources` record
  - create a `jobs` record
  - show queued / processing UI states
  - populate vault/timeline views when Firestore data appears

## Known Validation Points
- If the UI shows upload success but the queue counters stay at zero:
  - verify the `jobs` document is actually being written
  - verify the worker trigger path exactly matches:
    - `users/{uid}/projects/{projectId}/jobs/{jobId}`
  - verify the worker deployment is current
- If the Google login button seems broken:
  - check auth wiring in `src/auth.js` and the live `public/src/auth.js`
  - confirm the modal is not covering the button after the welcome dismissal

## Best Next Threads To Continue
### Thread A: Firestore pipeline validation
- Confirm exact `jobs`, `scanResults`, and `timelineEvents` docs are being created.
- Check whether the worker is firing on the live path.

### Thread B: Agent architecture
- Separate what should stay client-side, what belongs in the worker, and what becomes real backend automation.

### Thread C: UI polish
- Tighten the login button state, timeline cards, and empty states.
- Make the first-load modal feel more intentionally Sherlock-branded.

## Notes For The Next Agent
- Use the code in the repo as the source of truth, not the older pasted blueprints.
- Ignore outdated filenames like `uploadPipeline.js`; the current code uses `uploader.js`.
- Keep the deployable tree in sync with `D:\Sherlock`, because Hosting serves `public/`.
