# Frontend Development

## Source and Mirror Workflow

`src/` is the source of truth for the SHERLOCK application. Firebase Hosting
serves its deterministic mirror from `public/`:

- `src/index.html` becomes `public/app.html`.
- `src/styles.css` and `src/styles/` become `public/styles.css` and
  `public/styles/`.
- JavaScript under `src/` becomes the same path under `public/src/`.
- Hosting-only files such as `public/src/theme.js` remain outside the mirror.

Run `npm run frontend:sync` after source changes. CI and pre-deploy validation
should run `npm run frontend:check`; it exits non-zero when any mirrored file is
missing or different.

## Module Layout

- `src/dashboardSync.js` coordinates session state, listeners, and feature
  rendering. Pure cards, tree rendering, shared conversions, and telemetry
  constants live under `src/dashboard/`.
- `src/ui.js` is the compatibility facade for shared terminal, upload, status,
  and recovery rendering. Chronos, Chambers, dialogs, navigation, formatting,
  and shared escaping live under `src/ui/`.
- `src/styles.css` imports ordered feature sheets from `src/styles/`:
  foundation, Mission Control, Chronos/Pocket Watch, and Chambers.

Keep stateful coordination in the facade and move isolated rendering or
formatting into the relevant feature module. Existing imports from `ui.js`
remain supported.

## Browser Validation

Install the browser runtime once:

```powershell
npm install
npx playwright install chromium
```

Run the suite:

```powershell
npm run test:e2e
```

Set `SHERLOCK_E2E_BASE_URL` to test a local Hosting emulator. The signed-in
workflow uses a disposable anonymous Firebase account, so anonymous sign-in
must be enabled only for the controlled test window and disabled immediately
afterward. The workflow resets its workspace; interrupted runs must have their
temporary Auth user, Firestore documents, and Storage prefix removed.

The rich fixture is a minimal ChatGPT export ZIP. It intentionally produces
conversation artifacts, Chronos records, specialist telemetry, and
investigation synthesis.

Add future tests under `tests/e2e/`. Prefer role or stable feature selectors,
assert visible state at every transition, and retain traces/screenshots only on
failure.

## Required Frontend Checks

```powershell
npm run syntax:frontend
npm run frontend:check
npm run test:e2e
```

Backend and Firestore emulator suites remain required before a release.
