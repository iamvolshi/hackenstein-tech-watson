# ArchePersona Milestones & Releases

## 2026-07-19 — Narrative Reconstruction Engine

**Status:** Implemented locally; deployment pending

**Implementation:**

- Added normalized transcript records with participants, timestamps,
  attachments, evidence identifiers, and canonical source references.
- Added deterministic project identity resolution, typed narrative event
  detection, project arcs, and an overall evidence-backed journey summary.
- Added explicit confirmed, inferred, and unresolved evidence states.
- Projected reconstructed events into Pocket Watch with project/type/confidence
  metadata and direct navigation to supporting artifacts.
- Preserved native binary files during archive export, including binaries with
  no extractable text; conversation-derived documents remain Markdown.
- Added owner-scoped, backend-write-only Firestore coverage for all new derived
  collections.

**Verification:**

- Backend tests: 830/830 passing across 46 suites
- Frontend model tests: 49/49 passing
- Frontend syntax: 35/35 files passing
- Frontend mirror verification: 42/42 files synchronized
- Firestore rules: production-target dry-run compilation passed
- Firestore emulator execution requires Java and remains pending locally

Every meaningful milestone must be recoverable.

## 2026-07-18 — Artifact Reconstruction & Bulk Archive Export

**Status:** Production validated

**Starting baseline:** `0b26b5b`

**Implementation commit:** `697c1a4`

**Implementation:**

- Added one shared reconstruction contract for preview and export, preserving
  Markdown bodies, canonical provenance, edit overlays, duplicate/revision
  metadata, and explicit reconstruction warnings.
- Added resumable, case-scoped archive jobs with 50-item batches, a 500-item
  ceiling, bounded leases/retries, duplicate-run rejection, cancellation,
  24-hour expiry, and scheduled cleanup.
- Added selected, filtered, and all-results export controls plus truthful
  progress, reload restoration, and an owner-validated download workflow.
- ZIPs contain a portable `SHERLOCK-Archive` tree, Markdown work products,
  `archive-index.md`, body-free `manifest.json`, and `source-map.csv`.
- Archive access uses an unguessable Storage object token returned only by the
  owner callable; object cleanup revokes access without IAM signing changes.

**Production validation:**

- A newly created non-admin user exported one selected item, six filtered code
  items, and all 55 items across two processing batches.
- Each downloaded ZIP was opened and inspected; manifest counts, unique paths,
  provenance mapping, Markdown tables, fenced code, and block quotes passed.
- Duplicate active export rejection, refresh/download restoration, 1440px,
  390px, and 320px layouts, Workspace Reset, and sibling-case isolation passed.
- A read-only audit examined 500 existing canonical production artifacts,
  recovered 73 items, and exported seven non-empty representative files across
  architecture, unclassified, document, code/configuration, handoff, prompt,
  and plan categories.

**Verification:**

- Backend tests: 778/778 passing across 42 suites
- Firestore emulator security tests: 37/37 passing
- Ingestion model tests: 10/10 passing
- Investigation model tests: 4/4 passing
- Artifact Inventory model tests: 4/4 passing
- Frontend JavaScript syntax: 32 files passing
- Frontend mirror verification: 39 files passing
- Production browser workflows: 2/2 passing

**Deployment and cleanup:**

- Deployed Hosting and only the new archive functions plus reconstruction and
  case-reset functions affected by this milestone.
- Firestore rules/indexes and Storage rules/configuration were not deployed.
- Anonymous authentication was restored to disabled; disposable users, cases,
  jobs, Storage objects, and temporary validation files were removed.
- No IAM mutation was performed; protected earlier tags remain unchanged.

---

## 2026-07-17 — Ingestion Experience & Live Evidence Pipeline

**Status:** Production validated

**Implementation:**

- Replaced artificial ingestion percentages and delayed stage playback with one source-scoped model derived from Storage bytes, jobs, sources, canonical artifacts, timeline events, and Chronos signals
- Added a bounded per-source Chronos `building_chronos` / `complete` boundary for concurrent sources and deterministic refresh recovery
- Added source-isolated operation selection, real counts, sanitized success/warning/failure states, bounded logs, keyboard focus containment, reduced-motion compatibility, and responsive Pocket Watch layouts
- Kept `artifacts` canonical and excluded `scanResults` from every new-ingestion stage and count
- Documented stage authority, reconnection limits, retry identity, privacy, and cost behavior in `../lifecycle/INGESTION_LIFECYCLE.md`

**Verification:**

- Backend tests: 707/707 passing across 35 suites
- Focused ingestion tests: 7/7 passing
- Firestore rules tests: 33/33 passing
- Production browser workflows: 2/2 passing
- Frontend syntax: 28/28 passing
- Frontend mirrors: 33/33 synchronized
- Overlay validation: 1440px, 390px, and 320px passing without horizontal overflow
- Workspace Reset, sibling-case survival, cross-case isolation, canonical artifact visibility, source deletion, and historical fallback isolation: passing
- Firestore and Storage rules compile; neither ruleset changed or was deployed
- Anonymous sign-in disabled; disposable identity/profile removed; zero recent anonymous identities and zero disposable global jobs remain
- No Firebase Rules cross-service IAM binding exists; no IAM changes were made

**Deployment:**

