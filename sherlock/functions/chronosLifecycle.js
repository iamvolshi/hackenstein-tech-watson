const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");

const CHRONOS_SCHEMA_VERSION = 1;
const CHRONOS_LEASE_MS = 10 * 60 * 1000;
const CHRONOS_MAX_ATTEMPTS = 3;
const CHRONOS_RECOVERY_LIMIT = 100;

const CHRONOS_STATUSES = Object.freeze({
  NOT_REQUESTED: "not_requested",
  QUEUED: "queued",
  BUILDING: "building",
  COMPLETE: "complete",
  COMPLETE_WITH_WARNINGS: "complete_with_warnings",
  FAILED: "failed",
  TIMED_OUT: "timed_out",
  CANCELLED: "cancelled"
});

const TERMINAL_STATUSES = new Set([
  CHRONOS_STATUSES.COMPLETE,
  CHRONOS_STATUSES.COMPLETE_WITH_WARNINGS,
  CHRONOS_STATUSES.FAILED,
  CHRONOS_STATUSES.TIMED_OUT,
  CHRONOS_STATUSES.CANCELLED
]);

const RETRYABLE_STATUSES = new Set([
  CHRONOS_STATUSES.FAILED,
  CHRONOS_STATUSES.TIMED_OUT
]);

const VALID_TRANSITIONS = Object.freeze({
  [CHRONOS_STATUSES.NOT_REQUESTED]: [CHRONOS_STATUSES.QUEUED],
  [CHRONOS_STATUSES.QUEUED]: [
    CHRONOS_STATUSES.BUILDING,
    CHRONOS_STATUSES.FAILED,
    CHRONOS_STATUSES.TIMED_OUT,
    CHRONOS_STATUSES.CANCELLED
  ],
  [CHRONOS_STATUSES.BUILDING]: [
    CHRONOS_STATUSES.COMPLETE,
    CHRONOS_STATUSES.COMPLETE_WITH_WARNINGS,
    CHRONOS_STATUSES.FAILED,
    CHRONOS_STATUSES.TIMED_OUT,
    CHRONOS_STATUSES.CANCELLED
  ],
  [CHRONOS_STATUSES.FAILED]: [CHRONOS_STATUSES.QUEUED],
  [CHRONOS_STATUSES.TIMED_OUT]: [CHRONOS_STATUSES.QUEUED],
  [CHRONOS_STATUSES.COMPLETE]: [],
  [CHRONOS_STATUSES.COMPLETE_WITH_WARNINGS]: [],
  [CHRONOS_STATUSES.CANCELLED]: []
});

const FAILURE_CATEGORIES = Object.freeze({
  TRIGGER_FAILED: { retryable: true, userMessage: "Chronos could not start. Your evidence remains available." },
  JOB_CREATION_FAILED: { retryable: true, userMessage: "Chronos could not be queued. Your evidence remains available." },
  JOB_START_FAILED: { retryable: true, userMessage: "Chronos could not begin processing. Your evidence remains available." },
  PROVIDER_FAILED: { retryable: true, userMessage: "A Chronos analysis service did not complete. Your evidence remains available." },
  PROVIDER_TIMEOUT: { retryable: true, userMessage: "A Chronos analysis service stopped responding. Your evidence remains available." },
  INVALID_MODEL_RESPONSE: { retryable: true, userMessage: "Chronos received an unusable analysis result. Your evidence remains available." },
  SUMMARY_WRITE_FAILED: { retryable: true, userMessage: "Chronos could not finish its temporal summaries. Your evidence remains available." },
  TEMPORAL_WRITE_FAILED: { retryable: true, userMessage: "Chronos could not finish its temporal index. Your evidence remains available." },
  RELATIONSHIP_VALIDATION_FAILED: { retryable: false, userMessage: "Chronos stopped because the source relationship could not be verified." },
  SOURCE_NOT_READY: { retryable: true, userMessage: "Chronos is waiting for the source to become ready." },
  NO_CANONICAL_ARTIFACTS: { retryable: false, userMessage: "Chronos found no canonical evidence to process." },
  PARTIAL_CHRONOS_FAILURE: { retryable: true, userMessage: "Chronos completed only part of the temporal reconstruction." },
  LEASE_EXPIRED: { retryable: true, userMessage: "Chronos stopped responding before completion. Your evidence remains available." },
  UNKNOWN_INTERNAL_FAILURE: { retryable: true, userMessage: "Chronos encountered an internal failure. Your evidence remains available." }
});

const WARNING_CATEGORIES = Object.freeze({
  MISSING_TIMESTAMPS: "Some evidence did not contain a reliable timestamp.",
  AMBIGUOUS_ORDERING: "Some temporal ordering remains ambiguous.",
  PARTIAL_SUMMARY_COVERAGE: "Some temporal summary levels could not be populated.",
  UNSUPPORTED_TEMPORAL_RECORD: "Some records could not participate in the chronology.",
  DERIVED_SUMMARY_SKIPPED: "Some unchanged derived summaries were safely reused.",
  EXISTING_OUTPUTS_RECONCILED: "Existing persisted outputs were reconciled. The source was not reingested."
});

