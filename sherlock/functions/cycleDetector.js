const { getFirestore } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const crypto = require("crypto");

const DEFAULT_MAX_DEPTH = 5;
const DEFAULT_RETRY_LIMIT = 3;

function db() {
  return getFirestore();
}

function contentHash(text) {
  return crypto.createHash("sha256").update(String(text || "").toLowerCase().trim()).digest("hex");
}

async function isDuplicateQuestion(investigationId, questionText) {
  const hash = contentHash(questionText);
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .where("questionHash", "==", hash)
    .limit(1)
    .get();
  return !snapshot.empty;
}

async function isDuplicateFinding(investigationId, findingSummary, agent) {
  const hash = contentHash(findingSummary);
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .where("contentHash", "==", hash)
    .where("agent", "==", agent)
    .limit(1)
    .get();
  return !snapshot.empty;
}

async function checkAssignmentRetryLimit(investigationId, assignmentId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("assignments")
    .doc(assignmentId)
    .get();
  if (!doc.exists) return { allowed: true, attempts: 0, limit: DEFAULT_RETRY_LIMIT };
  const data = doc.data();
  const attempts = data.attempts || 0;
  return {
    allowed: attempts < DEFAULT_RETRY_LIMIT,
    attempts,
    limit: DEFAULT_RETRY_LIMIT,
    exhausted: attempts >= DEFAULT_RETRY_LIMIT
  };
}

async function checkDepth(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .get();
  if (!doc.exists) return { allowed: true, depth: 0, maxDepth: DEFAULT_MAX_DEPTH };
  const depth = doc.data().investigationDepth || 0;
  return {
    allowed: depth < DEFAULT_MAX_DEPTH,
    depth,
    maxDepth: DEFAULT_MAX_DEPTH,
    exceeded: depth >= DEFAULT_MAX_DEPTH
  };
}

async function recordCycleEvent(investigationId, eventType, details = {}) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("cycleEvents")
    .doc();
  await ref.set({
    cycleEventId: ref.id,
    eventType,
    details,
    createdAt: new Date()
  });
  logger.warn("CYCLE_EVENT_RECORDED", { investigationId, eventType, details });
}

async function checkQuestionCycle(investigationId, questionText) {
  const duplicate = await isDuplicateQuestion(investigationId, questionText);
  if (duplicate) {
    await recordCycleEvent(investigationId, "duplicate_question", { question: questionText.slice(0, 200) });
    return { allowed: false, reason: "duplicate_question" };
  }
  const depthCheck = await checkDepth(investigationId);
  if (!depthCheck.allowed) {
    await recordCycleEvent(investigationId, "max_depth_reached", { depth: depthCheck.depth, maxDepth: depthCheck.maxDepth });
    return { allowed: false, reason: "max_depth_reached", depth: depthCheck.depth };
  }
  return { allowed: true, reason: "ok" };
}

async function checkFindingCycle(investigationId, findingSummary, agent) {
  const duplicate = await isDuplicateFinding(investigationId, findingSummary, agent);
  if (duplicate) {
    await recordCycleEvent(investigationId, "duplicate_finding", { agent, summary: findingSummary.slice(0, 200) });
    return { allowed: false, reason: "duplicate_finding" };
  }
  return { allowed: true, reason: "ok" };
}

async function getCycleMetrics(investigationId) {
  const [questionSnap, findingSnap, cycleSnap] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("questions").get(),
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("cycleEvents").get()
  ]);
  return {
    totalQuestions: questionSnap.size,
    totalFindings: findingSnap.size,
    cycleEvents: cycleSnap.size,
    cycleEventTypes: cycleSnap.docs.reduce((acc, d) => {
      const type = d.data().eventType;
      acc[type] = (acc[type] || 0) + 1;
      return acc;
    }, {})
  };
}

module.exports = {
  isDuplicateQuestion,
  isDuplicateFinding,
  checkAssignmentRetryLimit,
  checkDepth,
  checkQuestionCycle,
  checkFindingCycle,
  getCycleMetrics,
  recordCycleEvent,
  DEFAULT_MAX_DEPTH,
  DEFAULT_RETRY_LIMIT
};