- Project: `sherlock-xprize`
- Deployed only `onSourceTextExtracted` and Hosting
- Rules, indexes, Storage paths, Workspace Reset, relationships, and the canonical evidence model were not deployed or changed

## Convention

**Milestone** — internal engineering checkpoint.

```
<area>-YYYY-MM-DD-HHMM
```

**Release** — something users actually receive.

```
release-YYYY-MM-DD-HHMM
```

### Rules

- 24-hour local time (`HHMM`)
- ISO date (`YYYY-MM-DD`)
- Lowercase
- Hyphen-separated
- One annotated tag per milestone/release
- Every tag gets a meaningful annotation
- No generic `v1`, `v2`, or `release` tags

### "Never leave green"

Before stopping for the day:
- `git status` → clean
- Every milestone committed
- GitHub synchronized
- `./MILESTONES.md` updated if applicable
- Tag created if milestone
- Deployment complete (if applicable)

---

## about-page-2026-07-16-0652

**Date:** 2026-07-16 06:52

**Commit:** `3a8cf09`

**Tag:** `about-page-2026-07-16-0652`

**Purpose:** Restore and finalize the museum-style About page after regression investigation.

**Verification:**
- Desktop
- Mobile
- GitHub pushed
- Firebase deployed

**Notes:**
- Forensically investigated git history — only one commit ever touched `public/about.html`
- Discovered museum-style version existed only as uncommitted local modifications
- Recovered from archived development snapshots in `archive/about-history/`
- Restored Hero/Agents images and committed them as production assets
- Introduced logo CTA (`logo.png`) with hover animation
- Refined footer: logo in left column, ArchePersona links, removed stray nav link
- Created `archive/about-history/README.md` documenting full edit chronology
- Documented recovery workflow to prevent future loss

---

## theme-system-2026-07-16-0706

**Date:** 2026-07-16 07:06

**Commit:** `ac621c5`

**Tag:** `theme-system-2026-07-16-0706`

**Purpose:** Implement complete SHERLOCK appearance system with Dark, Light, and System themes.

**Verification:**
- Desktop
- Mobile
- GitHub pushed
- Firebase deployed
- System follows OS preference
- Light loads correctly
- Dark loads correctly
- Theme changes instantly
- No refresh
- No flash
- Theme survives refresh
- Privacy Gate layout preserved
- Existing authentication untouched

**Notes:**
- Introduced three themes: System (default), Light, Dark
- System mode respects `prefers-color-scheme` media query
- Light theme designed as warm archival workspace (off-white, ivory panels, warm gray borders)
- Dark theme preserves existing Mission Control appearance
- Theme values defined via CSS custom properties in `[data-theme="light"]` and `[data-theme="dark"]` blocks
- Chambers workspace also themed for light mode
- Theme selector placed in Privacy Gate modal header top-right
- Theme persistence via `localStorage` key `sherlock-theme`
- Flash prevention via synchronous `<head>` script that applies theme before any rendering
- Smooth 300ms transition on theme switch via `.transitioning` class
- System theme change listener updates theme dynamically
- Created `public/src/theme.js` module for future programmatic access
- Agent accent colors (cyan, gold, green) preserved across both themes
- No icon redesign, no layout changes, only presentation

---

## release-theme-verified-2026-07-16-0724

**Date:** 2026-07-16 07:24

**Tag:** `release-theme-verified-2026-07-16-0724`

**Purpose:** Formal smoke test verification of SHERLOCK theme system.

**Smoke Test Results:**

| # | Scenario | Result |
|---|----------|--------|
| 1 | First Visit — system default, no flash | PASS |
| 2 | System Mode — OS light/dark, change listener | PASS |
| 3 | Light Mode — persistence (refresh, new tab, reopen) | PASS |
| 4 | Dark Mode — persistence (refresh, new tab, reopen) | PASS |
| 5 | Privacy Gate — placement, immediate change, Google auth | PASS |
| 6 | Application — all selectors use CSS variables, Chambers themed | PASS |
| 7 | Accessibility — focus indicators, AAA contrast both themes | PASS |
| 8 | Performance — no FOUC, no flash, no console errors, no layout shifts | PASS |
| 9 | Responsive — selector positioned absolutely, no layout impact | PASS |
| 10 | Regression — About page matches tag, landing page unchanged, Firebase routing intact | PASS |

**Methodology:**
- Fetched live pages (/, /app.html, /about) and verified HTML structure
- Verified CSS variable definitions in all theme blocks (`:root`, `[data-theme="light"]`, `[data-theme="dark"]`)
- Verified Chambers workspace has complete light/dark variable sets
- Verified flash-prevention script is synchronous in `<head>`
- Verified 3 theme option buttons in Privacy Gate modal header
- Verified Google auth flow (`closeWelcomeModal` + `close-modal-btn`) is separate from theme code
- Verified focus-visible indicators on interactive elements
- Verified contrast ratios: Light `#1e1b16`/`#f3efe8` → AAA, Dark `#e8eef7`/`#070d16` → AAA
- Verified About page diff against `about-page-2026-07-16-0652` tag is empty (matches exactly)
- Verified Firebase routing returns correct content for all paths

---

## architecture-2026-07-16-0745

**Date:** 2026-07-16 07:45

**Commit:** `3092fc6`

**Tag:** `architecture-2026-07-16-0745`