function isValidTransition(fromStatus, toStatus) {
  if (fromStatus === toStatus) return true;
  return (VALID_TRANSITIONS[fromStatus] || []).includes(toStatus);
}

function normalizeChronosStatus(status) {
  if (status === "building_chronos") return CHRONOS_STATUSES.BUILDING;
  if (status === "mapped") return CHRONOS_STATUSES.COMPLETE;
  return status || CHRONOS_STATUSES.NOT_REQUESTED;
}

function classifyChronosError(error, fallback = "UNKNOWN_INTERNAL_FAILURE") {
  const explicit = String(error?.chronosCategory || error?.code || "").toUpperCase();
  return FAILURE_CATEGORIES[explicit] ? explicit : fallback;
}

function failureDetails(category) {
  return FAILURE_CATEGORIES[category] || FAILURE_CATEGORIES.UNKNOWN_INTERNAL_FAILURE;
}

function signalRef(db, userId, projectId, sourceId) {
  return db.collection("users").doc(userId)
    .collection("projects").doc(projectId)
    .collection("sourceSignals").doc(sourceId);
}

function lifecyclePatch(status, now, details = {}) {
  const patch = {
    chronosStatus: status,
    status,
    chronosUpdatedAt: now,
    updatedAt: now,
    schemaVersion: CHRONOS_SCHEMA_VERSION
  };
  if (status === CHRONOS_STATUSES.QUEUED) {
    patch.chronosQueuedAt = now;
    patch.chronosLeaseExpiresAt = Timestamp.fromMillis(now.toMillis() + CHRONOS_LEASE_MS);
  }
  if (status === CHRONOS_STATUSES.BUILDING) {
    patch.chronosStartedAt = details.chronosStartedAt || now;
    patch.chronosLeaseExpiresAt = Timestamp.fromMillis(now.toMillis() + CHRONOS_LEASE_MS);
  }
  if (status === CHRONOS_STATUSES.COMPLETE || status === CHRONOS_STATUSES.COMPLETE_WITH_WARNINGS) {
    patch.chronosCompletedAt = now;
    patch.completedAt = now;
    patch.chronosLeaseExpiresAt = FieldValue.delete();
    patch.chronosRetryable = false;
  }
  if (status === CHRONOS_STATUSES.FAILED) {
    patch.chronosFailedAt = now;
    patch.chronosLeaseExpiresAt = FieldValue.delete();
  }
  if (status === CHRONOS_STATUSES.TIMED_OUT) {
    patch.chronosTimedOutAt = now;
    patch.chronosLeaseExpiresAt = FieldValue.delete();
  }
  return { ...patch, ...details };
}

async function transitionChronos({
  db = getFirestore(),
  userId,
  projectId,
  sourceId,
  attempt,
  toStatus,
  details = {},
  allowCreate = false
}) {
  const ref = signalRef(db, userId, projectId, sourceId);
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const current = snapshot.exists ? snapshot.data() : null;
    const fromStatus = normalizeChronosStatus(current?.chronosStatus || current?.status);
    const currentAttempt = Number(current?.chronosAttempt || 0);
    if (!snapshot.exists && !allowCreate) throw Object.assign(new Error("Chronos lifecycle record is missing."), { code: "SOURCE_NOT_READY" });
    if (currentAttempt > 0 && Number(attempt) !== currentAttempt) {
      return { applied: false, reason: "attempt_mismatch", fromStatus, currentAttempt };
    }
    if (fromStatus === toStatus && TERMINAL_STATUSES.has(toStatus)) {
      return { applied: false, reason: "already_terminal", fromStatus, currentAttempt };
    }
    if (!isValidTransition(fromStatus, toStatus)) {
      return { applied: false, reason: "invalid_transition", fromStatus, currentAttempt };
    }
    const now = Timestamp.now();
    const patch = lifecyclePatch(toStatus, now, details);
    transaction.set(ref, patch, { merge: true });
    return { applied: true, fromStatus, toStatus, currentAttempt: Number(attempt || currentAttempt || 1) };
  });
}

