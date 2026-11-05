# Artifact Recovery Inventory and Canonical Recovery Model

## Scope

This contract introduces a rebuildable inventory of valuable material detected
inside canonical project artifacts. It does not replace, rewrite, or delete
`users/{uid}/projects/{projectId}/artifacts`.

## Recoverable Artifact

A recoverable artifact is a bounded document-like span within canonical
evidence, or a canonical document/code artifact considered as one span. Version
1 recognizes:

- `document`
- `handoff`
- `architecture_note`
- `milestone_report`
- `plan`
- `application`
- `prompt`
- `decision`
- `code_or_configuration`
- `unclassified`

Conversation material must contain deterministic document structure or enough
substantive text. Ordinary conversational turns are not inventory items.

## Firestore Paths

```text
users/{uid}/projects/{projectId}/artifacts/{artifactId}
  canonical evidence, unchanged

users/{uid}/projects/{projectId}/recoveryArtifacts/{recoveryId}
  backend-derived, rebuildable recovery projection

users/{uid}/projects/{projectId}/recoveryArtifactEdits/{recoveryId}
  optional owner-authored title/category/preferred-version overlay

users/{uid}/projects/{projectId}/state/artifactRecoveryInventory
  bounded aggregate counts and processing status
```

`recoveryId` is deterministic from the canonical artifact ID, message range,
and content hash. Reprocessing recreates derived records with the same ID when
the same span survives. User edits are stored separately and therefore survive
derived-record replacement.

## Provenance

Every recovery record carries:

- `sourceId`
- `sourceArtifactId`
- `canonicalPath`
- source conversation ID and title when applicable
- zero-based inclusive `sourceMessageRange`
- content and normalized-comparison hashes
- bounded source preview
- estimated creation time from the canonical artifact
- deterministic classification method, confidence, and signals

The source preview is a projection for discovery. The canonical artifact or its
externalized payload remains the evidence authority.

## Fragment Grouping

Conversation text is split at preserved role boundaries. A fragment begins only
when a message has document-like structure. Adjacent document-like messages are
joined when continuation or open-code-fence signals show that the document
crosses a message boundary. Uncertain boundaries stay separate; version 1 never
silently joins distant messages.

## Origin

Version 1 deterministically records `user_created`, `assistant_generated`,
`copied_source`, `mixed`, or `unknown`. Role is authoritative; copied-source
language is only a confidence signal. This is not an authorship or ownership
claim.

## Duplicates and Revisions

- Exact duplicates share the normalized comparison hash. Earlier records remain
  present and one record points to the first deterministic representative.
- Revisions share a stable group when type/title match or bounded token
  similarity is at least 0.72.
- Revision order uses estimated creation date and deterministic recovery ID.
- No version is deleted and no preferred version is inferred.

## Deterministic and Model-Assisted Fields

Deterministic fields include identity, hashes, provenance, message range,
category signals, origin role, duplicate links, revision membership, counts,
and bounds. `classification.modelAssisted` is `false` in version 1.

A later model pass may propose category, title, project label, or uncertain
boundaries. It must record its model/version and confidence, must not alter
canonical provenance or hashes, and must not overwrite owner edits.

## Owner Editing Contract

Ordinary users may eventually edit only a separate overlay containing:

- display title
- one allowed recovery category
- selected/preferred version
- optional project label

They may not edit canonical paths, source IDs, message ranges, hashes,
classification audit fields, origin, or recovery counts. The first milestone
keeps the overlay path denied until its interface and strict validator ship
together.

## Bounds and Reprocessing

- At most 2,000 recovery items are emitted per source.
- Firestore writes use batches below the 500-operation limit.
- Previews are capped at 4,000 characters.
- Classification signals are capped at 10.
- Reprocessing replaces only derived records for that source.
- Workspace Reset and source deletion remove recovery projections; canonical
  deletion rules remain authoritative.
