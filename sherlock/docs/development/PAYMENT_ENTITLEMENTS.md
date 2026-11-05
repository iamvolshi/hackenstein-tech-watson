# Recovery Ticket Payment, Capacity, and Delivery Contract

## Product promise

A USD $5 Recovery Ticket grants reconstruction and first delivery of up to 500
previously undelivered canonical recovery artifacts. Multiple tickets may be
purchased in one Stripe Checkout. The value 500 is a commercial capacity unit,
not a worker, query, manifest, or ZIP limit.

## Trusted flow

Stripe receives one configured Price with a server-validated quantity from 1
through 20. Signed metadata repeats the ticket count. The webhook verifies the
signature, paid status, Price, quantity, metadata, server Checkout record, and
case/project relationship. Idempotent fulfillment adds `quantity * 500` to the
case ledger. Browser redirects grant no authority.

Purchase grants preserve `available -> reserved -> consumed`; refunded and
revoked grants remain auditable.

## Durable model

```text
users/{uid}/exportTicketLedgers/{caseId}
  purchasedTickets, availableCapacity, reservedCapacity
  consumedCapacity, deliveredCount

users/{uid}/exportTicketLedgers/{caseId}/runs/{exportId}
  status, artifactAllowance, ticketsConsumed
  artifactIdsIncluded, selectionCursor, selectionVersion
  manifestHash, startedAt, completedAt

users/{uid}/exportTicketLedgers/{caseId}/artifactDeliveries/{recoveryId}
  firstExportId, firstExportedAt, lastExportId

users/{uid}/exportTicketLedgers/{caseId}/artifactReservations/{recoveryId}
  exportId, reservedAt
```

Canonical artifacts remain immutable. Delivery and reservation are ledger
relationships.

## Selection, concurrency, and retry

Selection is canonical recovery identities minus permanent deliveries minus
reservations owned by another active run. Ordering is deterministic by document
identity; numeric offsets are never ownership. Each identity is reserved
transactionally. Export items are keyed by recovery ID, so retries overwrite
the same reconstruction. A successful run records delivery relationships and
its manifest hash. Failure releases capacity and reservations and publishes no
new delivery.

## Revision policy

Delivery is satisfied for a canonical recovery identity. That identity includes
source artifact, message range, and normalized content hash. Metadata-only
regrouping remains delivered. Materially revised content receives a new
recovery identity and becomes newly eligible. This provides exactly-once
delivery without suppressing genuinely new work.

## Workspace Reset

Ticket balances, purchase records, completed runs, delivery history, completed
manifests, and export Storage objects are outside investigation-reset deletion
scope. Workspace Reset does not erase commercial history.

## Credential incident gate

Deployment is forbidden until the exposed-looking Stripe key has been rotated,
the old key revoked, Firebase Secret Manager updated, and the webhook verified.
Repository ignore rules cover common Stripe key filenames and public secret or
credential files.
