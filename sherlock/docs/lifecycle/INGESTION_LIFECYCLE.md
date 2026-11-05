# Ingestion Lifecycle

SHERLOCK presents ingestion as one source-scoped operation spanning browser upload, worker extraction, canonical artifact creation, and Chronos reconstruction. The frontend derives that operation from existing realtime records plus one compact `sourceSignals/{sourceId}` terminal marker. It does not maintain a second persisted job model.

## Authoritative stages

| Visible stage | Authority | Scope | Terminal |
| --- | --- | --- | --- |
| Receiving evidence | Firebase Storage resumable-upload byte callback | current browser upload and source ID | No |
| Source stored | `sources/{sourceId}` or its global `jobs/{jobId}` record exists | user, project/case, source, job | No |
| Extracting content | matching job has `status == processing` | user, project/case, source, job | No |
| Creating artifacts | canonical `artifacts` with the matching `sourceId` are observed | user, project/case, source | No |
| Building Chronos | source is `text_extracted` or its signal is `building_chronos` | user, project/case, source | No |
| Case ready | `sourceSignals/{sourceId}.status == complete` | user, project/case, source | Yes |
| Failed | matching job has `status == failed` | user, project/case, source, job | Yes |

Job percentages remain worker telemetry, but the overlay does not reinterpret them as overall completion. A percentage is shown only for upload bytes with a measurable total. `scanResults` is absent from every new-ingestion stage and count.

## Reconnection and identity

Firestore listeners reconstruct queued, processing, failed, and completed operations after refresh or network loss. A completed source restores directly to its terminal result; intermediate stages are not replayed. Records are joined by source identity inside the active Version 1 project (`projectId == caseId`), so concurrent sources remain isolated.

An in-flight Storage transfer cannot survive a full refresh because its browser task is in memory and source/job records are created only after Storage commits. Reconnection is read-only and never creates a duplicate source, artifact, or job.

## Failure, warning, cost, and privacy

Warnings appear only from authoritative job/source fields and remain distinct from failure. Worker errors are shown without paths, stack traces, tokens, or raw payloads. The local operation log is capped at ten entries.

The dashboard adds one project-scoped `sourceSignals` listener, reuses existing listeners, and performs no polling. New backend writes are bounded updates to the existing per-source signal at Chronos transitions. Explicit terminal outcomes, retry, leases, and scheduled recovery are specified in `./CHRONOS_LIFECYCLE.md`.
