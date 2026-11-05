const { getFirestore, FieldValue } = require('firebase-admin/firestore');

const SEQUENCE_COLLECTION = 'telemetrySequences';

function counterRef(db, scope, key) {
  return db.collection(SEQUENCE_COLLECTION).doc(scope + ':' + key);
}

async function nextSequence(scope, key) {
  const db = getFirestore();
  const ref = counterRef(db, scope, key);

  const result = await db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const current = snapshot.exists ? (snapshot.data().current || 0) : 0;
    const next = current + 1;
    transaction.set(ref, { current: next, updatedAt: FieldValue.serverTimestamp() }, { merge: true });
    return next;
  });

  return result;
}

async function getCurrentSequence(scope, key) {
  const db = getFirestore();
  const ref = counterRef(db, scope, key);
  const snapshot = await ref.get();
  return snapshot.exists ? (snapshot.data().current || 0) : 0;
}

module.exports = { nextSequence, getCurrentSequence };
