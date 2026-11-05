# Legacy Compatibility Observatory and Retirement Readiness

## Scope and Classification Key

This is an internal engineering report. It does not change evidence selection,
ingestion, deletion, Workspace Reset, identity relationships, permissions, or
Storage. `artifacts` remains canonical and `scanResults` remains readable only
for deterministic historical compatibility.

Every repository reference belongs to one of these classes:

- **A — Required indefinitely:** durable historical documentation or shape
  interpretation that is not itself a collection dependency.
- **B — Historical import only:** operator tooling or payload-shape support for
  old imports.
- **C — Temporary migration support:** active compatibility read, telemetry,
  cleanup, rule, validation, or test that remains until retirement gates pass.
- **D — Likely removable:** active presentation diagnostics whose only purpose
  is showing compatibility counts.
- **E — Dead code:** no confirmed occurrences.

## Definitive Reference Inventory

Line numbers are the observatory implementation baseline. Generated
`public/src/` files mirror their `src/` counterparts and are listed so the
inventory covers the deployed tree.

| File and lines | Subsystem / reason | Class | Required now | Retirement candidate |
|---|---|---:|---|---|
| `functions/artifactReader.js:55-132` | Artifact-first selection and aggregate compatibility telemetry | C | Yes | Yes, after every backend fallback caller is removed |
| `functions/chronosMapper.js:260` | Per-source Chronos and investigation-dispatch fallback | C | Yes | Yes |
| `functions/chronosSummaryGenerator.js:468` | Per-source summary fallback | C | Yes | Yes |
| `functions/ingestion/artifactSearch.js:63,141` | Ask Sherlock content and legacy-only search fallback | C | Yes | Yes |
| `src/dashboardSync.js:27,88-127,161,394,474,575,691,733-776,938,1692,1894,2280,2331-2332` | Internal client state, per-source fallback, preview plumbing, reset verification, and listener | C | Yes | Yes |
| `src/ui/chambers.js:4,7,194,217,293,298-299` | Historical preview fallback when canonical preview/payload is absent | C | Yes | Yes |
| `src/ui/chronos.js:115` | Normalizes the historical record shape | C | Yes | Yes |
| `src/ui.js:700` | Passes compatibility records into recovery-brief rendering | C | Yes | Yes |
| `src/chronosImportOverlay.js:184,194,215,221,224,267` | Import-count diagnostic for older/mixed deployments | D | Yes for older clients | Yes |
| `public/src/dashboardSync.js`, `public/src/ui/chambers.js`, `public/src/ui/chronos.js`, `public/src/ui.js`, `public/src/chronosImportOverlay.js` | Generated mirrors of the five frontend entries above | Same as source | Yes | Remove only through deterministic sync |
| `functions/index.js:952-1041` | Scoped source deletion preview and execution | C | Yes | Yes, after records and old clients retire |
| `functions/userDataManager.js:13,39,192` | Relationship-validated source/workspace cleanup | C | Yes | Yes, in a separately validated reset milestone |
| `functions/deleteSourceData.js:6,99-194` | Explicit operator source-cleanup tool | B | Yes for historical operations | Yes |
| `functions/scripts/nonAdminSmoke.mjs:274` | Confirms scoped reset cleanup | C | Yes | Yes with cleanup contract |
| `functions/migrateConversationContent.js:11,122,159-180` | Named operator-only historical repair | B | Only for that legacy procedure | Archive after retention decision |
| `functions/smithWorker.js:80,111-113,172` | Reads nested fields in older artifact shapes, not the collection | A | Yes for old artifact shapes | Only after shape census |
| `functions/scripts/compatibilityReport.mjs:46-158` | Read-only aggregate observatory and source classification | C | Yes | Last component removed |
| `firestore.rules:260` | Owner-read/backend-write historical access contract | C | Yes | Yes, only after clients and data retire |
| `functions/__tests__/artifactIsolation.test.js:236-239` | Prevents new production writes | C | Yes | Keep until retirement implementation |
| `functions/__tests__/artifactNativeChronos.test.js:82-129` | Artifact preference and mixed/legacy selection | C | Yes | Replace intentionally at retirement |
| `functions/__tests__/artifactSearchPayload.test.js:3-112` | Search fallback and external payload compatibility | C | Yes | Replace intentionally |
| `functions/__tests__/artifactPayload.test.js:50-109` | Historical external payload path contract | B | Yes while payloads exist | After payload retention decision |
| `functions/__tests__/compatibilityObservatory.test.js:62` | Privacy, counters, classification, and retirement gates | C | Yes | Keep through retirement |
| `functions/__tests__/firestoreRules.test.js:315` | Owner/cross-user/client-write security contract | C | Yes | Remove with rule |
| `functions/__tests__/identityRelationships.test.js:128` | Proves Version 1 cannot use historical relationship fallback | C | Yes | Keep as relationship regression test |
| `../../docs/architecture/ARCHITECTURE.md`, `../../docs/architecture/ARCHITECTURAL_CONTRACT.md`, `../../docs/architecture/DATA_MODEL.md`, `../../docs/operations/SECURITY_ACCESS.md`, `../../docs/architecture/IDENTITY_RELATIONSHIPS.md`, `../../docs/development/IDENTITY_USAGE_INVENTORY.md`, `./SCANRESULTS_MIGRATION.md` | Current architecture, access, identity, and retirement contracts | A | Yes | Update, do not erase history |
| `../../docs/development/MILESTONES.md` | Immutable historical release evidence | A | Yes | No |
| `../handoffs/HANDFOFF.md`, `../handoffs/HANDOFF_FOR_OTHER_THREADS.md` | Operational compatibility description | A | Yes | Update when retirement occurs |

