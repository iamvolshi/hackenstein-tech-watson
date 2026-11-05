# SHERLOCK Security and Access Contract

Recovery Export purchases follow the server-only contract in
[`PAYMENT_ENTITLEMENTS.md`](../development/PAYMENT_ENTITLEMENTS.md): owners may read their own
entitlement status, while Checkout metadata, webhook events, reservation,
consumption, refund, revocation, and all entitlement writes remain trusted
backend operations.

The ingestion overlay reads owner-scoped project data and owner/project-constrained global jobs. `sourceSignals` remains client read-only. Chronos retry is a protected callable which revalidates the owner, case/project, source, current terminal state, and attempt cap.

Investigation records and all investigation subcollections are owner-readable and
client read-only. Plan edits, approval, and cancellation use protected callables that
revalidate the authenticated owner and immutable Version 1 case/project relationship.
Only bounded review fields are editable. Specialist findings, assignments, evidence
references, provenance, and terminal states remain backend-owned.

This document records the Firestore ownership model validated by the
non-admin security milestone. Firebase Admin SDK writes bypass Security Rules;
all browser SDK operations remain subject to `firestore.rules`.

## Authority

- An ordinary user owns only paths rooted at `users/{theirUid}` and top-level
  `jobs` whose immutable `uid` equals their authenticated UID.
- Investigation ownership is stored on
  `investigations/{investigationId}.userId`.
- Administrator access uses the `admin == true` custom claim. During migration,
  the configured administrator email is accepted only when
  `email_verified == true`.
- No client-writable Firestore field grants administrator authority.

## Active Client Operations

| Path | Client operation | Contract | Classification |
|---|---|---|---|
| `users/{uid}` | read, create, heartbeat update | Owner only; strict profile schema; `uid` immutable; tier/reset fields backend-managed | Canonical identity |
| `users/{uid}/cases/{caseId}` | read, atomic create, update | Owner only; version 1 requires immutable `projectId == caseId`; direct client delete denied | Canonical user-facing case |
| `users/{uid}/projects/{projectId}` | read, atomic create | Owner only; created with its same-ID case and immutable thereafter | Canonical relationship anchor |
| `users/{uid}/projects/{projectId}/sources/{sourceId}` | read, create | Owner only; parent must exist and source `caseId` must match; Storage path remains owner/project/source scoped | Canonical intake |
| `jobs/{jobId}` | owner/project-filtered read, create | Caller owns the existing project and source; only a pristine `queued` request may be created | Internal processing request |
| `users/{uid}/projects/{projectId}/artifacts/{id}` | read/listen | Owner read; backend write | Canonical recovered evidence |
| `.../recoveryArtifacts/{id}` | read/query | Owner read; backend write | Derived inventory with bounded preview and canonical provenance |
| `.../recoveryArtifactEdits/{id}` | none in version 1 | Default deny | Reserved until a strict owner-edit validator and interface ship together |
| `.../recoveryJobs/{id}` | read/listen | Owner read; backend write | Checkpointed recovery/export status and body-free temporary export item metadata; no evidence content |
| `.../scanResults/{id}` | read/listen | Owner read; backend write | Non-authoritative historical fallback; an artifact for the same source always wins |
| `.../timelineEvents/{id}` | read/listen | Owner read; backend write | Derived chronology |
| `.../chronology_buckets/{id}` | read/listen | Owner read; backend write | Derived chronology |
| `.../candidateSessions/{id}` | read/listen | Owner read; backend write | Derived chronology |
| `.../state/{id}` | read/listen | Owner read; backend write | Internal/derived project state; active brief is `state/recoveryBrief`; compatibility observatory is backend-written and aggregate-only |
| `.../chronosJobs/{id}` | read | Owner read; backend write | Internal Chronos lifecycle |
| `.../temporalSummaries/{id}` | read | Owner read; backend write | Derived Chronos summary |
| `.../sourceSignals/{id}` | read | Owner read; backend write | Derived source metadata |
| `.../agentTelemetry/{id}` | read/listen | Owner read; backend write | Derived terminal telemetry |
| `.../agentLogs/{id}` | read | Owner read; backend write | Rule-reserved compatibility path; no production persistence |
| `.../recoveryBrief/{id}` | read | Owner read; backend write | Rule-reserved compatibility path; no production persistence |
| `investigations/{id}` | read | Owner determined by parent `userId`; backend write | Canonical investigation |
| `investigations/{id}/{collection}/{id}` | read | Parent investigation owner only; backend write | Internal tasks, plans, evidence, findings, decisions, telemetry, synthesis |

