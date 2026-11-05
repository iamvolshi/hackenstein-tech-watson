# SHERLOCK — Complete Project Handoff

## Manifesto & Vision

**SHERLOCK** is an AI-native workspace forensics tool built for the **XPRIZE competition**. Its purpose: take messy, fragmented digital evidence — AI chat exports, notes, PDFs, images, raw file archives — and reconstruct a verifiable **chronology** of human work.

### Core Beliefs

1. **Truth lives in timestamps.** Every file carries temporal fingerprints — creation dates, modification times, EXIF data, ingestion logs. SHERLOCK ranks these by authority (L1 = original, L2 = source-level, L3 = ingestion-based) so judges can trust what they see.

2. **Reconstruction must be auditable.** Three AI agents watch every decision:
   - **Smith** (orange) — the skeptic. Validates confidence scores, flags weak authority.
   - **42** (gold) — the philosopher. Identifies work patterns, active periods, quality distributions.
   - **Watson** (cyan) — the detective. Synthesizes sessions, artifacts, and event counts into a coherent story.

3. **Zero black boxes.** Every claim the system makes about a timeline or session is backed by transparent metadata — which field the timestamp came from, what authority level it holds, and how confidence is computed.

4. **Privacy by isolation.** All data is scoped to `users/{uid}/projects/{projectId}/`. No cross-user leakage. File storage follows the same boundary.

5. **Judges should arrive already convinced.** The Mission Control Terminal is not a nice-to-have — it is the primary deliverable for XPRIZE review. It must persist, survive re-renders, and show agent reasoning even when no user is logged in.

---

## Architecture

### Frontend (Vanilla JS, no build step)

```
D:\Sherlock\
├── public/               # Firebase Hosting root
│   ├── index.html        # Shell, welcome modal, inline fallback script
│   ├── styles.css        # Full app CSS (1919 lines)
│   ├── images/           # Logo, favicon
│   └── src/              # Mirrored JS modules (deployed copies)
├── src/                  # Source of truth (mirror → public/src/)
│   ├── app.js            # Module init order: dashboardSync → nav → auth → dropzone
│   ├── auth.js           # Firebase Auth, onAuthStateChanged, tier resolution
│   ├── config.js         # appConfig (projectId, privacy key), tierConfig
│   ├── firebaseClient.js # Firebase app init, db, auth, storage, functions exports
│   ├── firebaseConfig.js # Deploy-safe Firebase config (committed)
│   ├── navigation.js     # Pane switching via nav-link clicks
│   ├── tiers.js          # resolveTier(): admin email check → profile tier → free
│   ├── ui.js             # All HTML builders: terminal, thought entries, upload progress,
│   │                     #   dashboard header, recovery brief, chronos artifacts, cards
│   ├── uploader.js       # File → Storage → sources doc → jobs doc flow
│   └── dashboardSync.js  # State machine + Firestore listeners + all render functions
```

### Backend (Firebase Cloud Functions)

```
D:\Sherlock\functions\
├── index.js              # Function router: processJobScan, onSourceTextExtracted,
│                         #   scheduledRecovery (every 10min), triggerRecovery (callable)
├── worker.js             # Main ingestion worker: download from Storage, extract text,
│                         #   write canonical artifacts + timelineEvents, handle archives (zip)
├── chronosMapper.js      # Chronology mapper: watches extracted sources, reads artifacts first
│                         #   buckets (year/month/week/day/hour), generates candidateSessions
│                         #   and recoveryBrief with confidence scoring
├── resiliencyWorker.js   # Queue recovery: finds stuck/queued jobs and re-processes them
└── package.json
```

### Firebase Services
- **Auth**: Google sign-in, `onAuthStateChanged` drive session lifecycle
- **Firestore**: `users/{uid}/projects/{projectId}/{collections}` — sources, canonical artifacts, historical scanResults compatibility, timelineEvents, chronologyBuckets, candidateSessions, state/recoveryBrief
- **Storage**: `users/{uid}/projects/{projectId}/files/{fileId}` — uploaded file payloads
- **Functions**: v2 Cloud Functions (Firestore triggers + scheduled + callable)
- **Hosting**: Static hosting from `public/`, rewrites all routes to `index.html`

---

## Data Flow

```
User drops file
  → uploader.js: upload to Storage, write sources doc, write jobs doc (status: "queued")
  → worker.js (processJobScan trigger): download file, extract text/metadata
    → write canonical artifacts (per-source or archive child evidence)
    → write timelineEvents (extracted events with chronos timestamp info)
  → chronosMapper.js (onSourceTextExtracted trigger):
    → group canonical artifacts plus legacy-only source fallback into chronology buckets (year → month → week → day → hour)
    → cluster artifacts into candidateSessions (45min gap threshold)
    → write recoveryBrief with confidenceScore, activeWorkPeriods, qualityLabel
  → dashboardSync.js listeners fire:
    → deriveAgentThoughts() generates Smith/42/Watson commentary
    → renderAgentTerminal() appends thoughts to Mission Control UI
```

### Timestamp Authority Levels
| Level | Source | Example Fields |
|-------|--------|----------------|
| L1 | Original/embedded | `lastModified`, `createdAt`, `modifiedAt`, EXIF `DateTimeOriginal` |
| L2 | Source-level | `sourceCreatedAt`, `sourceModifiedAt` (derived from conversation create_time) |
| L3 | Ingestion | `ingestedAt` (when SHERLOCK processed the file) |