**Purpose:** Establish the canonical SHERLOCK architecture document.

**Verification:**
- Document covers all 15 sections as specified
- Reflects actual codebase (verified by reading all major source files)
- Cross-references added to README.md, ./STANDARDS.md, .opencode/./STANDARDS.md
- Architectural invariants documented
- Future architecture clearly separated from implemented architecture
- Glossary defines all canonical terms

**Notes:**
- Created `../architecture/ARCHITECTURE.md` at repository root
- Document is the constitutional reference for SHERLOCK
- All architectural decisions must remain consistent with it
- Updated README.md with documentation section linking to ../architecture/ARCHITECTURE.md
- Updated ./STANDARDS.md with architectural change rule
- Updated .opencode/./STANDARDS.md with architectural invariants and ../architecture/ARCHITECTURE.md reference
- Explored entire codebase (Cloud Functions, frontend, ingestion pipeline, agent system, THECO, Cost Boss) to ensure accuracy
- Document avoids implementation trivia — focuses on principles, system design, and enduring architecture

---

## light-theme-palette-2026-07-16-0917

**Date:** 2026-07-16 09:17

**Commit:** `d87a07b`

**Tag:** `light-theme-palette-2026-07-16-0917`

**Purpose:** Refine SHERLOCK light theme palette — museum archive direction.

**Verification:**
- Light bg = #d8d0c0 (warm parchment)
- Light panel = #ece4d4 (archival paper)
- Light border = #b8a88e (bronze-gray)
- Light watson = #3a9aa8 (oxidized teal)
- Light smith = #3a8a5a (institutional green)
- Light Wiggins accent = #b8952e (antique brass)
- Dark theme unchanged

**Notes:**
- Direction: Museum archive, brass instruments, old technical paper
- Not: washed-out, generic beige, bright SaaS pastel
- Converted 10 hardcoded rgba(0,0,0,...) backgrounds to CSS variables
- Updated Chambers workspace to match new palette
- All agent colors updated to restrained, intentional tones
- Text hierarchy increased for readability

---

## eod-stable-baseline-2026-07-16-1729

**Date:** 2026-07-16 17:29

**Final Production Commit:** `1776394`

**Tag:** `eod-stable-baseline-2026-07-16-1729`

**Purpose:** Record the verified end-of-day SHERLOCK production baseline after specialist pipeline, Chronos, storage, telemetry, theme, and navigation stabilization.

**Major Systems Completed:**
- Stable specialist pipeline with deterministic Lestrade, Wiggins, and Mycroft execution
- Gemini primary synthesis routing with OpenRouter as optional fallback
- Required Firestore assignment and findings indexes
- Specialist lifecycle repair with richer telemetry, terminal ordering, and narrative improvements
- Chronos summary generation and lossless oversized artifact payload storage
- Chronos import overlay, workspace reset overlay, real reset progress stages, reverse reset watch motion, and elapsed timers
- Pocket Watch light/dark theme inheritance
- Mission Control and Pocket Watch metric synchronization
- Corrected Chronos completion navigation
- Mobile About-page image scaling

**Verification:**
- Frontend and backend test suites passed
- Source/public mirrors verified where applicable
- Firestore indexes active
- Functions deployed where backend changes required
- Firebase Hosting deployed for frontend changes
- Live production state verified after final frontend deployment

**Deployment:**
- Project: `sherlock-xprize`
- Live URL: https://sherlock-xprize.web.app

**Notes:**
- Production code stable, pushed, deployed, and live at final production commit `1776394`
- Milestone documentation is intentionally separate from production code changes

---

## non-admin-security-access-validation-2026-07-17-1140

**Date:** 2026-07-17 11:40

**Starting Baseline:** `35a2f56`

**Implementation Commit:** `a2144cd`

**Tag:** `non-admin-security-access-validation-2026-07-17-1140`

**Purpose:** Harden Firestore and callable-function ownership boundaries and validate SHERLOCK's production data workflow with a newly created non-admin user.

**Security Outcomes:**
- Every frontend Firestore path has an explicit owner, administrator, or backend-only contract
- Cross-user, unauthenticated, malformed, schema-polluting, and privilege-escalating access is denied
- Case, source-intake, queued-job, derived project, and investigation ownership is immutable from the client
- Callable investigation workflows verify ownership instead of accepting or reassigning arbitrary investigation identifiers
- Anonymous authentication used for the disposable smoke account was disabled after validation

**Verification:**
- Existing backend regression suite: 683/683 passing
- Ownership contract tests: 3/3 passing
- Combined backend suite: 686/686 passing across 33 suites
- Firestore emulator security suite: 31/31 passing
- JavaScript syntax checks passing
- `src/` and `public/src/` frontend mirrors synchronized
- Production non-admin Web SDK workflow passed profile, case, upload/queue, processing, Chronos, Mission Control reads, Pocket Watch reads, Ask Sherlock, synthesis, source deletion, and workspace reset
- Disposable production users and their data were deleted after the smoke

**Deployment:**
- Project: `sherlock-xprize`
- Scope: Firestore rules and Cloud Functions only
- Firestore rules were recompiled and released after the final administrator-claim guard
- Live URL: https://sherlock-xprize.web.app