The complete persisted inventory, including creators, consumers, rebuild
boundaries, and legacy retirement conditions, is maintained in
`../architecture/DATA_MODEL.md`. The compatibility privacy contract and retirement gates are in
`../../archive/migrations/SCANRESULTS_RETIREMENT_READINESS.md`. Relationship authority and historical
compatibility are defined in `../architecture/IDENTITY_RELATIONSHIPS.md`.

The frontend also calls authenticated Cloud Functions for recovery, agent
execution, Ask Sherlock, source deletion, and workspace reset. Functions that
accept an investigation identifier must verify the caller owns that
investigation. Existing investigations cannot be reassigned by supplying a new
user or project identifier.

Workspace Reset derives the selected case from the authenticated user's case
document, validates the requested project against it, and passes one
prevalidated context through all deletion stages. Version 1 requires
`projectId == caseId`. The only legacy mode is an unambiguous case without
relationship fields using `project_sherlock_live`. A mismatch, missing case,
wrong owner, malformed relationship, or sibling-case child record produces
zero evidence deletion.

## Client Schemas

### User profile

Required client-created fields are `uid`, `displayName`, `email`, and
`lastSeenAt`. Only `displayName`, `email`, and `lastSeenAt` may change from the
client. `tier` and `workspaceReset` are backend-managed when present.

### Case

Required version 1 fields are `name`, `createdAt`, `updatedAt`, `owner`,
`status`, `projectId`, and `schemaVersion`. `owner`, `createdAt`, `projectId`,
and `schemaVersion` are immutable. Status is `active` or `archived`.

### Project relationship

Required fields are `ownerId`, `caseId`, `projectId`, `createdAt`, `updatedAt`,
`status`, and `schemaVersion`. The document ID, `caseId`, and `projectId` must
match. Creation succeeds only in the atomic case/project batch.

### Source intake

Required fields are `fileName`, `storagePath`, `mimeType`, `uploadedAt`,
`fileLastModified`, and `caseId`. The Storage path must remain scoped to the
authenticated user, project, and source. Processing state is backend-owned.

### Queued job

The browser may create only a `queued` job at zero progress with null error,
start, and completion fields. Ownership, project/source identifiers, file
metadata, timestamps, allowed keys, and a 1 GiB upload-size ceiling are
validated. All later job transitions are backend-only.

## Rules Testing

Prerequisites are Node.js 20 or later and Java 21 or later.

```powershell
$env:JAVA_HOME = "<path-to-jdk-21>"
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
npx -y firebase-tools@latest emulators:exec --only firestore --project sherlock-rules-test "npm.cmd --prefix functions run test:rules"
```

The suite covers unauthenticated denial, owner/non-owner boundaries, admin
claims, verified-email fallback, schema pollution, type and size validation,
ownership immutability, backend-only fields, job lifecycle, all frontend-read
project collections, owned investigation synthesis, atomic relationship
creation, missing parents, invalid pairings, orphan jobs, and legacy cases.

## Relationship Rules Red-Team Audit

The relationship rules were challenged for standalone parent creation,
cross-user creation/read, case/project mismatch, relationship reassignment,
wrong-case source creation, path traversal, orphan job creation, schema
pollution, type/size abuse, privilege escalation, and legacy-to-v1 field
injection. All tested attacks were denied. Owner reads of historical orphaned
descendants remain intentional compatibility behavior; new writes require the
version 1 parent.

## Non-Admin Smoke Procedure

Use an account with no `admin` claim and an email other than the configured
administrator:

1. Sign in through the hosted frontend.
2. Confirm the profile heartbeat succeeds.
3. Create a case.
4. Upload a source and wait for the queued job to complete.
5. Open Mission Control and confirm source, artifact, timeline, Chronos,
   terminal, and recovery state listeners have no permission errors.
6. Open Pocket Watch and inspect recovered evidence.
7. Run Ask Sherlock and confirm owned synthesis is readable.
8. Delete the source through the callable workflow.
9. Reset the workspace and confirm all project collections are empty.

The automated production smoke uses a temporary anonymous Firebase user to
exercise the same browser SDK reads and writes, then deletes that user and its
data. Anonymous sign-in is disabled again after the smoke because the product
UI supports Google sign-in only.

## Safe Deployment

Deploy only changed services:

```powershell
npx -y firebase-tools@latest deploy --only firestore:rules,functions --project sherlock-xprize
```

Add Hosting only when frontend files change. Add indexes only when
`firestore.indexes.json` changes.
