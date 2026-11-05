const { getFirestore, FieldValue } = require('firebase-admin/firestore');
const { computePayloadHash } = require('./hashing');

const OUTBOX_COLLECTION = 'telemetryOutbox';
const OUTBOX_STATES = Object.freeze({
  PENDING: 'pending',
  LEASED: 'leased',
  DELIVERED: 'delivered',
  RETRY_SCHEDULED: 'retry_scheduled',
  DEAD_LETTERED: 'dead_lettered',
});

const VALID_TRANSITIONS = Object.freeze({
  [OUTBOX_STATES.PENDING]: [OUTBOX_STATES.LEASED, OUTBOX_STATES.DEAD_LETTERED],
  [OUTBOX_STATES.LEASED]: [OUTBOX_STATES.DELIVERED, OUTBOX_STATES.RETRY_SCHEDULED, OUTBOX_STATES.PENDING, OUTBOX_STATES.DEAD_LETTERED],
  [OUTBOX_STATES.RETRY_SCHEDULED]: [OUTBOX_STATES.LEASED, OUTBOX_STATES.DEAD_LETTERED],
  [OUTBOX_STATES.DELIVERED]: [],
  [OUTBOX_STATES.DEAD_LETTERED]: [],
});

function isValidTransition(fromState, toState) {
  if (fromState === toState) return true;
  return (VALID_TRANSITIONS[fromState] || []).includes(toState);
}

function outboxRef(db) {
  return db.collection(OUTBOX_COLLECTION);
}

async function createOutboxRecord(event, config) {
  const db = getFirestore();
  const eventHash = computePayloadHash(event);
  const now = new Date().toISOString();

  const record = {
    eventId: event.eventId,
    eventType: event.eventType,
    runtimeId: config.runtimeId,

    state: OUTBOX_STATES.PENDING,

    event: event,
    eventHash: eventHash,

    orderingScope: event.orderingScope || 'runtime',
    orderingKey: event.orderingKey || config.runtimeId,
    sequence: event.sequence || 0,

    deliveryAttempt: 0,
    nextAttemptAt: now,

    leaseOwner: null,
    leaseExpiresAt: null,

    createdAt: now,
    updatedAt: now,
    deliveredAt: null,
    deadLetteredAt: null,

    lastErrorCode: null,
  };

  return db.runTransaction(async (transaction) => {
    const ref = outboxRef(db).doc(event.eventId);
    const snapshot = await transaction.get(ref);
    if (snapshot.exists) {
      const persisted = snapshot.data();
      if (persisted.eventHash !== eventHash) {
        const error = new Error(`Telemetry eventId collision: ${event.eventId}`);
        error.code = 'TELEMETRY_EVENT_ID_COLLISION';
        throw error;
      }
      return persisted;
    }
    transaction.set(ref, record);
    return record;
  });
}

/**
 * Create an outbox record inside a Firestore transaction.
 * Uses transaction.set() with { merge: false } to ensure the document is
 * created atomically with other writes in the same transaction.
 *
 * The eventId (deterministic) is used as the document key, so retries
 * of the same terminal event are idempotent within the transaction.
 */
function createOutboxRecordInTransaction(transaction, event, config) {
  const eventHash = computePayloadHash(event);
  const now = new Date().toISOString();

  const record = {
    eventId: event.eventId,
    eventType: event.eventType,
    runtimeId: config.runtimeId,

    state: OUTBOX_STATES.PENDING,

    event: event,
    eventHash: eventHash,

    orderingScope: event.orderingScope || 'runtime',
    orderingKey: event.orderingKey || config.runtimeId,
    sequence: event.sequence || 0,

    deliveryAttempt: 0,
    nextAttemptAt: now,

    leaseOwner: null,
    leaseExpiresAt: null,

    createdAt: now,
    updatedAt: now,
    deliveredAt: null,
    deadLetteredAt: null,

    lastErrorCode: null,
  };

  const db = getFirestore();
  transaction.set(outboxRef(db).doc(event.eventId), record);
  return record;
}

async function transitionOutboxState(eventId, toState, updates = {}) {
  const db = getFirestore();
  const ref = outboxRef(db).doc(eventId);

  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    if (!snapshot.exists) {
      return { applied: false, reason: 'not_found' };
    }

    const current = snapshot.data();
    const fromState = current.state;

    if (!isValidTransition(fromState, toState)) {
      return { applied: false, reason: 'invalid_transition', fromState };
    }

    const patch = {
      state: toState,
      updatedAt: new Date().toISOString(),
      ...updates,
    };

    transaction.update(ref, patch);
    return { applied: true, fromState, toState };
  });
}