async function initializeChronos({ db = getFirestore(), userId, caseId, projectId, sourceId, attempt = 1, jobId = null }) {
  if (!userId || !projectId || !sourceId || caseId !== projectId) {
    throw Object.assign(new Error("Chronos identity relationship is invalid."), { code: "RELATIONSHIP_VALIDATION_FAILED" });
  }
  const ref = signalRef(db, userId, projectId, sourceId);
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const current = snapshot.exists ? snapshot.data() : null;
    const status = normalizeChronosStatus(current?.chronosStatus || current?.status);
    const currentAttempt = Number(current?.chronosAttempt || 0);
    if (snapshot.exists && TERMINAL_STATUSES.has(status) && !RETRYABLE_STATUSES.has(status)) {
      return { applied: false, reason: "already_terminal", status, attempt: currentAttempt };
    }
    if (snapshot.exists && [CHRONOS_STATUSES.QUEUED, CHRONOS_STATUSES.BUILDING].includes(status) && currentAttempt === attempt) {
      return { applied: false, reason: "already_active", status, attempt: currentAttempt };
    }
    if (snapshot.exists && !isValidTransition(status, CHRONOS_STATUSES.QUEUED)) {
      return { applied: false, reason: "invalid_transition", status, attempt: currentAttempt };
    }
    const now = Timestamp.now();
    transaction.set(ref, lifecyclePatch(CHRONOS_STATUSES.QUEUED, now, {
      userId,
      caseId,
      projectId,
      sourceId,
      chronosAttempt: attempt,
      chronosRequestedAt: current?.chronosRequestedAt || now,
      chronosJobId: jobId,
      chronosRetryable: false,
      chronosErrorCategory: FieldValue.delete(),
      chronosWarningCategories: [],
      chronosFailedAt: FieldValue.delete(),
      chronosTimedOutAt: FieldValue.delete(),
      fileName: FieldValue.delete(),
      rawMetadata: FieldValue.delete()
    }), { merge: true });
    return { applied: true, status: CHRONOS_STATUSES.QUEUED, attempt };
  });
}

async function failChronos({ db = getFirestore(), userId, projectId, sourceId, attempt, category, diagnosticCode = null }) {
  const resolved = failureDetails(category);
  return transitionChronos({
    db,
    userId,
    projectId,
    sourceId,
    attempt,
    toStatus: CHRONOS_STATUSES.FAILED,
    details: {
      chronosRetryable: resolved.retryable,
      chronosErrorCategory: FAILURE_CATEGORIES[category] ? category : "UNKNOWN_INTERNAL_FAILURE",
      chronosDiagnosticCode: diagnosticCode ? String(diagnosticCode).slice(0, 80) : null
    }
  });
}

async function completeChronos({ db = getFirestore(), userId, projectId, sourceId, attempt, warnings = [], counts = {}, jobId = null }) {
  const boundedWarnings = [...new Set(warnings.filter((warning) => WARNING_CATEGORIES[warning]))].slice(0, 10);
  return transitionChronos({
    db,
    userId,
    projectId,
    sourceId,
    attempt,
    toStatus: boundedWarnings.length ? CHRONOS_STATUSES.COMPLETE_WITH_WARNINGS : CHRONOS_STATUSES.COMPLETE,
    details: {
      chronosWarningCategories: boundedWarnings,
      chronosCounts: counts,
      chronosJobId: jobId,
      chronosErrorCategory: FieldValue.delete()
    }
  });
}

async function recordLifecycleTelemetry(projectBase, eventName, values = {}) {
  const allowed = new Set([
    "queued", "started", "completed", "completed_with_warnings", "failed",
    "timed_out", "retry_attempts", "retry_successes", "retry_failures"
  ]);
  if (!allowed.has(eventName)) return;
  const patch = {
    events: { [eventName]: FieldValue.increment(1) },
    updatedAt: FieldValue.serverTimestamp(),
    schemaVersion: CHRONOS_SCHEMA_VERSION
  };
  if (values.failureCategory && FAILURE_CATEGORIES[values.failureCategory]) {
    patch.failureCategories = { [values.failureCategory]: FieldValue.increment(1) };
  }
  if (Number.isFinite(values.queuedDurationMs)) {
    patch.queuedDurationMsTotal = FieldValue.increment(Math.max(0, Math.round(values.queuedDurationMs)));
  }
  if (Number.isFinite(values.processingDurationMs)) {
    patch.processingDurationMsTotal = FieldValue.increment(Math.max(0, Math.round(values.processingDurationMs)));
  }
  await projectBase.collection("state").doc("chronosLifecycleMetrics").set(patch, { merge: true });
}

function publicChronosOutcome(signal = {}) {
  const status = signal.chronosStatus || signal.status || CHRONOS_STATUSES.NOT_REQUESTED;
  const category = signal.chronosErrorCategory || null;
  return {
    status,
    attempt: Number(signal.chronosAttempt || 0),
    retryable: signal.chronosRetryable === true,
    errorCategory: category,
    message: category ? failureDetails(category).userMessage : null,
    warningCategories: Array.isArray(signal.chronosWarningCategories) ? signal.chronosWarningCategories.slice(0, 10) : []
  };
}

module.exports = {
  CHRONOS_SCHEMA_VERSION,
  CHRONOS_LEASE_MS,
  CHRONOS_MAX_ATTEMPTS,
  CHRONOS_RECOVERY_LIMIT,
  CHRONOS_STATUSES,
  TERMINAL_STATUSES,
  RETRYABLE_STATUSES,
  VALID_TRANSITIONS,
  FAILURE_CATEGORIES,
  WARNING_CATEGORIES,
  isValidTransition,
  normalizeChronosStatus,
  classifyChronosError,
  failureDetails,
  signalRef,
  transitionChronos,
  initializeChronos,
  failChronos,
  completeChronos,
  recordLifecycleTelemetry,
  publicChronosOutcome
};
