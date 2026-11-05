# SHERLOCK Investigation Workspace Contract

The Investigation Plan drawer exposes the existing Mycroft investigation-coordination pipeline
without creating a parallel lifecycle. Chat remains the primary interaction surface.

## Authority and lifecycle

The authoritative record is `investigations/{investigationId}`. Its selected plan is
`plans/user_review`; specialist work remains in the existing `assignments`, `tasks`,
`findings`, `decisions`, `evidence`, `telemetry`, and `synthesis` subcollections.

The user-facing lifecycle is:

```text
draft -> ready_for_review -> approved -> queued -> active
active -> paused -> active
active -> complete | complete_with_warnings | failed
draft | ready_for_review | approved -> cancelled
```

Terminal states cannot return to active. Approval uses a transaction, so concurrent
or repeated approval creates at most one execution. Existing deterministic assignment
IDs and task links provide downstream duplicate protection.

## Plan contract

A proposal contains a question, title, scope, canonical evidence targets, real
specialist assignments, open questions, and excluded assumptions. The server bounds
all strings and lists.

Before approval an owner may edit only:

- question
- title
- scope
- evidence targets
- open questions
- exclusions

Edits and lifecycle actions use authenticated callable functions. Clients cannot
directly write investigation documents, specialist results, assignment states,
terminal states, provenance, or evidence references.

## Execution and findings

Approval runs the existing Lestrade, Wiggins, Mycroft, and SHERLOCK lifecycle. The drawer
renders assignment status only from authoritative assignment records. It does not use
elapsed time or simulated percentages.

Findings are capped at 50 in the live drawer. Investigation evidence records map
worker evidence IDs back to canonical `artifactId` values, allowing the drawer to
open the canonical artifact without treating historical `scanResults` as new
evidence. Confidence, evidence quality, and finding status remain separate fields.

Contradictions from specialist findings remain visible during execution and synthesis
contradictions remain visible in the final brief. Open questions are preserved even
after completion.

## Brief

`synthesis/latest` supplies the compact brief:

- executive finding
- evidence-backed key findings
- supported interpretation
- contradictions
- limitations and follow-up questions
- confidence and evidence quality

The brief does not expose prompts, hidden reasoning, provider configuration, raw
telemetry, or stack traces.

## Drawer behavior

Desktop uses a 360–460px right-side drawer which reduces chat width and leaves the
composer usable. Collapsing leaves a persistent status tab.

At 700px and below the drawer becomes a full-width bottom sheet with bounded viewport
height, internal scrolling, safe-area padding, an always reachable action footer,
Escape handling, focus entry and return, and reduced-motion support.

The selected investigation ID is presentational state stored per user and project.
After refresh, all plan, assignment, finding, evidence-map, and synthesis content is
reloaded from Firestore.

## Performance

The drawer owns one bounded listener each for the selected investigation, selected
plan, assignments (10), findings (50), evidence references (30), and synthesis.
Listeners are replaced when the selected investigation changes and removed when the
workspace is torn down. Drawer snapshots render only the drawer and do not call the
dashboard-wide `renderAll()` path or rebuild the chat transcript.

No per-artifact listeners, collection-wide artifact scans, or polling are added.
Multiple completed investigations remain isolated by investigation ID; one selected
investigation is restored at a time.
