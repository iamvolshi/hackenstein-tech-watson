# SHERLOCK Archive Reconstruction and Export

Payment and one-export entitlement behavior is defined in
[`PAYMENT_ENTITLEMENTS.md`](../development/PAYMENT_ENTITLEMENTS.md). Production full-case
archive creation now requires one available `recovery_export` entitlement.

Runtime states and every displayed Archive metric are assigned in
[`ARCHIVE_RUNTIME_OWNERSHIP.md`](./ARCHIVE_RUNTIME_OWNERSHIP.md).

## Authority and reconstruction

Canonical `artifacts` remain evidence. `recoveryArtifacts` identify the
recoverable source span, and `recoveryArtifactEdits` may change presentation
only. `artifactReconstruction.js` applies the overlay, resolves the canonical
payload, extracts the recorded message range, and returns one derived
reconstruction. Artifact Preview and ZIP export both call this pipeline.

Markdown is retained as text, including headings, lists, tables, block quotes,
links, horizontal rules, whitespace, fenced code, and language hints.
Conversation speaker labels and a bounded leading delivery wrapper are removed.

Native canonical file artifacts export as their original binary bytes and retain
their detected extension and MIME type. This includes PDFs, Office documents,
images, audio, video, archives, and source files recovered from an uploaded
archive entry or direct source object. Conversation-derived documents continue
exporting as reconstructed Markdown.

Each manifest item records `exportMode` as either `original_binary` or
`reconstructed_text`, together with the original filename, MIME type, canonical
artifact ID, and checksum.
No missing text is generated. Fragment, confidence, duplicate, and source
warnings remain metadata and are not inserted into the reconstructed document.

## Export contract

The protected `runArtifactArchiveExport` callable accepts selected, filtered,
or all mode. Selected mode accepts 1–500 valid recovery IDs. Filtered mode
reuses the inventory query filter contract.

The deterministic job is:

```text
users/{uid}/projects/{projectId}/recoveryJobs/artifactArchiveExport
```

It processes 50 records per invocation. Cursor/selection index, collision
counters, counts, lease, attempt, stage, and terminal state persist after each
batch. One live four-minute lease is permitted and attempts are capped at
three. Resuming does not reconstruct completed items.

Reconstructed bodies are written to private temporary Storage objects, not
Firestore. Final packaging streams those objects into the ZIP instead of
holding the complete archive in memory.

## Archive layout

```text
SHERLOCK-Archive/
  archive-index.md
  manifest.json
  source-map.csv
  ARCHEngine/
  SHERLOCK/
  CONTROL-TOWER/
  HELIARK/
  Applications/
  Handoffs/
  Milestones/
  Prompts/
  Documents/
  Code/
  Unsorted/
```

Recognized project labels take precedence. Other records use category folders;
unknown records use `Unsorted`. Filenames use `YYYY-MM-DD_Title.md` when a date
exists. Unsafe path characters are removed and collisions receive ` (2)`,
` (3)`, and so on.

`archive-index.md` contains totals, warnings, directories, and linked artifacts.
`manifest.json` contains versions, generation time, counts, checksums,
relationships, and provenance but no bodies. `source-map.csv` maps filenames to
recovery ID, canonical artifact ID, conversation, message range, project,
category, and confidence.

## Lifecycle, security, and cleanup

Statuses are `queued`, `running`, `complete`, `complete_with_warnings`,
`failed`, `timed_out`, and `cancelled`. UI stages are `preparing_archive`,
`reconstructing_documents`, `generating_metadata`, `packaging_archive`, and
`archive_complete`.

Every export/download validates authentication and the Version 1 relationship.
Clients cannot write export jobs or output. Download requires terminal success
and returns an unguessable object-token URL only to the relationship-validated
owner. The token requires no runtime IAM signing permission.

Temporary exports and their object tokens expire after 24 hours. Deleting the
object revokes token access. Bounded daily cleanup handles at most
100 expired jobs. Replacement export, source deletion, and Workspace Reset
remove temporary output. Workspace Reset remains case-scoped.

## Performance and limitations

- 50 reconstructions per invocation; full-case exports have no artifact ceiling.
- One recovery, optional overlay, canonical artifact, and optional external
  payload read per item.
- One temporary Storage write per item and one streamed ZIP write.
- Two direct inventory listeners: recovery job and export job.
- Metadata records are held during final manifest generation; full bodies are streamed.
- A persisted document-ID cursor and scheduled worker continue queued batches
  independently of browser state.
- No model provider calls occur.
- Routing depends on present project labels.
- Ambiguous prose is preserved rather than guessed.