No Class E dead code was proven. Collection cleanup references are active and
must not be mistaken for evidence reads.

## Telemetry Contract

The observatory stores only counters and operational labels at:

```text
users/{uid}/projects/{projectId}/state/scanResultsCompatibility
users/{uid}/projects/{projectId}/state/scanResultsCompatibility/subsystems/{subsystem}
```

Counters cover total read decisions, canonical artifact records read, artifact
misses, successful fallbacks, failed compatibility lookups, historical hits,
and Version 1 hits. Labels are limited to sanitized subsystem and relationship
mode. Recent source identifiers are SHA-256 prefixes. Evidence text, raw
documents, filenames, tokens, and raw user IDs are prohibited.

Run the read-only report with:

```powershell
npm --prefix functions run report:compatibility
```

Initialize a missing zero-counter observation window once, for projects that
already contain compatibility records, with:

```powershell
npm --prefix functions run report:compatibility:init
```

Initialization writes only zero counters and timestamps. It neither reads nor
changes evidence payloads, and ordinary reports remain read-only.

The report contains aggregate telemetry, subsystem totals, privacy assertions,
hashed source scopes, source classifications, observation-window age, and
machine-evaluated retirement gates. It is not exposed to the frontend.

## Production Snapshot at Observatory Start

On 2026-07-17 the report observed:

| Measure | Value |
|---|---:|
| Canonical artifacts | 902 |
| `scanResults` records | 1 |
| Version 1 compatibility records | 0 |
| Historical compatibility records | 1 |
| Scan-only sources | 0 |
| Mixed sources with canonical artifacts | 1 |
| Retained telemetry documents | 0 |
| Existing observation window | 0 days |

The one record has canonical artifacts and a recoverable compatibility payload,
but its historical case mapping is ambiguous. It is classified **ambiguous**:
it is technically reconstructable but cannot be assigned or removed safely
without an operator-approved identity/retention decision.

## Reconstruction Matrix

| Dependency/state | Regeneration source | Cost | Risk | Deterministic | Production-safe now |
|---|---|---|---|---|---|
| Version 1 scan-only source | Original scoped Storage object plus source metadata | Medium | Reprocessing drift and provider/parser changes | Only with pinned extractor version | No; none currently observed |
| Historical scan-only payload with intact source object | Historical Storage object and extraction metadata | Medium | Ambiguous case mapping | Conditional | No |
| Mixed source with canonical artifacts | Existing artifact set | Low for evidence access; no rebuild needed | Identity ambiguity if deleting legacy record | Yes for read equivalence | Read-safe, deletion not safe |
| Externalized legacy payload | Referenced project-scoped Storage payload | Low | Missing object or checksum mismatch | Yes if object intact | Diagnostic read only |
| Corrupted scan without payload/artifact | None unless original source survives | High/unknown | Irrecoverable evidence | No | No |
| Chronos buckets/sessions/summaries | Canonical artifacts | Medium | Temporal differences if algorithms change | Yes with pinned version | Yes after validation |
| Historical investigation evidence | Investigation snapshots plus canonical artifacts | Medium | Snapshot provenance divergence | Conditional | Not during this milestone |
| Frontend compatibility projection | Canonical artifacts after historical clients retire | Low | Older client behavior | Yes | Not yet |

No reconstruction or backfill is authorized by this report.

## Objective Retirement Gates

Retirement is permitted only when every box is independently evidenced:

- [ ] At least 90 consecutive production days of observatory data.
- [ ] Zero Version 1 compatibility hits throughout that window.
- [ ] Zero successful compatibility fallbacks throughout the agreed quiet
      window.
- [ ] Every compatibility record has a reviewed classification.
- [ ] No ambiguous, corrupted, or permanently historical record lacks an
      approved retention disposition.
- [ ] No backend or frontend subsystem actively depends on fallback.
- [ ] Supported deployed clients no longer listen to the collection.
- [ ] Source deletion and Workspace Reset no longer require compatibility
      cleanup, with isolation and retry tests passing.
- [ ] Recovery/reconstruction tooling is validated against immutable fixtures.
- [ ] Firestore-rule removal has a separate security review.
- [ ] Production deletion/backfill has a separately reviewed plan and rollback
      boundary.
- [ ] Administrator approval is recorded.

The report evaluator deliberately fails closed. At observatory start,
retirement is **not ready** because the observation window has not elapsed, one
ambiguous historical record remains, recovery tooling is not approved, and
administrator approval is absent.
