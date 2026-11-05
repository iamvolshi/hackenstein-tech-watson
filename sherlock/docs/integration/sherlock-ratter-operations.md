# SHERLOCK → RATTER Operations Guide

## Feature Flag

| Variable | Default | Description |
|---|---|---|
| `RATTER_TELEMETRY_ENABLED` | `false` | Master switch for telemetry emission and publication |
| `RATTER_BASE_URL` | `http://localhost:3001` | RATTER ingestion endpoint base URL |
| `RATTER_RUNTIME_ID` | `sherlock-local` | Unique identifier for this SHERLOCK instance |

## Monitoring Outbox Health

### View Pending Events

```bash
# Via Firebase Shell or admin SDK
const db = require('firebase-admin').firestore();
const snapshot = await db.collection('telemetryOutbox')
  .where('state', '==', 'pending')
  .orderBy('createdAt', 'asc')
  .limit(100)
  .get();
snapshot.forEach(doc => console.log(doc.id, doc.data().eventType));
```

### Outbox Stats

| Metric | Warning | Critical |
|---|---|---|
| Pending count | > 1,000 | > 10,000 |
| Oldest pending age | > 1 hour | > 24 hours |

### Check Outbox Size

```bash
const snapshot = await db.collection('telemetryOutbox').get();
console.log(`Total outbox records: ${snapshot.size}`);
```

## Recovery Procedures

### Manually Retry Dead-Lettered Events

1. Update the outbox record state from `dead_lettered` to `pending`
2. The next publisher cycle will pick it up
3. Original event ID and signature are preserved

### Disable Telemetry Publication

Set `RATTER_TELEMETRY_ENABLED=false` in environment.

This skips event creation and outbox writes entirely.
Existing outbox records will remain until delivered or cleaned up.

### Recover Expired Leases

The publisher automatically reclaims leases where `leaseExpiresAt < now`.
No manual intervention required.

### Rotate Signing Key

1. Generate new key pair
2. Register public key in RATTER (`POST /api/v1/telemetry/runtimes/:runtimeId/keys`)
3. Deploy new private key as `RATTER_TELEMETRY_SIGNING_KEY`
4. Update `RATTER_TELEMETRY_SIGNING_KEY_ID`
5. Verify new events are accepted
6. Retain old public key until all old-signed events are delivered

## Dead-Letter Recovery

Dead-lettered events remain in the outbox for 90 days.

To retry a dead-lettered event:

```bash
const ref = db.collection('telemetryOutbox').doc('<eventId>');
await ref.update({
  state: 'pending',
  deliveryAttempt: 0,
  nextAttemptAt: new Date().toISOString(),
  deadLetteredAt: null,
  lastErrorCode: null,
  deadLetterReason: null,
});
```

## Retention

| State | Retention | Action |
|---|---|---|
| Delivered | 30 days | Automatically deleted |
| Dead-lettered | 90 days | Automatically deleted |
| Pending | Until resolved | Never auto-deleted |
| Retry-scheduled | Until resolved | Never auto-deleted |

## Reconciliation

If telemetry events are missing (e.g., SHERLOCK was running with telemetry disabled):

1. Check the outbox for pending events
2. Verify RATTER ingestion endpoint is reachable
3. Enable telemetry and check the publisher scheduled function ran
4. Events emitted after enabling will flow normally
5. Past events are not backfilled automatically

## RATTER Health Check

```bash
# Liveness
curl http://localhost:3000/health/live

# Readiness
curl http://localhost:3000/health/ready

# Telemetry overview
curl http://localhost:3000/api/v1/telemetry/overview
```