**Known Validation Boundary:**
- The hosted frontend was loaded and inspected separately, but an authenticated visual pass through every screen was not performed because no separate non-admin Google account was available in the controlled browser session. The production smoke exercised the same Firebase Web SDK contracts with a disposable non-admin account.

---

## browser-validation-and-frontend-stabilization-2026-07-17-1226

**Date:** 2026-07-17 12:26

**Starting Baseline:** `ca2bdba`

**Implementation Commit:** `6be8838`

**Tag:** `browser-validation-and-frontend-stabilization-2026-07-17-1226`

**Purpose:** Establish reproducible visible-browser validation and reduce frontend maintenance risk without changing SHERLOCK's architecture, data model, Firestore rules, or Cloud Functions behavior.

**Browser Validation:**
- Added a serial Playwright production workflow with visible assertions from disposable sign-in through workspace reset
- Added a deterministic ChatGPT export fixture that produces three conversation artifacts, Chronos records, investigation synthesis, and populated Lestrade, Wiggins, and Mycroft terminals
- Verified Mission Control, Pocket Watch, Chambers, evidence preview, Ask Sherlock, source deletion, workspace reset, deleted content, signed-out upload denial, unsupported upload rejection, and stale route recovery
- Corrected deep `/app/...` asset loading by using root-relative application assets
- Disposable users, Firestore data, investigations, and Storage prefixes were deleted after validation
- Anonymous sign-in was disabled again after every controlled test window

**Frontend Stabilization:**
- Reduced `ui.js` to a compatibility facade with Chronos, Chambers, dialogs, navigation, formatting, and shared utilities in feature modules
- Extracted dashboard cards, chronology trees, telemetry constants, and shared conversions from `dashboardSync.js`
- Split the application stylesheet into foundation, Mission Control, Chronos/Pocket Watch, and Chambers feature sheets without visual redesign
- Established `src/` as the source of truth with deterministic sync and verification for 31 hosted files
- Removed the unused legacy `public/src/styles.css` duplicate

**Verification:**
- Backend tests: 686/686 passing across 33 suites
- Firestore rules tests: 31/31 passing
- Browser tests against the refactored local Hosting build: 2/2 passing
- Browser tests against deployed production Hosting: 2/2 passing
- Frontend JavaScript syntax: 26 files passing
- Frontend mirror verification: 31 files passing
- Production deep-link visual inspection confirmed frontend initialization

**Deployment:**
- Project: `sherlock-xprize`
- Scope: Firebase Hosting only
- Live URL: https://sherlock-xprize.web.app

**Notes:**
- No Firestore rules, Cloud Functions, database schemas, backend dependencies, or Firebase SDK versions changed
- The three pre-existing backup files remain untracked and untouched

---

## workspace-reset-relationship-repair-2026-07-17-1355

**Date:** 2026-07-17 13:55

**Starting Baseline:** `adbb7cd`

**Implementation Commit:** `e50a0dd`

**Tag:** `workspace-reset-relationship-repair-2026-07-17-1355`

**Purpose:** Repair the production Workspace Reset relationship failure without
weakening the Version 1 case/project contract or broadening deletion scope.

**Root Cause and Repair:**
- The resolver evaluated an existing `project_sherlock_live` parent as a
  Version 1 parent before recognizing an explicitly historical case
- Frontend case and project state could also be sourced independently
- Reset now resolves the active case document immediately before the request
  and the backend resolves one authoritative relationship context
- Version 1 requires the same-ID schema version 1 case/project pair
- Historical fallback requires exactly one unambiguous owner case with neither
  relationship field and resolves only to `project_sherlock_live`
- The reset worker revalidates the persisted context before mutation and every
  stage reuses it
- Cross-case source, investigation, or explicitly case-bound job data fails
  closed before any deletion
- Missing already-deleted records remain safe for retry

**Verification:**
- Backend tests: 696/696 passing across 34 suites
- Firestore emulator security tests: 33/33 passing
- Production browser workflows: 2/2 passing
- Two-case isolation passed, including proof that the sibling source survived
  the first case reset
- Exact production historical-parent probe completed successfully
- Frontend JavaScript syntax: 26 files passing
- Frontend mirror verification: 31 files passing
- Firestore and Storage rules compiled successfully

**Deployment and Cleanup:**
- Deployed only Hosting, `deleteUserData`, and
  `onWorkspaceResetRequested`
- Anonymous authentication was disabled after both controlled validation
  windows
- All disposable identities and probe data were removed
- No recent anonymous identities remain
- No cross-service Firebase Rules IAM binding or other IAM delta remains

**Notes:**
- The protected `case-project-investigation-relationship-contract-2026-07-17-1315`
  and `eod-stable-baseline-2026-07-16-1729` tags were not modified
- The controlled `scanResults` migration remains isolated in the named local
  stash and was not mixed into this repair
- The three pre-existing backup files remain untracked and untouched

---

## case-project-investigation-relationship-contract-2026-07-17-1315

**Date:** 2026-07-17 13:15

**Starting Baseline:** `a215083`

**Implementation Commit:** `f787f57`

**Production Access Fix:** `55a2ead`

**Tag:** `case-project-investigation-relationship-contract-2026-07-17-1315`

**Purpose:** Establish and enforce a versioned identity relationship between
cases, project namespaces, sources, jobs, and investigations while preserving
explicit historical compatibility.

