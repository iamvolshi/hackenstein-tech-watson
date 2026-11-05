# SHERLOCK Chronos Lifecycle Contract

Chronos is a source-scoped, server-owned derived view of canonical evidence. Canonical
`artifacts` remain available even when Chronos is delayed or fails.

## Authority and states

`users/{uid}/projects/{projectId}/sourceSignals/{sourceId}` is the authoritative
client-readable lifecycle record. Clients cannot create or mutate it.

The Version 1 lifecycle is:

```text
not_requested -> queued -> building
building -> complete | complete_with_warnings | failed | timed_out | cancelled
failed | timed_out -> queued (explicit retry, while retryable and below the attempt cap)
```

Terminal records cannot be regressed by late or duplicate workers. Every worker
transition is guarded by `attempt`, and completion is idempotent.

## Attempts, jobs, leases, and recovery

- Attempts start at 1 and are capped at 3.
- Retry is an authenticated callable which validates owner, case/project, and source
  relationships before creating a new attempt.
- Rebuild and summary jobs use deterministic IDs containing source and attempt.
- Jobs are created once; duplicate delivery does not create duplicate work.
- A building attempt has a ten-minute lease.
- The scheduled recovery worker runs every five minutes, examines at most 100
  candidates, completes work whose summary already committed, and otherwise records
  `timed_out`.
- Recovery never advances an attempt automatically and never creates an unbounded
  retry loop.

## Outcomes

`complete` means the source's Chronos reconstruction and recovery brief were written.
`complete_with_warnings` means the same outputs are usable but bounded warning
categories identify partial coverage, such as missing timestamps.

`failed`, `timed_out`, and `cancelled` preserve canonical evidence and expose only
bounded categories and safe user copy. Stack traces, provider payloads, local paths,
tokens, and raw evidence are not stored in lifecycle records.

Summary generation is currently deterministic and makes no external model-provider
call. Provider failure categories remain part of the contract for a future provider
implementation.

## Telemetry

Operational counters are written to each project's `state/chronosLifecycleMetrics`.
They aggregate
state transitions, failure and warning categories, retry requests and outcomes, and
recovery outcomes. Completed attempts also add queued and processing duration totals;
operators derive averages from those totals and completion counts. Telemetry contains
no raw evidence or user-entered content.

## Listener observation

Chronos adds no polling and no artifact listener. The dashboard already maintains one
project-scoped artifacts listener and one project-scoped `sourceSignals` listener.
A signal update does call the existing aggregate `renderAll()` path, so it rebuilds
dashboard view models even though it does not issue another artifact read. Artifact
read count therefore remains driven by the existing artifacts snapshot, while render
updates track lifecycle writes. This is a future large-case performance target; no
correctness or severe-cost condition justified a broader listener redesign here.

The frontend distinguishes evidence readiness from Chronos readiness. Evidence can be
opened after canonical artifacts exist; Chronos-specific affordances appear only for
complete or warning-complete outcomes. Failed and timed-out retryable attempts show
an explicit retry action.
