const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

async function recordSession(investigationId) {
  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? { id: d.id, ...d.data() } : null);
  if (!investigation) return null;

  const [findingsSn, assignmentsSn, questionsSn, claimsSn, llmSn, synthSn, decisionsSn] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("assignments").get(),
    db().collection("investigations").doc(investigationId).collection("questions").get(),
    db().collection("investigations").doc(investigationId).collection("claims").get(),
    db().collection("investigations").doc(investigationId).collection("llmCalls").get(),
    db().collection("investigations").doc(investigationId).collection("synthesis").doc("latest").get(),
    db().collection("investigations").doc(investigationId).collection("decisions").get()
  ]);

  const findings = findingsSn.docs.map((d) => d.data());
  const assignments = assignmentsSn.docs.map((d) => d.data());
  const questions = questionsSn.docs.map((d) => d.data());
  const claims = claimsSn.docs.map((d) => d.data());
  const llmCalls = llmSn.docs.map((d) => d.data());
  const synthesis = synthSn.exists ? synthSn.data() : null;
  const decisions = decisionsSn.docs.map((d) => d.data());

  // Operational metrics
  const startTs = investigation.startedAt || investigation.createdAt;
  const endTs = investigation.completedAt || investigation.updatedAt;
  const durationMs = startTs && endTs
    ? new Date(endTs.toDate?.() || endTs).getTime() - new Date(startTs.toDate?.() || startTs).getTime()
    : null;

  const totalQuestions = questions.length;
  const answeredQuestions = questions.filter((q) => q.status === "answered").length;
  const totalCost = llmCalls.reduce((s, c) => s + (Number(c.estimatedCostUsd) || 0), 0);
  const totalTokens = llmCalls.reduce((s, c) => s + (Number(c.totalTokens) || 0), 0);

  const specialistUtilization = {};
  for (const a of assignments) {
    const agent = a.agent || "unknown";
    if (!specialistUtilization[agent]) specialistUtilization[agent] = { total: 0, complete: 0, failed: 0, findings: 0 };
    specialistUtilization[agent].total++;
    if (a.status === "complete") specialistUtilization[agent].complete++;
    if (a.status === "failed") specialistUtilization[agent].failed++;
  }
  for (const f of findings) {
    const agent = f.agent || "unknown";
    if (specialistUtilization[agent]) specialistUtilization[agent].findings++;
  }

  // Challenge metrics
  let challengeSessions = 0;
  let challengePassed = 0;
  let recommendationsAccepted = 0;
  let recommendationsRejected = 0;
  try {
    const csSnap = await db()
      .collection("investigations").doc(investigationId)
      .collection("intelligence").doc("challengeSessions")
      .collection("sessions").get();
    challengeSessions = csSnap.size;
    challengePassed = csSnap.docs.filter((d) => d.data().result?.passed === true).length;
  } catch (_) {}
  try {
    const recSnap = await db()
      .collection("investigations").doc(investigationId)
      .collection("intelligence").doc("recommendationHistory")
      .collection("entries").get();
    for (const d of recSnap.docs) {
      const r = d.data();
      if (r.executionResult?.executed) recommendationsAccepted++;
      else if (r.validation?.valid === false) recommendationsRejected++;
    }
  } catch (_) {}

  // Confidence improvement
  let initialConfidence = null;
  let finalConfidence = null;
  const synSecConf = synthesis?.sectionConfidence || {};
  finalConfidence = synSecConf.overall?.score || null;

  const session = {
    investigationId,
    status: investigation.status,
    durationMs,
    depth: investigation.investigationDepth || 0,
    questionsGenerated: totalQuestions,
    questionsAnswered: answeredQuestions,
    questionResolutionRate: totalQuestions > 0 ? answeredQuestions / totalQuestions : null,
    specialistUtilization,
    totalFindings: findings.length,
    totalClaims: claims.length,
    confirmedClaims: claims.filter((c) => c.status === "confirmed").length,
    reportRevisions: investigation.reportRevision || 1,
    totalDecisions: decisions.length,
    challengeSessions,
    challengePassed,
    challengeSuccessRate: challengeSessions > 0 ? challengePassed / challengeSessions : null,
    recommendationsAccepted,
    recommendationsRejected,
    recommendationAcceptanceRate: (recommendationsAccepted + recommendationsRejected) > 0
      ? recommendationsAccepted / (recommendationsAccepted + recommendationsRejected) : null,
    initialConfidence,
    finalConfidence,
    confidenceDelta: initialConfidence != null && finalConfidence != null ? finalConfidence - initialConfidence : null,
    totalCostUsd: Math.round(totalCost * 10000) / 10000,
    totalTokens,
    llmCallCount: llmCalls.length,
    startedAt: startTs ? FieldValue.serverTimestamp() : null,
    completedAt: FieldValue.serverTimestamp()
  };

  await db()
    .collection("investigationSessions")
    .doc(investigationId)
    .set(session, { merge: true });

  await db()
    .collection("investigations").doc(investigationId)
    .collection("intelligence").doc("investigationSession")
    .set(session, { merge: true });

  logger.info("INVESTIGATION_SESSION_RECORDED", {
    investigationId,
    durationMs,
    findings: findings.length,
    claims: claims.length,
    challengeSessions,
    cost: session.totalCostUsd
  });

  return session;
}

async function getSession(investigationId) {
  const doc = await db()
    .collection("investigationSessions")
    .doc(investigationId)
    .get();
  return doc.exists ? doc.data() : null;
}

async function getRecentSessions(userId, limit = 20) {
  const snap = await db()
    .collection("investigationSessions")
    .orderBy("completedAt", "desc")
    .limit(limit)
    .get();
  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getSessionMetrics(investigationId) {
  const session = await getSession(investigationId);
  if (!session) return null;
  return {
    duration: session.durationMs,
    questionResolution: session.questionResolutionRate,
    specialistCount: Object.keys(session.specialistUtilization || {}).length,
    findingsPerSpecialist: (() => {
      const u = session.specialistUtilization || {};
      return Object.fromEntries(Object.entries(u).map(([k, v]) => [k, v.findings || 0]));
    })(),
    claimDensity: session.totalFindings > 0 ? session.totalClaims / session.totalFindings : null,
    challengeSuccessRate: session.challengeSuccessRate,
    recommendationAcceptanceRate: session.recommendationAcceptanceRate,
    costPerFinding: session.totalFindings > 0 ? session.totalCostUsd / session.totalFindings : null,
    confidenceDelta: session.confidenceDelta
  };
}

module.exports = {
  recordSession,
  getSession,
  getRecentSessions,
  getSessionMetrics
};