**Relationship Contract:**
- One user may own many cases; every version 1 case has exactly one project
  namespace and uses `projectId == caseId`
- Version 1 case and project parent documents are created atomically and carry
  immutable owner, case, project, and schema identities
- Sources, jobs, and investigations are bound to the same owner/case/project
  tuple; investigations also record their source and artifact identities
- Stored relationship fields are authoritative; only historical cases without
  versioned identity fields use the explicit `project_sherlock_live` fallback
- No historical relationship was guessed or backfilled, and the active
  `scanResults` compatibility model was not changed

**Security and Workflow Outcomes:**
- Firestore rules deny standalone or mismatched case/project creation,
  cross-user access, identity reassignment, wrong-case sources, orphan jobs,
  schema pollution, and legacy-field injection
- Case creation, restoration, uploads, job listeners, Ask Sherlock, source
  deletion, and workspace reset now use the resolved case/project relationship
- Server-side handlers validate relationship identity before processing,
  dispatching, deleting, or resetting data
- Version 1 source investigations use scoped deterministic identifiers to avoid
  collisions across users, cases, and projects
- Cloud Storage remains UID/path scoped; the Firestore source intake is the
  relationship enforcement point, and failed intake objects are cleanup eligible

**Verification:**
- Backend tests: 690/690 passing across 34 suites
- Firestore emulator security tests: 33/33 passing
- Production browser workflows: 2/2 passing
- Two-case isolation verified each case saw one own source and zero sources from
  the sibling case
- Frontend JavaScript syntax: 26 files passing
- Frontend mirror verification: 31 files passing
- Firestore and Storage rules compile successfully
- Anonymous sign-in restored to disabled after validation
- Four disposable identities and their scoped Auth, Firestore, investigation,
  job, and Storage data were cleaned

**Deployment:**
- Project: `sherlock-xprize`
- Deployed Firestore rules, Storage rules, Hosting, and the relationship-aware
  Cloud Functions
- Live URL: https://sherlock-xprize.web.app

**Notes:**
- The production tag `eod-stable-baseline-2026-07-16-1729` was not modified
- A temporary cross-service Rules IAM experiment was removed; no IAM delta
  remains
- The three pre-existing backup files remain untracked and untouched

---

## architecture-reconciliation-and-data-model-simplification-2026-07-17-1243

**Date:** 2026-07-17 12:43

**Starting Baseline:** `bfabe68`

**Implementation Commit:** `e6de189`

**Tag:** `architecture-reconciliation-and-data-model-simplification-2026-07-17-1243`

**Purpose:** Reconcile SHERLOCK's case-centric product language with its
implemented Firestore model, document canonical and derived ownership, and
remove only compatibility code proven to have no callers.

**Architecture Outcomes:**
- Added `../architecture/DATA_MODEL.md` as the complete persisted-path inventory, including
  creators, readers, classifications, rebuild boundaries, and removal contracts
- Established cases as user-visible metadata and projects as descendant
  namespaces whose parent documents are not required to exist
- Established artifacts as canonical recovered evidence, investigation evidence
  as scoped snapshots, and Chronos/project telemetry records as derived views
- Documented `scanResults` as active legacy compatibility data with explicit
  retirement prerequisites
- Corrected the active recovery brief path to `state/recoveryBrief`
- Identified sibling `agentLogs` and `recoveryBrief` collections as rule-reserved
  compatibility paths without production persistence
- Removed the unused `buildHeroJobCard` frontend export after confirming it had
  no importer or caller

**Verification:**
- Backend tests: 686/686 passing across 33 suites
- Firestore rules tests: 31/31 passing
- Production browser workflows: 2/2 passing
- Frontend JavaScript syntax: 26 files passing
- Frontend mirror verification: 31 files passing
- Anonymous sign-in restored to disabled after the production smoke
- Disposable browser-test identity, two investigation trees, and scoped Storage
  data removed

**Deployment:**
- No deployment required
- No active Firestore rules, Cloud Functions, indexes, dependencies, or
  reachable frontend behavior changed

**Notes:**
- The production tag `eod-stable-baseline-2026-07-16-1729` was not modified
- `scanResults`, `DEFAULT_CAPABILITY`, and backend diagnostic compatibility
  labels remain because their active or external compatibility contracts could
  not be safely retired
- The three pre-existing backup files remain untracked and untouched

---

## controlled-scanresults-migration-2026-07-17-1423

**Date:** 2026-07-17 14:23

**Starting Baseline:** `bac6468`

**Implementation Commit:** `40b1556`

**Tag:** `controlled-scanresults-migration-2026-07-17-1423`

**Purpose:** Make `artifacts` the sole canonical recovered-evidence model while
preserving deterministic, observable access to scan-only historical sources.

**Migration Outcomes:**
- Production ingestion writes canonical artifacts only; it no longer creates
  or enriches `scanResults`
- Ordinary text sources use deterministic `{sourceId}_source` artifacts
- Archives use canonical conversation and mixed-file artifacts, with one source
  artifact only when an archive produces no child artifacts
- Chronos mapping, Chronos summaries, investigation dispatch, Ask Sherlock,
  Mission Control, Pocket Watch, and Chambers prefer artifacts per source
