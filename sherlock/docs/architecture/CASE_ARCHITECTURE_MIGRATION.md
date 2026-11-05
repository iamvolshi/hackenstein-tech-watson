# Case Architecture Migration

## Permanent domain boundary

`Case` is the owner-scoped investigation container. `Project` is a discovered
entity reconstructed from evidence inside a Case. Their identifiers are
permanently independent.

```text
users/{userId}/cases/{caseId}
├── sources
├── artifacts
├── reconstructedProjects
├── narrativeEvents
├── projectArcs
├── timelineEvents
├── investigations
└── exports
```

Canonical Storage objects use:

```text
users/{userId}/cases/{caseId}/
├── source/
├── evidence/
├── indexes/
├── investigations/
└── exports/
```

## Compatibility states

| Schema | Operational root | Meaning |
|---|---|---|
| 0 | `projects/project_sherlock_live` | Explicit historical fallback |
| 1 | `projects/{projectId}` | Transitional same-ID Case/Project pair |
| 2 | `cases/{caseId}` | Canonical Case container; no root `projectId` |

Schema 2 Case documents contain `caseId` and must not contain `projectId`.
Discovered projects retain their own `projectId` values under
`reconstructedProjects`.

## Cutover gates

1. Inventory every legacy Firestore and Storage descendant.
2. Copy into the Case hierarchy without deleting the source.
3. Rebuild indexes, Chronograph, and reconstruction-derived records.
4. Validate document counts, object counts, investigations, exports, and
   compatibility aliases.
5. Mark the Case `migration.status = validated` using an Admin SDK migration.
6. Switch new writes and reads to the Case root.
7. Exercise backend-owned recursive Case deletion.
8. Remove legacy compatibility only after production validation.

No browser code performs recursive deletion. No migration removes a legacy
Project tree before its corresponding Case has passed validation.

## Current implementation state

The schema-v2 identity contract, Case descendant security boundary, canonical
Storage rule boundary, and Chronograph presentation terminology are available
locally. The existing schema-v1 runtime remains active until Firestore and
Storage migration tooling, worker routing, lifecycle deletion, and validation
gates are complete. This prevents partial cutover from stranding active data.
