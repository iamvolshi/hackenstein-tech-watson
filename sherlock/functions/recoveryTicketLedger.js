const { FieldPath, FieldValue, Timestamp } = require("firebase-admin/firestore");

const TICKET_CAPACITY = 500;
const LEDGER_SCHEMA_VERSION = 1;
const ACTIVE_RUN_STATUSES = new Set(["reserved", "running", "queued"]);

function caseLedgerRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("exportTicketLedgers").doc(caseId);
}

function runs(db, uid, caseId) {
  return caseLedgerRef(db, uid, caseId).collection("runs");
}

function deliveries(db, uid, caseId) {
  return caseLedgerRef(db, uid, caseId).collection("artifactDeliveries");
}

function reservations(db, uid, caseId) {
  return caseLedgerRef(db, uid, caseId).collection("artifactReservations");
}

function ticketCapacity(ticketCount) {
  return Math.max(0, Math.floor(Number(ticketCount || 0))) * TICKET_CAPACITY;
}

function ticketRequirements({ canonicalTotal = 0, deliveredCount = 0, availableCapacity = 0 }) {
  const remainingArtifacts = Math.max(0, Number(canonicalTotal || 0) - Number(deliveredCount || 0));
  const nextExportSize = Math.min(remainingArtifacts, Math.max(0, Number(availableCapacity || 0)));
  return {
    canonicalTotal: Math.max(0, Number(canonicalTotal || 0)),
    deliveredCount: Math.max(0, Number(deliveredCount || 0)),
    remainingArtifacts,
    availableCapacity: Math.max(0, Number(availableCapacity || 0)),
    nextExportSize,
    additionalTicketsRequired: Math.max(0, Math.ceil((remainingArtifacts - Math.max(0, Number(availableCapacity || 0))) / TICKET_CAPACITY))
  };
}

async function ledgerStatus({ db, uid, caseId, canonicalTotal = 0 }) {
  const [ledgerSnapshot, deliveredSnapshot] = await Promise.all([
    caseLedgerRef(db, uid, caseId).get(),
    deliveries(db, uid, caseId).count().get()
  ]);
  const ledger = ledgerSnapshot.exists ? ledgerSnapshot.data() : {};
  const deliveredCount = Number(deliveredSnapshot.data().count || 0);
  return {
    ...ticketRequirements({
      canonicalTotal,
      deliveredCount,
      availableCapacity: Number(ledger.availableCapacity || 0)
    }),
    purchasedTickets: Number(ledger.purchasedTickets || 0),
    consumedTickets: Number(ledger.consumedTickets || 0),
    reservedCapacity: Number(ledger.reservedCapacity || 0)
  };
}

async function grantTickets({ transaction, db, uid, caseId, projectId, ticketCount, sourceId }) {
  const ref = caseLedgerRef(db, uid, caseId);
  transaction.set(ref, {
    userId: uid, caseId, projectId,
    purchasedTickets: FieldValue.increment(ticketCount),
    availableCapacity: FieldValue.increment(ticketCapacity(ticketCount)),
    purchaseSourceIds: FieldValue.arrayUnion(sourceId),
    updatedAt: FieldValue.serverTimestamp(),
    schemaVersion: LEDGER_SCHEMA_VERSION
  }, { merge: true });
}