- A scan result is consulted only when that source has no canonical artifact
- Compatibility hits record subsystem, timestamp, count, and source IDs under
  `state/scanResultsCompatibility`; evidence content and filenames are excluded
- Existing scan results were neither backfilled nor broadly deleted
- Source deletion and Workspace Reset retain explicitly requested,
  relationship-validated compatibility cleanup

**Workspace Reset Preservation:**
- The frontend authoritative-case reread and backend single validated identity
  context remain unchanged
- Version 1 continues to require `projectId == caseId`
- Historical resolution remains limited to one unambiguous case using
  `project_sherlock_live`
- Two-case isolation, zero cross-case visibility, sibling survival, and
  production reset completion passed

**Verification:**
- Backend tests: 699/699 passing across 34 suites
- Firestore emulator security tests: 33/33 passing
- Production browser workflows: 2/2 passing
- Historical scan-only Ask Sherlock probe: passing with one
  `artifact_search_legacy` telemetry hit
- Frontend JavaScript syntax: 26 files passing
- Frontend mirror verification: 31 files passing
- Firestore and Storage rules compile successfully
- Anonymous sign-in restored to disabled
- Disposable production identities and their Firestore/Storage scope removed;
  zero recent anonymous users remain
- No Firebase Rules cross-service IAM binding exists

**Deployment:**
- Project: `sherlock-xprize`
- Deployed Hosting and Cloud Functions `processJobScan`,
  `onSourceTextExtracted`, `onChronosSummaryJobWritten`, and `sherlockChat`
- Firestore and Storage rules were unchanged and therefore compile-checked
  without deployment
- Live URL: https://sherlock-xprize.web.app

**Notes:**
- Reconciled preserved stash
  `2d045e5b76a7e3188d53c7f3e32f31239137fd4d` onto the repaired baseline
- Protected production tags were not moved, deleted, or overwritten
- The three pre-existing backup files remain untracked and untouched

---

## legacy-compatibility-observatory-2026-07-17-1455

**Date:** 2026-07-17 14:55

**Starting Baseline:** `d707489`

**Implementation Commit:** `c55abdd`

**Tag:** `legacy-compatibility-observatory-2026-07-17-1455`

**Purpose:** Establish privacy-safe production evidence and objective gates for
eventual `scanResults` retirement without changing compatibility behavior.

**Observatory Outcomes:**
- Inventoried and classified every remaining compatibility reference as
  durable documentation/shape support, historical tooling, temporary migration
  support, or likely-removable presentation diagnostics; no dead code was
  proven
- Added aggregate counters for canonical reads, artifact misses, successful and
  failed fallbacks, historical hits, Version 1 hits, subsystem, relationship
  mode, timestamps, and hashed source identifiers
- Added a read-only developer report plus explicit one-time zero-counter
  observation initialization
- Added source classification, reconstruction feasibility, and a fail-closed
  retirement evaluator requiring a 90-day window and independent approvals
- Telemetry contains no evidence content, filenames, tokens, raw documents, or
  raw user identifiers

**Production Snapshot:**
- 902 canonical artifacts
- One compatibility record, already represented by canonical artifacts
- Zero scan-only sources and zero Version 1 compatibility records
- The remaining record is historical, payload-recoverable, and case-mapping
  ambiguous; it was retained without backfill, reassignment, or deletion
- Observation window initialized at zero reads/hits on 2026-07-17
- Retirement readiness: blocked by observation age, historical ambiguity,
  unvalidated recovery tooling, and absent administrator approval

**Verification:**
- Backend tests: 707/707 passing across 35 suites
- Firestore emulator security tests: 33/33 passing
- Production browser workflows: 2/2 passing
- Two-case isolation, sibling survival, and Workspace Reset: passing
- Provider-independent production historical retrieval: passing
- Observatory probe: one historical hit, one artifact miss, one successful
  fallback, zero failed fallbacks, zero Version 1 hits, privacy-safe hashes
- Frontend JavaScript syntax: 26 files passing
- Frontend mirror verification: 31 files passing
- Firestore and Storage rules compile successfully
- Anonymous sign-in restored to disabled; zero recent anonymous users remain
- No Firebase Rules cross-service IAM binding exists

**Deployment:**
- Project: `sherlock-xprize`
- Deployed only `onSourceTextExtracted`, `onChronosSummaryJobWritten`, and
  `sherlockChat`
- Hosting, ingestion, Firestore rules, Storage rules, Workspace Reset, identity
  relationships, and user-facing behavior were unchanged

**Notes:**
- A historical callable probe reached the model stage but its client timed out;
  retrieval and telemetry were therefore verified separately through the exact
  provider-independent artifact-search path
- No production compatibility record was migrated, rewritten, or deleted
- Protected production tags remain unchanged
- The three pre-existing backup files remain untracked and untouched

---

## chronos-terminal-integrity-2026-07-17-1623

**Date:** 2026-07-17 16:23

**Starting Baseline:** `b586812`

**Implementation Commit:** `4c1f07a`

**Tag:** `chronos-terminal-integrity-2026-07-17-1623`

**Purpose:** Ensure every Chronos attempt reaches, or can be recovered into, a
truthful terminal state while canonical evidence remains usable.

**Lifecycle Outcomes:**
- Added source-scoped `queued`, `building`, `complete`,
  `complete_with_warnings`, `failed`, `timed_out`, and `cancelled` states
