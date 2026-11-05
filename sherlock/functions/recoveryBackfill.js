const { randomUUID } = require("crypto");
const { FieldPath, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { resolveTextPayload } = require("./ingestion/artifactPayload");
const { replaceRecoveryItemsForArtifact, refreshProjectRecoveryGroups } = require("./ingestion/recoveryInventory");

const JOB_ID = "artifactRecoveryBackfill";
const JOB_SCHEMA_VERSION = 1;
const BATCH_SIZE = 75;
const MAX_ATTEMPTS = 3;
const LEASE_MS = 4 * 60 * 1000;
const TERMINAL = new Set(["complete", "complete_with_warnings", "failed", "timed_out", "cancelled"]);

function jobPath(db, uid, projectId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId).collection("recoveryJobs").doc(JOB_ID);
}

function leaseExpired(job, nowMs) {
  const value = job?.leaseExpiresAt;
  const millis = value?.toMillis?.() ?? (value instanceof Date ? value.getTime() : Number(value || 0));
  return !millis || millis <= nowMs;
}

async function createOrClaimJob({ db, uid, caseId, projectId, resume = false, nowMs = Date.now(), workerId = randomUUID() }) {
  const ref = jobPath(db, uid, projectId);
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const job = snapshot.exists ? snapshot.data() : null;
    if (job?.status === "running" && !leaseExpired(job, nowMs)) throw Object.assign(new Error("Recovery is already running."), { code: "ACTIVE_JOB_EXISTS" });
    if (job?.status === "complete" && !resume) return { ref, workerId, job, alreadyComplete: true };
    const retrying = job && ["failed", "timed_out"].includes(job.status);
    const attempt = retrying ? Number(job.attempt || 1) + 1 : Number(job?.attempt || 1);
    if (attempt > MAX_ATTEMPTS) throw Object.assign(new Error("Maximum recovery attempts reached."), { code: "MAX_ATTEMPTS" });
    const base = job || {
      jobId: JOB_ID, userId: uid, caseId, projectId, cursor: null,
      processedCount: 0, recoveredCount: 0, duplicateCount: 0, revisionCount: 0,
      unclassifiedCount: 0, skippedCount: 0, warningCount: 0, failureCount: 0,
      startedAt: Timestamp.fromMillis(nowMs), schemaVersion: JOB_SCHEMA_VERSION
    };
    const next = {
      ...base,
      status: "running",
      stage: base.cursor ? "examining_archive" : "preparing_recovery",
      attempt,
      maxAttempts: MAX_ATTEMPTS,
      leaseOwner: workerId,
      leaseExpiresAt: Timestamp.fromMillis(nowMs + LEASE_MS),
      updatedAt: Timestamp.fromMillis(nowMs),
      completedAt: null,
      failureCategory: null
    };
    transaction.set(ref, next);
    return { ref, workerId, job: next, alreadyComplete: false };
  });
}

async function processBackfillBatch({ db, bucket, uid, caseId, projectId, resume = false, nowMs = Date.now() }) {
  const claim = await createOrClaimJob({ db, uid, caseId, projectId, resume, nowMs });
  if (claim.alreadyComplete) return claim.job;
  const { ref, workerId, job } = claim;
  const artifacts = db.collection("users").doc(uid).collection("projects").doc(projectId).collection("artifacts");
  let totalRecords = Number(job.totalRecords || 0);
  if (!totalRecords) {
    const totalSnapshot = await artifacts.count().get();
    totalRecords = Number(totalSnapshot.data().count || 0);
    await ref.update({
      totalRecords,
      totalBatches: Math.max(1, Math.ceil(totalRecords / BATCH_SIZE)),
      stage: "examining_archive",
      heartbeatAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
  }
  let query = artifacts.orderBy(FieldPath.documentId()).limit(BATCH_SIZE);
  if (job.cursor) query = query.startAfter(job.cursor);
  const snapshot = await query.get();
  let recoveredThisBatch = 0;
  let skipped = 0;
  let warnings = 0;

  for (const document of snapshot.docs) {
    const current = await ref.get();
    if (!current.exists || current.data().leaseOwner !== workerId || current.data().status !== "running") {
      throw Object.assign(new Error("Stale recovery worker rejected."), { code: "STALE_WORKER" });
    }
    try {
      const artifact = { id: document.id, ...document.data() };
      const hasExtracted = typeof artifact.extractedContent === "string" || artifact.payloads?.extractedContent || artifact.contentLocation?.fieldName === "extractedContent";
      const content = await resolveTextPayload(artifact, { fieldName: hasExtracted ? "extractedContent" : "searchableContent", bucket });
      const items = await replaceRecoveryItemsForArtifact({ db, uid, projectId, artifact, content });
      recoveredThisBatch += items.length;
      if (!items.length) skipped++;
    } catch {
      warnings++;
    }
  }

  const complete = snapshot.size < BATCH_SIZE;
  const summary = await refreshProjectRecoveryGroups({
    db, uid, projectId, publishSummary: complete
  });
  const last = snapshot.docs[snapshot.docs.length - 1]?.id || job.cursor || null;
  const status = complete ? (warnings ? "complete_with_warnings" : "complete") : "queued";
  const update = {
    status,
    stage: complete ? "recovery_complete" : "waiting_for_next_batch",
    cursor: last,
    processedCount: Number(job.processedCount || 0) + snapshot.size,
    totalRecords,
    currentBatch: Math.max(1, Math.ceil((Number(job.processedCount || 0) + snapshot.size) / BATCH_SIZE)),
    totalBatches: Math.max(1, Math.ceil(totalRecords / BATCH_SIZE)),
    continuationState: complete ? "canonical_inventory_published" : "next_batch_queued",
    recoveredCount: FieldValue.delete(),
    duplicateCount: FieldValue.delete(),
    revisionCount: FieldValue.delete(),
    unclassifiedCount: FieldValue.delete(),
    skippedCount: Number(job.skippedCount || 0) + skipped,
    warningCount: Number(job.warningCount || 0) + warnings,
    warningCategories: warnings ? ["RECORD_CLASSIFICATION_WARNING"] : [],
    leaseOwner: null,
    leaseExpiresAt: null,
    heartbeatAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    completedAt: complete ? FieldValue.serverTimestamp() : null
  };
  await ref.update(update);
  const result = {
    ...job, ...update,
    canonicalInventoryPublished: complete,
    canonicalInventoryTotal: complete ? summary.total : null,
    batchProcessed: snapshot.size,
    batchRecovered: recoveredThisBatch
  };
  delete result.recoveredCount;
  delete result.duplicateCount;
  delete result.revisionCount;
  delete result.unclassifiedCount;
  return result;
}

async function cancelBackfill({ db, uid, projectId }) {
  const ref = jobPath(db, uid, projectId);
  const snapshot = await ref.get();
  if (!snapshot.exists || TERMINAL.has(snapshot.data().status)) return { cancelled: false };
  await ref.update({
    status: "cancelled", stage: "cancelled", continuationState: "checkpoint_available",
    leaseOwner: null, leaseExpiresAt: null, heartbeatAt: FieldValue.serverTimestamp(),
    completedAt: FieldValue.serverTimestamp(), updatedAt: FieldValue.serverTimestamp()
  });
  return { cancelled: true };
}

module.exports = {
  JOB_ID, JOB_SCHEMA_VERSION, BATCH_SIZE, MAX_ATTEMPTS, LEASE_MS, TERMINAL,
  leaseExpired, createOrClaimJob, processBackfillBatch, cancelBackfill
};
