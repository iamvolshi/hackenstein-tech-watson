const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const {
  CHRONOS_MAX_ATTEMPTS,
  CHRONOS_RECOVERY_LIMIT,
  CHRONOS_STATUSES,
  RETRYABLE_STATUSES,
  initializeChronos,
  completeChronos,
  transitionChronos,
  recordLifecycleTelemetry
} = require("./chronosLifecycle");

function safeId(value) {
  return String(value || "").replace(/[\/#[\]?]/g, "_").slice(0, 180);
}

function buildJobId(sourceId, attempt) {
  return `build_${safeId(sourceId)}_a${Number(attempt)}`;
}

async function enqueueChronosBuildJob(projectBase, { sourceId, attempt, reason = "manual_retry", validationFailure = null }) {
  const jobId = buildJobId(sourceId, attempt);
  const ref = projectBase.collection("chronosJobs").doc(jobId);
  await ref.create({
    jobId,
    jobType: "chronos_rebuild",
    sourceId,
    attempt,
    reason,
    status: "queued",
    validationFailure: validationFailure || null,
    queuedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    schemaVersion: 1
  }).catch((error) => {
    if (error.code !== 6 && error.code !== "already-exists") throw error;
  });
  return jobId;
}

async function requestChronosRetry({ db = getFirestore(), userId, caseId, projectId, sourceId }) {
  if (!userId || !caseId || !projectId || !sourceId || caseId !== projectId) {
    return { accepted: false, reason: "relationship_invalid" };
  }
  const projectBase = db.collection("users").doc(userId).collection("projects").doc(projectId);
  const signalRef = projectBase.collection("sourceSignals").doc(sourceId);
  const sourceRef = projectBase.collection("sources").doc(sourceId);
  const result = await db.runTransaction(async (transaction) => {
    const [signalSnapshot, sourceSnapshot] = await Promise.all([
      transaction.get(signalRef),
      transaction.get(sourceRef)
    ]);
    if (!sourceSnapshot.exists || sourceSnapshot.data()?.caseId !== caseId) {
      return { accepted: false, reason: "source_relationship_invalid" };
    }
    if (!signalSnapshot.exists) return { accepted: false, reason: "signal_missing" };
    const signal = signalSnapshot.data();
    const rawStatus = signal.chronosStatus || signal.status;
    const status = rawStatus === "building_chronos" ? CHRONOS_STATUSES.BUILDING : rawStatus;
    const attempt = Number(signal.chronosAttempt || 1);
    if (!RETRYABLE_STATUSES.has(status) || signal.chronosRetryable !== true) {
      return { accepted: false, reason: status === CHRONOS_STATUSES.COMPLETE ? "already_complete" : "not_retryable", status };
    }
    if (attempt >= CHRONOS_MAX_ATTEMPTS) {
      return { accepted: false, reason: "attempt_limit", status, attempt };
    }
    return { accepted: true, attempt: attempt + 1, sourceData: sourceSnapshot.data() };
  });
  if (!result.accepted) return result;

  const jobId = buildJobId(sourceId, result.attempt);
  const initialized = await initializeChronos({
    db,
    userId,
    caseId,
    projectId,
    sourceId,
    attempt: result.attempt,
    jobId
  });
  if (!initialized.applied) return { accepted: false, reason: initialized.reason, status: initialized.status };
  await enqueueChronosBuildJob(projectBase, {
    sourceId,
    attempt: result.attempt,
    reason: "manual_retry"
  });
  await recordLifecycleTelemetry(projectBase, "retry_attempts");
  return { accepted: true, attempt: result.attempt, jobId };
}

function parseSignalPath(ref) {
  const parts = ref.path.split("/");
  if (parts.length !== 6 || parts[0] !== "users" || parts[2] !== "projects" || parts[4] !== "sourceSignals") return null;
  return { userId: parts[1], projectId: parts[3], sourceId: parts[5] };
}

async function inspectChronosRecovery({ db = getFirestore(), repair = false, userId = null, projectId = null, sourceId = null, now = Timestamp.now() } = {}) {
  // A bounded unfiltered collection-group scan avoids requiring a production
  // collection-group field index solely for recovery. Trusted code filters the
  // authoritative state and lease below.
  const snapshot = await db.collectionGroup("sourceSignals")
    .limit(CHRONOS_RECOVERY_LIMIT)
    .get();
  const documents = new Map();
  for (const document of snapshot.docs) documents.set(document.ref.path, document);
  const findings = [];

  for (const document of documents.values()) {
    const identity = parseSignalPath(document.ref);
    if (!identity) continue;
    if (userId && identity.userId !== userId) continue;
    if (projectId && identity.projectId !== projectId) continue;
    if (sourceId && identity.sourceId !== sourceId) continue;
    const signal = document.data();
    const status = signal.chronosStatus || signal.status;
    if (![CHRONOS_STATUSES.QUEUED, CHRONOS_STATUSES.BUILDING].includes(status)) continue;
    const leaseMs = typeof signal.chronosLeaseExpiresAt?.toMillis === "function"
      ? signal.chronosLeaseExpiresAt.toMillis()
      : Number(signal.chronosLeaseExpiresAt?.seconds || 0) * 1000;
    if (leaseMs && leaseMs > now.toMillis()) continue;
    const legacyUpdatedAt = signal.mappedAt || signal.updatedAt;
    const legacyUpdatedMs = typeof legacyUpdatedAt?.toMillis === "function"
      ? legacyUpdatedAt.toMillis()
      : Number(legacyUpdatedAt?.seconds || 0) * 1000;
    if (!signal.chronosLeaseExpiresAt && legacyUpdatedMs > now.toMillis() - (10 * 60 * 1000)) continue;
    const projectBase = db.collection("users").doc(identity.userId).collection("projects").doc(identity.projectId);
    const jobId = signal.chronosJobId || `summary_${safeId(identity.sourceId)}`;
    const jobSnapshot = jobId ? await projectBase.collection("chronosJobs").doc(jobId).get() : null;
    const job = jobSnapshot?.exists ? jobSnapshot.data() : null;
    const terminalOutputExists = job?.status === "complete";
    const finding = {
      ...identity,
      attempt: Number(signal.chronosAttempt || 1),
      status,
      category: terminalOutputExists ? "terminal_output_without_signal" : "lease_expired",
      repairable: true,
      repaired: false
    };

    if (repair) {
      if (terminalOutputExists) {
        const result = job.result || {};
        const warnings = Array.isArray(job.warningCategories) ? job.warningCategories : [];
        const transition = await completeChronos({
          db,
          ...identity,
          attempt: finding.attempt,
          warnings,
          counts: result.counts || {},
          jobId
        });
        finding.repaired = transition.applied;
      } else {
        const transition = await transitionChronos({
          db,
          ...identity,
          attempt: finding.attempt,
          toStatus: CHRONOS_STATUSES.TIMED_OUT,
          details: {
            chronosRetryable: true,
            chronosErrorCategory: "LEASE_EXPIRED",
            chronosDiagnosticCode: "lease_expired"
          }
        });
        finding.repaired = transition.applied;
        if (transition.applied) await recordLifecycleTelemetry(projectBase, "timed_out", { failureCategory: "LEASE_EXPIRED" });
      }
    }
    findings.push(finding);
  }
  return {
    mode: repair ? "repair" : "report",
    inspected: documents.size,
    findingCount: findings.length,
    repairedCount: findings.filter((finding) => finding.repaired).length,
    truncated: snapshot.size >= CHRONOS_RECOVERY_LIMIT,
    findings
  };
}

module.exports = {
  safeId,
  buildJobId,
  enqueueChronosBuildJob,
  requestChronosRetry,
  parseSignalPath,
  inspectChronosRecovery
};