- Added attempt-guarded transitions, deterministic attempt-specific jobs,
  idempotent completion, explicit bounded failure/warning categories, and a
  three-attempt cap
- Added a protected owner/case/project/source-validated retry callable which
  reuses canonical artifacts without re-upload, re-extraction, or
  `scanResults` writes
- Added ten-minute authoritative leases and a five-minute scheduled recovery
  worker using a bounded 100-record, index-free collection-group scan
- Separated evidence readiness from Chronos readiness in the overlay; failed
  and timed-out attempts preserve evidence access and show retry only when
  valid
- Added privacy-safe lifecycle counters, failure categories, retry outcomes,
  and queued/processing duration totals

**Production Validation:**
- Existing browser workflows: 2/2 passing, including cross-case isolation,
  sibling-case survival, Pocket Watch, source deletion, and Workspace Reset
- Controlled admin-only `SUMMARY_WRITE_FAILED` attempt rendered an explicit
  Chronos failure while canonical evidence remained available
- Non-admin UI retry advanced from attempt 2 to attempt 3 and completed
- Source and canonical artifact counts remained unchanged across retry;
  new-ingestion `scanResults` count remained zero
- Admin-only expired-lease probe was repaired to `timed_out`, retryable, and
  `LEASE_EXPIRED`; the probe was then deleted
- Recovery scheduler completed in production with the index-free query path
- Responsive smoke passed at 1440px, 390px, and 320px with no document-level
  horizontal overflow

**Verification:**
- Backend tests: 718/718 passing across 36 suites
- Ingestion model tests: 10/10 passing
- Firestore emulator security tests: 34/34 passing
- Frontend JavaScript syntax: 28 files passing
- Frontend mirror verification: 33 files passing
- Firestore and Storage rules compile successfully
- Duplicate delivery/completion, invalid transitions, active/complete retry
  denial, cross-case retry denial, stale report/repair, warning restoration,
  failure restoration, and authoritative timeout restoration are covered
- Anonymous sign-in restored to disabled; zero recent anonymous identities
- IAM was not changed

**Listener Observation:**
- Chronos adds no polling and no artifact listener
- Source-signal snapshots reuse the aggregate `renderAll()` path, so lifecycle
  writes can rebuild view models but do not trigger another artifact read
- Broader render/listener optimization remains a future large-case performance
  milestone; no correctness or severe-cost problem justified expanding scope

**Deployment:**
- Project: `sherlock-xprize`
- Deployed only Hosting and Cloud Functions `onSourceTextExtracted`,
  `onChronosSummaryJobWritten`, `retryChronos`, and
  `scheduledChronosRecovery`
- Firestore rules, indexes, Storage rules, Storage configuration, and unrelated
  functions were not deployed

**Cleanup and Preservation:**
- Controlled validation cases, sources, storage objects, timeout probe, and
  disposable identities were removed
- Workspace Reset relationship behavior and canonical evidence contracts remain
  unchanged
- Protected earlier tags remain unchanged
- The three pre-existing backup files remain untracked and untouched

---

## artifact-inventory-interface-2026-07-18-0836

**Date:** 2026-07-18 08:36

**Starting Recovery Implementation:** `c47dec5`

**Implementation Commit:** `9a94054`

**Purpose:** Turn deterministic canonical recovery records into a bounded,
owner-scoped historical backfill and a source-backed Artifact Inventory.

**Recovery and Query Outcomes:**
- One deterministic job per Version 1 case processes canonical `artifacts` in
  batches of 75 with a persisted cursor, four-minute lease, three-attempt
  limit, duplicate-active-job rejection, stale-worker rejection, and
  idempotent record replacement
- The callable inventory contract returns at most 50 records, defaults to 25,
  uses versioned opaque cursors, scans at most 500 records per page, and
  supports bounded metadata search, all required filters, and six sorts
- List results omit source bodies; preview and surrounding canonical source
  context are fetched lazily
- One direct listener observes only the deterministic recovery job document;
  inventory pages, summaries, previews, and sources use bounded reads
- No composite Firestore index was needed and no recovery path writes
  `scanResults`

**Inventory Experience:**
- `Archive` opens persisted recovery totals, category summaries, paged cards,
  metadata search, combinable filters, sorting, empty/error states, and
  truthful backend progress
- Preview exposes reconstructed content, canonical provenance, warnings,
  deterministic classification signals, exact duplicates, and revisions
- Unclassified material remains a first-class review surface
- Filters, search, page state, selection, preview state, and job state restore
  across refresh after the Version 1 case/project relationship is authoritative
- Production validation corrected stale-query overwrite, Firestore Timestamp
  display, and authentication/case restoration races

**Security and Cleanup:**
- Owners can read their recovery records, summary, and job status
- Canonical recovery records, summaries, jobs, and edit overlays remain
  backend-write-only/default-denied to clients
- Cross-user and cross-case access is denied; callable inputs are relationship
  validated and cannot select arbitrary owners or collection paths
- Source deletion, case-scoped Workspace Reset, and sibling-case preservation
  include recovery records, summaries, overlays, and jobs

