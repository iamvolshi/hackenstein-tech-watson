const { getFirestore } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

async function countUnansweredQuestions(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .where("status", "==", "unanswered")
    .limit(1)
    .get();
  return snapshot.size;
}

async function countPendingAssignments(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("assignments")
    .where("status", "in", ["pending", "eligible", "dispatched", "running", "waiting"])
    .limit(1)
    .get();
  return snapshot.size;
}

async function hasSynthesis(investigationId) {
  const snap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("synthesis")
    .doc("latest")
    .get();
  return snap.exists;
}

async function hasRecentQuestionGeneration(investigationId, minutesThreshold = 5) {
  const threshold = Date.now() - minutesThreshold * 60 * 1000;
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .orderBy("createdAt", "desc")
    .limit(1)
    .get();
  if (snapshot.empty) return false;
  const latest = snapshot.docs[0].data();
  const createdAt = latest.createdAt?.toMillis?.() || 0;
  return createdAt > threshold;
}

async function countRecentFindings(investigationId, minutesThreshold = 5) {
  const threshold = new Date(Date.now() - minutesThreshold * 60 * 1000);
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .where("createdAt", ">=", threshold)
    .get();
  return snapshot.size;
}

async function checkCompletion(investigationId) {
  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? d.data() : null);

  if (!investigation) {
    return { complete: false, reason: "investigation_not_found" };
  }

  const status = investigation.status;
  if (["complete", "complete_with_warnings", "failed", "cancelled"].includes(status)) {
    return { complete: true, reason: "already_terminal", terminalStatus: status };
  }

  const phase = investigation.progressivePhase || "queued";

  // Criterion 1: No unresolved questions
  const unansweredCount = await countUnansweredQuestions(investigationId);
  if (unansweredCount > 0) {
    return { complete: false, reason: "unanswered_questions_remain", details: { unansweredCount } };
  }

  // Criterion 2: No specialist has pending work
  const pendingCount = await countPendingAssignments(investigationId);
  if (pendingCount > 0) {
    return { complete: false, reason: "pending_assignments", details: { pendingCount } };
  }

  // Criterion 3: No new findings generating tasks
  const recentFindings = await countRecentFindings(investigationId);
  const recentGeneration = await hasRecentQuestionGeneration(investigationId);
  if (recentGeneration && recentFindings > 0) {
    return { complete: false, reason: "recent_activity_detected", details: { recentFindings, recentGeneration: true } };
  }

  // Criterion 4: Report is finalized
  const hasSynth = await hasSynthesis(investigationId);
  if (!hasSynth) {
    return { complete: false, reason: "no_synthesis" };
  }

  // All criteria met
  logger.info("COMPLETION_DETECTED", { investigationId, phase });

  return {
    complete: true,
    reason: "all_criteria_met",
    details: {
      investigationDepth: investigation.investigationDepth || 0,
      finalPhase: phase
    }
  };
}

async function assertCompletion(investigationId) {
  const result = await checkCompletion(investigationId);
  if (result.complete) {
    await db()
      .collection("investigations")
      .doc(investigationId)
      .update({
        status: "complete",
        progressivePhase: "completed",
        completedAt: new Date(),
        completionResult: result,
        updatedAt: new Date()
      });
    logger.info("INVESTIGATION_MARKED_COMPLETE", { investigationId, details: result.details });
  }
  return result;
}

module.exports = {
  checkCompletion,
  assertCompletion,
  countUnansweredQuestions,
  countPendingAssignments,
  hasSynthesis
};