async function reserveRun({ db, uid, caseId, projectId, exportId, canonicalTotal, nowMs = Date.now() }) {
  const ledgerRef = caseLedgerRef(db, uid, caseId);
  const runRef = runs(db, uid, caseId).doc(exportId);
  return db.runTransaction(async (transaction) => {
    const [ledgerSnapshot, runSnapshot] = await Promise.all([
      transaction.get(ledgerRef), transaction.get(runRef)
    ]);
    if (runSnapshot.exists) return { ref: runRef, run: runSnapshot.data(), reused: true };
    const ledger = ledgerSnapshot.exists ? ledgerSnapshot.data() : {};
    const allowance = Math.min(
      Math.max(0, Number(ledger.availableCapacity || 0)),
      Math.max(0, Number(canonicalTotal || 0) - Number(ledger.deliveredCount || 0))
    );
    if (!allowance) throw Object.assign(new Error("Purchase a Recovery Ticket before creating this export."), { code: "ENTITLEMENT_REQUIRED" });
    transaction.set(ledgerRef, {
      ...ledger, userId: uid, caseId, projectId,
      availableCapacity: Math.max(0, Number(ledger.availableCapacity || 0) - allowance),
      reservedCapacity: Number(ledger.reservedCapacity || 0) + allowance,
      updatedAt: Timestamp.fromMillis(nowMs), schemaVersion: LEDGER_SCHEMA_VERSION
    });
    const run = {
      exportId, userId: uid, caseId, projectId, status: "reserved",
      artifactAllowance: allowance, ticketsConsumed: Math.ceil(allowance / TICKET_CAPACITY),
      artifactIdsIncluded: [], selectionCursor: null, selectionVersion: 1,
      startedAt: Timestamp.fromMillis(nowMs), completedAt: null, manifestHash: null,
      schemaVersion: LEDGER_SCHEMA_VERSION
    };
    transaction.create(runRef, run);
    return { ref: runRef, run, reused: false };
  });
}

async function selectUndelivered({ db, uid, caseId, projectId, run, limit, cursor = null }) {
  const project = db.collection("users").doc(uid).collection("projects").doc(projectId);
  let query = project.collection("recoveryArtifacts").orderBy(FieldPath.documentId()).limit(Math.max(limit * 3, limit + 1));
  if (cursor) query = query.startAfter(cursor);
  const snapshot = await query.get();
  const selected = [];
  let scannedCursor = cursor;
  for (const document of snapshot.docs) {
    scannedCursor = document.id;
    const claimed = await db.runTransaction(async (transaction) => {
      const deliveryRef = deliveries(db, uid, caseId).doc(document.id);
      const reservationRef = reservations(db, uid, caseId).doc(document.id);
      const [delivery, reservation] = await Promise.all([
        transaction.get(deliveryRef), transaction.get(reservationRef)
      ]);
      if (delivery.exists && delivery.data().firstExportId !== run.exportId) return false;
      if (reservation.exists && reservation.data().exportId !== run.exportId) return false;
      transaction.set(reservationRef, {
        userId: uid, caseId, projectId, artifactId: document.id,
        exportId: run.exportId, reservedAt: FieldValue.serverTimestamp(),
        schemaVersion: LEDGER_SCHEMA_VERSION
      });
      transaction.set(runs(db, uid, caseId).doc(run.exportId), {
        artifactIdsIncluded: FieldValue.arrayUnion(document.id),
        selectionCursor: document.id,
        updatedAt: FieldValue.serverTimestamp()
      }, { merge: true });
      return true;
    });
    if (!claimed) continue;
    selected.push(document);
    if (selected.length >= limit) break;
  }
  return {
    docs: selected,
    cursor: scannedCursor,
    exhausted: snapshot.size === 0 || (snapshot.size < Math.max(limit * 3, limit + 1) && selected.length < limit)
  };
}