**Real Archive Audit:**
- Read-only audit reproduced 500 canonical records and 73 recovered items:
  11 handoffs, 4 architecture notes, 5 documents, 1 plan, 2 prompts,
  14 code/configuration items, 3 exact duplicates, 0 revision groups, and
  36 valid unclassified review items
- Counts are unchanged from the pre-interface audit; the deterministic
  classifier made no provider calls and mutated no canonical source

**Production Validation:**
- A disposable non-admin user processed 63 controlled canonical records,
  exercised pagination, category/origin/revision/unclassified filters,
  metadata search, preview, canonical source inspection, exact duplicates,
  revisions, refresh restoration, and an idempotent rerun
- Workspace Reset removed the validation case and recovery state while its
  sibling case survived
- Archive layout passed at 1440px, 390px, and 320px without horizontal overflow
- Existing production workflows remain 2/2 passing

**Verification:**
- Backend tests: 769/769 passing across 40 suites
- Firestore emulator security tests: 37/37 passing
- Ingestion model tests: 10/10 passing
- Investigation model tests: 4/4 passing
- Artifact Inventory model tests: 4/4 passing
- Frontend JavaScript syntax: 32 files passing
- Frontend mirror verification: 39 files passing
- Firestore rules, Firestore indexes, and Storage rules compile successfully

**Deployment and Cleanup:**
- Project: `sherlock-xprize`
- Deployed Hosting, Firestore rules/indexes, and only Cloud Functions
  `processJobScan`, `queryRecoveryInventory`, `getRecoveryArtifact`,
  `runRecoveryBackfill`, and `cancelRecoveryBackfill`
- Storage rules/configuration and unrelated functions were not deployed
- Controlled users, cases, projects, recovery records, summaries, jobs, and
  temporary browser specifications were removed
- Anonymous sign-in was restored to disabled and recent anonymous identities
  are zero; no IAM mutation was performed
- Protected earlier tags remain unchanged
- The three pre-existing backup files remain untracked and untouched

---

## investigation-plan-drawer-2026-07-17-1756

**Date:** 2026-07-17 17:56

**Starting Baseline:** `f4771ef`

**Implementation Commit:** `837bf02`

**Tag:** `investigation-plan-drawer-2026-07-17-1756`

**Purpose:** Replace immediate chat-triggered execution with an explicit,
source-backed investigation-plan review and a persistent investigation
workspace for ordinary authenticated users.

**Lifecycle and Workspace Outcomes:**
- Chat creates an owner/case/project-scoped proposal in `ready_for_review`;
  execution begins only through the protected approval callable
- Plan title, question, scope, open questions, and exclusions are bounded and
  editable before approval; server-owned assignments and lifecycle fields
  cannot be forged
- Approval is transactionally claimed once, terminal transitions are guarded,
  and cancellation is limited to valid pre-execution states
- Existing Mycroft coordination, Lestrade, Wiggins, reconstruction, findings, evidence, decisions,
  telemetry, and synthesis records remain canonical rather than introducing a
  parallel investigation model
- A persistent desktop drawer and mobile bottom sheet expose plan review,
  specialist progress, source-linked findings, confidence, evidence quality,
  contradictions, unresolved questions, and the final brief
- Selected investigations restore from authoritative Firestore state after
  refresh; local storage retains only the selected investigation identifier
- Short canonical text artifacts participate in retrieval through extracted
  content and preview fallbacks
- Opposing source-backed temporal claims remain in structured contradictions
  even when model synthesis uses its deterministic fallback

**Security and Data Contracts:**
- Investigation documents and child collections remain owner-readable and
  backend-write-only
- Cross-user reads and client-forged plans, assignments, tasks, findings,
  decisions, synthesis, telemetry, and evidence are denied
- Canonical evidence references resolve to project artifacts; new ingestion
  does not write `scanResults`
- Drawer listeners are scoped to one selected investigation and use bounded
  assignment, finding, and evidence queries

**Production Validation:**
- A newly created non-admin user uploaded contradictory Phoenix evidence,
  reviewed and edited the proposed plan, approved it, and received three
  specialist findings plus a final brief
- The structured brief preserved the direct before/after contradiction and
  displayed canonical evidence navigation
- Duplicate approval was rejected
- Refresh restored the selected completed investigation and final brief
- The drawer passed at 320px as a full-width bottom sheet
- Canonical artifact count was positive and `scanResults` remained zero
- Workspace Reset completed and the disposable user was deleted
- Existing production browser workflows remain 2/2 passing

**Verification:**
- Backend tests: 725/725 passing across 37 suites
- Firestore emulator security tests: 35/35 passing
- Ingestion model tests: 10/10 passing
- Investigation workspace model tests: 4/4 passing
- Frontend JavaScript syntax: 30 files passing
- Frontend mirror verification: 36 files passing
- Storage rules compile successfully
- Anonymous sign-in restored to disabled

**Deployment and Cleanup:**
- Project: `sherlock-xprize`
- Deployed Hosting and only Cloud Functions `sherlockChat`,
  `updateInvestigationPlan`, `approveInvestigationPlan`, and
  `cancelInvestigationPlan`
- Firestore rules, indexes, Storage rules, Storage configuration, and unrelated
  functions were not deployed
- Controlled validation users, cases, projects, jobs, investigations, and
  Storage objects were removed
- Protected earlier tags remain unchanged
- The three pre-existing backup files remain untracked and untouched
