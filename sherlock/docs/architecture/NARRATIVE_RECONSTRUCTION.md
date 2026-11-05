# Narrative Reconstruction Engine

The Narrative Reconstruction Engine runs from the canonical artifact set during a Chronos build. It does not replace artifacts, recovery records, or Chronos chronology. It adds evidence-linked records that explain what the recovered work represents.

## Derived records

| Collection | Purpose |
|---|---|
| `transcripts` | Normalized conversations with participants, timestamps, attachments, evidence IDs, and source references. |
| `reconstructedProjects` | Deterministic project identities, aliases, conversation membership, and supported date bounds. |
| `narrativeEvents` | Typed events such as starts, decisions, implementations, breakthroughs, setbacks, blockers, recoveries, releases, and completions. |
| `projectArcs` | Per-project narrative, turning points, current direction, event IDs, and evidence IDs. |
| `state/narrativeJourney` | Cross-project overview and traceability roots. |

Narrative events are also projected into `timelineEvents`, allowing Pocket Watch to show the project, event type, evidence state, date, and a direct path to supporting evidence.

## Evidence states

- `confirmed`: direct evidence and an authoritative source or export timestamp support the event.
- `inferred`: evidence strongly indicates the event, but at least one important detail is derived.
- `unresolved`: the available evidence is insufficient to establish the event or its date.

An inferred or unresolved event must never be presented as confirmed. Every event stores supporting evidence, conversation, transcript, artifact, and source identifiers.

## Determinism and compatibility

Transcript, project, and event identifiers are checksum-derived and stable for the same canonical evidence. Historical artifact ownership and source provenance are not rewritten. Rebuilding the narrative collections from unchanged evidence produces the same identities and relationships.

## Current production boundary

The deterministic reconstruction layer is implemented and connected to Chronos. Rich semantic merging of unrelated project aliases and model-assisted prose refinement remain future enhancements; they must consume these evidence-linked records rather than bypass them.