---

## Key Files Reference

| File | What it does |
|------|-------------|
| `src/dashboardSync.js` | Central state machine. All Firestore listeners, `deriveAgentThoughts()`, `renderAgentTerminal()`, `renderDashboard()`, `renderAll()`, `tearDown()`, `setSession()/detach()` |
| `src/ui.js` | Pure rendering functions: `buildAgentTerminal()`, `buildAgentThoughtEntry()`, `renderStatusTicker()`, `renderDashboardHeader()`, upload progress UI, chronos artifact cards, recovery brief |
| `public/styles.css` | Full app CSS. Terminal styles at lines 1726-1919, recon-summary at 617, chronos-quality badges at 1284 |
| `src/app.js` | Module initialization order. Creates `dashboardSync` instance, wires auth, nav, dropzone, console controls |
| `src/auth.js` | Auth lifecycle. `onAuthStateChanged` → `setSession()` / `detach()` on dashboardSync |
| `functions/worker.js` | Main ingestion worker. Downloads from Storage, extracts text, writes canonical artifacts + timelineEvents |
| `functions/chronosMapper.js` | Chronology reconstruction. Builds buckets, candidateSessions, recoveryBrief |
| `functions/resiliencyWorker.js` | Queue recovery for stuck jobs |
| `public/index.html` | Hosting shell. Welcome modal, nav sidebar, all view panes (dashboard/vaults/chronos/config), inline fallback script for modal |

---

## Current State

### What Works
- File upload → Storage → sources doc → jobs doc (queued)
- Worker triggers, processes files, writes canonical artifacts + timelineEvents
- Chronos mapper rebuilds chronology buckets + candidateSessions + recoveryBrief
- All Firestore listeners populate dashboards/vaults/timeline/chronos/config in real time
- Mission Control Terminal renders inside `#dashboard-live-status` between file pipeline and console feed
- Terminal survives Firestore re-renders (uses `ticker.innerHTML` not `host.innerHTML`)
- Terminal reappears correctly after login (fix deployed)

### Recent Fix (July 8)
- **Bug**: Terminal disappeared after logout/login due to `_agentThoughtCount` reset in `tearDown()` causing thought ID collisions with stale DOM entries
- **Fix**: Removed counter reset, added terminal DOM cleanup on teardown, added debug console logs
- **Deployed**: `https://sherlock-xprize.web.app`

### Known Issues
- Debug `console.log("DEBUG: ...")` lines in `renderAgentTerminal()` and `ensureDashboardHost()` — need removal once stable
- Welcome modal `z-50` covers dashboard initially; user must click "Begin Investigation" to dismiss (intended behavior)
- Thought entries regenerate from `recoveryBrief`/`candidateSessions` each time listeners fire — not persisted to Firestore

### Deployment
```bash
firebase deploy --only hosting          # Frontend only
firebase deploy --only hosting,functions # Frontend + backend
firebase deploy                          # Everything
```

---

## Dev Workflow

### Mirroring (no build step)
```bash
Copy-Item D:\Sherlock\src\*.js -Destination D:\Sherlock\public\src\ -Force
```
The `src/` directory is source of truth. `public/src/` is the deployed mirror. Keep them in sync.

### File Map
- Source of truth: `D:\Sherlock\src\`
- Hosting deploy root: `D:\Sherlock\public\`
- Functions: `D:\Sherlock\functions\`
- Firebase config: `firebase.json`, `firestore.rules`, `storage.rules`, `firestore.indexes.json`

### Testing
- Open browser console (F12) to see `DEBUG:` logs
- `console.log("renderAgentTerminal called")` shows terminal lifecycle
- `console.log("ensureDashboardHost created NEW host")` should appear only once per page load

---

## Next Moves

### Short Term
1. Remove 3 `console.log("DEBUG: ...")` lines from `dashboardSync.js` once terminal fix is confirmed stable
2. Consider persisting agent thought entries to Firestore so they survive across sessions (currently regenerated from recoveryBrief data)
3. Verify worker + chronos mapper are actually running in production (check Firebase Functions logs)

### Medium Term
4. Tighten the **"browse local vaults"** link behavior — currently only drag-and-drop triggers upload
5. Add real file input click handling to the "browse" text in the dropzone
6. Move dynamic Tailwind class construction to static CSS mappings (see `../repairs/SHERLOCK_REPAIR_NOTES.md`)
7. Promote tier/access control to Firebase custom claims or backend enforcement (client-side tier is display-only)

### Long Term
8. Separate the agent architecture: what runs client-side vs worker vs dedicated backend automation
9. Build the XPRIZE judge view — frozen, signed, auditable reconstruction output
10. Add end-to-end test flow: upload → worker → chronos → terminal verification

---

## Key Contacts & Credentials
- **Admin email**: `archepersona@gmail.com` (resolves to ADMIN tier)
- **Firebase project**: `sherlock-xprize`
- **Hosting URL**: `https://sherlock-xprize.web.app`
- **Firebase console**: `https://console.firebase.google.com/project/sherlock-xprize/overview`

---

## Philosophy Reminder

> "The terminal is not a feature. It is the proof."
>
> Every thought from Smith, 42, and Watson is a breadcrumb that says: *this is how we know what we know*. XPRIZE judges need to see the reasoning, not just the result. If the terminal breaks, the audit trail breaks. Protect it.