async function commitDelivery({ db, uid, caseId, projectId, run, artifactIds, manifestHash, completedAt = FieldValue.serverTimestamp() }) {
  const ledgerRef = caseLedgerRef(db, uid, caseId);
  const runRef = runs(db, uid, caseId).doc(run.exportId);
  const initial = await runRef.get();
  if (!initial.exists) throw Object.assign(new Error("Export run was not found."), { code: "EXPORT_RUN_NOT_FOUND" });
  if (["complete", "complete_with_warnings"].includes(initial.data().status)) return;
  for (let offset = 0; offset < artifactIds.length; offset += 200) {
    const chunk = artifactIds.slice(offset, offset + 200);
    await db.runTransaction(async (transaction) => {
      const deliveryRefs = chunk.map((artifactId) => deliveries(db, uid, caseId).doc(artifactId));
      const deliverySnapshots = await Promise.all(deliveryRefs.map((ref) => transaction.get(ref)));
      chunk.forEach((artifactId, index) => {
        const ref = deliveryRefs[index];
        const snapshot = deliverySnapshots[index];
        if (snapshot.exists && snapshot.data().firstExportId !== run.exportId) {
          throw Object.assign(new Error("Artifact was delivered by another export."), { code: "DELIVERY_COLLISION" });
        }
        transaction.set(ref, {
          userId: uid, caseId, projectId, artifactId,
          firstExportId: snapshot.data()?.firstExportId || run.exportId,
          firstExportedAt: snapshot.data()?.firstExportedAt || completedAt,
          lastExportId: run.exportId, updatedAt: completedAt,
          schemaVersion: LEDGER_SCHEMA_VERSION
        });
        transaction.delete(reservations(db, uid, caseId).doc(artifactId));
      });
    });
  }
  await db.runTransaction(async (transaction) => {
    const runSnapshot = await transaction.get(runRef);
    if (["complete", "complete_with_warnings"].includes(runSnapshot.data()?.status)) return;
    transaction.set(ledgerRef, {
      reservedCapacity: FieldValue.increment(-Number(run.artifactAllowance || 0)),
      consumedCapacity: FieldValue.increment(artifactIds.length),
      deliveredCount: FieldValue.increment(artifactIds.length),
      consumedTickets: FieldValue.increment(Number(run.ticketsConsumed || 0)),
      updatedAt: completedAt
    }, { merge: true });
    transaction.update(runRef, {
      status: "complete", artifactIdsIncluded: artifactIds,
      manifestHash, completedAt, updatedAt: completedAt
    });
  });
}

async function releaseRun({ db, uid, caseId, exportId }) {
  const ledgerRef = caseLedgerRef(db, uid, caseId);
  const runRef = runs(db, uid, caseId).doc(exportId);
  await db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(runRef);
    if (!snapshot.exists || !ACTIVE_RUN_STATUSES.has(snapshot.data().status)) return;
    const run = snapshot.data();
    transaction.set(ledgerRef, {
      availableCapacity: FieldValue.increment(Number(run.artifactAllowance || 0)),
      reservedCapacity: FieldValue.increment(-Number(run.artifactAllowance || 0)),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
    transaction.update(runRef, {
      status: "failed", releasedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
  });
  const reserved = await reservations(db, uid, caseId).where("exportId", "==", exportId).get();
  await Promise.all(reserved.docs.map((document) => document.ref.delete()));
}

async function reReserveRun({ db, uid, caseId, exportId }) {
  const ledgerRef = caseLedgerRef(db, uid, caseId);
  const runRef = runs(db, uid, caseId).doc(exportId);
  return db.runTransaction(async (transaction) => {
    const [ledgerSnapshot, runSnapshot] = await Promise.all([
      transaction.get(ledgerRef), transaction.get(runRef)
    ]);
    if (!runSnapshot.exists) throw Object.assign(new Error("Export run was not found."), { code: "EXPORT_RUN_NOT_FOUND" });
    const run = runSnapshot.data();
    if (ACTIVE_RUN_STATUSES.has(run.status)) return run;
    const ledger = ledgerSnapshot.data() || {};
    const allowance = Number(run.artifactAllowance || 0);
    if (Number(ledger.availableCapacity || 0) < allowance) {
      throw Object.assign(new Error("The original ticket capacity is no longer available."), { code: "ENTITLEMENT_REQUIRED" });
    }
    transaction.set(ledgerRef, {
      availableCapacity: FieldValue.increment(-allowance),
      reservedCapacity: FieldValue.increment(allowance),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
    transaction.update(runRef, {
      status: "reserved", retriedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
    return { ...run, status: "reserved" };
  });
}

module.exports = {
  TICKET_CAPACITY, LEDGER_SCHEMA_VERSION, ACTIVE_RUN_STATUSES,
  caseLedgerRef, runs, deliveries, reservations, ticketCapacity, ticketRequirements,
  ledgerStatus, grantTickets, reserveRun, selectUndelivered, commitDelivery, releaseRun, reReserveRun
};
