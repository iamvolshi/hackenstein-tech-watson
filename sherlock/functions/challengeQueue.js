const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

function queueColl(investigationId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("challengeQueue")
    .collection("entries");
}

function historyColl(investigationId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("challengeQueue")
    .collection("history");
}

const CHALLENGE_PRIORITY_WEIGHTS = {
  confidence: 0.20,
  evidenceQuality: 0.15,
  contradictionCount: 0.20,
  investigationImportance: 0.15,
  reportImpact: 0.10,
  sourceDiversity: 0.10,
  recency: 0.10
};

async function computeChallengePriority(investigationId, claim, options = {}) {
  const confidence = claim.confidence != null ? Number(claim.confidence) : 0.5;
  const lowConfidenceScore = 1 - confidence;

  const evidenceIds = claim.evidenceIds || [];
  const evidenceQuality = evidenceIds.length > 0 ? Math.min(evidenceIds.length / 5, 1) : 0;

  let contradictionCount = 0;
  try {
    const ce = require("./claimEngine");
    const rels = await ce.getClaimRelationships(investigationId, claim.claimId || claim.id);
    contradictionCount = [...rels.outgoing, ...rels.incoming]
      .filter((r) => r.relationshipType === "contradicts").length;
  } catch (_) {}
  const contradictionScore = Math.min(contradictionCount / 3, 1);

  const specialists = claim.specialists || [];
  const sourceDiversity = specialists.length > 0 ? Math.min(specialists.length / 3, 1) : 0;

  const recency = 0.5;

  const rawScore =
    lowConfidenceScore * CHALLENGE_PRIORITY_WEIGHTS.confidence +
    evidenceQuality * CHALLENGE_PRIORITY_WEIGHTS.evidenceQuality +
    contradictionScore * CHALLENGE_PRIORITY_WEIGHTS.contradictionCount +
    0.5 * CHALLENGE_PRIORITY_WEIGHTS.investigationImportance +
    0.5 * CHALLENGE_PRIORITY_WEIGHTS.reportImpact +
    sourceDiversity * CHALLENGE_PRIORITY_WEIGHTS.sourceDiversity +
    recency * CHALLENGE_PRIORITY_WEIGHTS.recency;

  return Math.round(rawScore * 100) / 100;
}

async function enqueueClaim(investigationId, claim, options = {}) {
  const priority = await computeChallengePriority(investigationId, claim, options);
  const claimId = claim.claimId || claim.id;
  const ref = queueColl(investigationId).doc(claimId);

  const entry = {
    claimId,
    statement: (claim.statement || "").slice(0, 200),
    priority,
    confidence: claim.confidence,
    status: claim.status,
    domain: claim.domain || "overall",
    evidenceCount: (claim.evidenceIds || []).length,
    findingCount: (claim.findings || []).length,
    contradictionCount: 0,
    challengeStatus: "pending",
    reasoningCount: 0,
    lastChallengedAt: null,
    createdAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  };

  await ref.set(entry, { merge: true });
  logger.info("CLAIM_ENQUEUED", { investigationId, claimId, priority });
  return { claimId, priority, challengeStatus: "pending" };
}

async function getChallengeQueue(investigationId, options = {}) {
  let query = queueColl(investigationId).orderBy("priority", "desc");
  if (options.status) query = query.where("challengeStatus", "==", options.status);
  if (options.limit) query = query.limit(options.limit);
  const snapshot = await query.get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getNextClaimForChallenge(investigationId) {
  const snapshot = await queueColl(investigationId)
    .where("challengeStatus", "==", "pending")
    .orderBy("priority", "desc")
    .limit(1)
    .get();
  if (snapshot.empty) return null;
  return { id: snapshot.docs[0].id, ...snapshot.docs[0].data() };
}

async function markChallengeStarted(investigationId, claimId) {
  await queueColl(investigationId).doc(claimId).update({
    challengeStatus: "challenging",
    reasoningCount: FieldValue.increment(1),
    lastChallengedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  });
}

async function markChallengeComplete(investigationId, claimId, result) {
  await queueColl(investigationId).doc(claimId).update({
    challengeStatus: result.passed !== false ? "passed" : "failed",
    lastResult: result,
    updatedAt: FieldValue.serverTimestamp()
  });
  await historyColl(investigationId).add({
    claimId,
    result,
    completedAt: FieldValue.serverTimestamp()
  });
}

async function getChallengeHistory(investigationId, claimId) {
  const snapshot = await historyColl(investigationId)
    .where("claimId", "==", claimId)
    .orderBy("completedAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getChallengeQueueStats(investigationId) {
  const all = await queueColl(investigationId).get();
  const entries = all.docs.map((d) => d.data());
  return {
    total: entries.length,
    pending: entries.filter((e) => e.challengeStatus === "pending").length,
    challenging: entries.filter((e) => e.challengeStatus === "challenging").length,
    passed: entries.filter((e) => e.challengeStatus === "passed").length,
    failed: entries.filter((e) => e.challengeStatus === "failed").length,
    averagePriority: entries.length > 0
      ? entries.reduce((s, e) => s + (e.priority || 0), 0) / entries.length
      : null
  };
}

async function rebuildQueue(investigationId) {
  const ce = require("./claimEngine");
  const allClaims = await ce.getClaims(investigationId);
  const results = [];
  for (const c of allClaims) {
    const r = await enqueueClaim(investigationId, c);
    results.push(r);
  }
  logger.info("CHALLENGE_QUEUE_REBUILT", { investigationId, count: results.length });
  return results;
}

module.exports = {
  computeChallengePriority,
  enqueueClaim,
  getChallengeQueue,
  getNextClaimForChallenge,
  markChallengeStarted,
  markChallengeComplete,
  getChallengeHistory,
  getChallengeQueueStats,
  rebuildQueue,
  CHALLENGE_PRIORITY_WEIGHTS
};