async function leaseRecords(batchSize, leaseMs, ownerId) {
  const db = getFirestore();
  const now = new Date();
  const leaseExpiry = new Date(now.getTime() + leaseMs).toISOString();

  const pendingSnapshot = await outboxRef(db)
    .where('state', '==', OUTBOX_STATES.PENDING)
    .where('nextAttemptAt', '<=', now.toISOString())
    .orderBy('nextAttemptAt', 'asc')
    .limit(batchSize)
    .get();

  const retrySnapshot = await outboxRef(db)
    .where('state', '==', OUTBOX_STATES.RETRY_SCHEDULED)
    .where('nextAttemptAt', '<=', now.toISOString())
    .orderBy('nextAttemptAt', 'asc')
    .limit(batchSize)
    .get();

  const expiredSnapshot = await outboxRef(db)
    .where('state', '==', OUTBOX_STATES.LEASED)
    .where('leaseExpiresAt', '<=', now.toISOString())
    .limit(batchSize)
    .get();

  const candidates = [];
  pendingSnapshot.forEach((doc) => candidates.push({ id: doc.id, ...doc.data() }));
  retrySnapshot.forEach((doc) => candidates.push({ id: doc.id, ...doc.data() }));
  expiredSnapshot.forEach((doc) => candidates.push({ id: doc.id, ...doc.data() }));

  const leased = [];

  for (const candidate of candidates) {
    const result = await transitionOutboxState(candidate.id, OUTBOX_STATES.LEASED, {
      leaseOwner: ownerId,
      leaseExpiresAt: leaseExpiry,
      deliveryAttempt: FieldValue.increment(1),
    });

    if (result.applied) {
      leased.push({ ...candidate, deliveryAttempt: (candidate.deliveryAttempt || 0) + 1 });
    }
  }

  return leased;
}

async function markDelivered(eventId, statusCode) {
  return transitionOutboxState(eventId, OUTBOX_STATES.DELIVERED, {
    deliveredAt: new Date().toISOString(),
    lastStatusCode: statusCode,
    leaseOwner: null,
    leaseExpiresAt: null,
  });
}

async function scheduleRetry(eventId, nextAttemptAt, errorCode) {
  return transitionOutboxState(eventId, OUTBOX_STATES.RETRY_SCHEDULED, {
    nextAttemptAt,
    lastErrorCode: errorCode,
    leaseOwner: null,
    leaseExpiresAt: null,
  });
}

async function deadLetter(eventId, errorCode, reason) {
  return transitionOutboxState(eventId, OUTBOX_STATES.DEAD_LETTERED, {
    deadLetteredAt: new Date().toISOString(),
    lastErrorCode: errorCode,
    deadLetterReason: reason,
    leaseOwner: null,
    leaseExpiresAt: null,
  });
}

async function getOutboxStats() {
  const db = getFirestore();
  const snapshot = await outboxRef(db).get();
  const now = Date.now();

  const stats = {
    pending: 0,
    leased: 0,
    delivered: 0,
    retryScheduled: 0,
    deadLettered: 0,
    oldestPendingMs: null,
    totalSize: snapshot.size,
  };

  snapshot.forEach((doc) => {
    const data = doc.data();
    stats[data.state] = (stats[data.state] || 0) + 1;

    if (data.state === 'pending') {
      const age = now - new Date(data.createdAt).getTime();
      if (stats.oldestPendingMs === null || age > stats.oldestPendingMs) {
        stats.oldestPendingMs = age;
      }
    }
  });

  return stats;
}

async function cleanupExpired(retentionDays) {
  const db = getFirestore();
  const cutoff = new Date(Date.now() - retentionDays * 86400000).toISOString();

  const deliveredSnapshot = await outboxRef(db)
    .where('state', '==', OUTBOX_STATES.DELIVERED)
    .where('deliveredAt', '<=', cutoff)
    .get();

  const deadSnapshot = await outboxRef(db)
    .where('state', '==', OUTBOX_STATES.DEAD_LETTERED)
    .where('deadLetteredAt', '<=', cutoff)
    .get();

  const batch = db.batch();
  let count = 0;

  deliveredSnapshot.forEach((doc) => { batch.delete(doc.ref); count++; });
  deadSnapshot.forEach((doc) => { batch.delete(doc.ref); count++; });

  if (count > 0) await batch.commit();
  return { deletedCount: count };
}

module.exports = {
  OUTBOX_STATES,
  createOutboxRecord,
  createOutboxRecordInTransaction,
  transitionOutboxState,
  leaseRecords,
  markDelivered,
  scheduleRetry,
  deadLetter,
  getOutboxStats,
  cleanupExpired,
};
