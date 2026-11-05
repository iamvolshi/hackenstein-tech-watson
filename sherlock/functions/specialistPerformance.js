const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

const SPECIALIST_PERFORMANCE_COLLECTION = "specialistPerformance";

async function recordSpecialistMetrics(investigationId) {
  const [findingsSn, assignmentsSn, claimsSn] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("assignments").get(),
    db().collection("investigations").doc(investigationId).collection("claims").get()
  ]);

  const findings = findingsSn.docs.map((d) => d.data());
  const assignments = assignmentsSn.docs.map((d) => d.data());
  const claims = claimsSn.docs.map((d) => d.data());

  const bySpecialist = {};

  for (const a of assignments) {
    const agent = a.agent || "unknown";
    if (!bySpecialist[agent]) {
      bySpecialist[agent] = { agent, assignmentsTotal: 0, assignmentsComplete: 0, assignmentsFailed: 0, totalDurationMs: 0, findingsProduced: 0, findingsReused: 0, claimsSupported: 0 };
    }
    bySpecialist[agent].assignmentsTotal++;
    if (a.status === "complete") bySpecialist[agent].assignmentsComplete++;
    if (a.status === "failed") bySpecialist[agent].assignmentsFailed++;
  }

  for (const f of findings) {
    const agent = f.agent || "unknown";
    if (!bySpecialist[agent]) continue;
    bySpecialist[agent].findingsProduced++;
  }

  for (const c of claims) {
    for (const s of (c.specialists || [])) {
      if (!bySpecialist[s]) continue;
      bySpecialist[s].claimsSupported++;
    }
  }

  const results = [];
  for (const [agent, metrics] of Object.entries(bySpecialist)) {
    metrics.investigationId = investigationId;
    metrics.recordedAt = FieldValue.serverTimestamp();

    // Aggregate into global specialist performance
    const globalRef = db().collection(SPECIALIST_PERFORMANCE_COLLECTION).doc(agent);
    await globalRef.set({
      agent,
      lastInvestigationId: investigationId,
      lastRecordedAt: FieldValue.serverTimestamp()
    }, { merge: true });

    // Push metrics to sub-collection
    await globalRef.collection("sessions").add(metrics);

    // Also store per-investigation
    await db()
      .collection("investigations").doc(investigationId)
      .collection("intelligence").doc("specialistPerformance")
      .collection("entries").doc(agent).set(metrics, { merge: true });

    results.push(metrics);
  }

  logger.info("SPECIALIST_METRICS_RECORDED", {
    investigationId,
    specialistCount: results.length
  });

  return results;
}

async function getSpecialistPerformance(agent) {
  const doc = await db().collection(SPECIALIST_PERFORMANCE_COLLECTION).doc(agent).get();
  if (!doc.exists) return null;
  const base = doc.data();

  const sessionsSn = await doc.ref.collection("sessions")
    .orderBy("recordedAt", "desc")
    .limit(50)
    .get();
  const sessions = sessionsSn.docs.map((d) => d.data());

  const totalAssignments = sessions.reduce((s, x) => s + (x.assignmentsTotal || 0), 0);
  const totalComplete = sessions.reduce((s, x) => s + (x.assignmentsComplete || 0), 0);
  const totalFindings = sessions.reduce((s, x) => s + (x.findingsProduced || 0), 0);
  const totalClaims = sessions.reduce((s, x) => s + (x.claimsSupported || 0), 0);

  return {
    agent,
    lastInvestigationId: base.lastInvestigationId,
    lastRecordedAt: base.lastRecordedAt,
    totalSessions: sessions.length,
    totalAssignments,
    totalComplete,
    totalFailed: sessions.reduce((s, x) => s + (x.assignmentsFailed || 0), 0),
    completionRate: totalAssignments > 0 ? totalComplete / totalAssignments : null,
    totalFindings,
    totalClaimsSupported: totalClaims,
    averageFindingsPerSession: sessions.length > 0 ? totalFindings / sessions.length : null,
    sessions
  };
}

async function getAllSpecialistPerformance() {
  const snap = await db().collection(SPECIALIST_PERFORMANCE_COLLECTION).get();
  const results = [];
  for (const doc of snap.docs) {
    const perf = await getSpecialistPerformance(doc.id);
    if (perf) results.push(perf);
  }
  return results.sort((a, b) => (b.totalSessions || 0) - (a.totalSessions || 0));
}

async function getInvestigationSpecialistMetrics(investigationId) {
  const snap = await db()
    .collection("investigations").doc(investigationId)
    .collection("intelligence").doc("specialistPerformance")
    .collection("entries").get();
  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

module.exports = {
  recordSpecialistMetrics,
  getSpecialistPerformance,
  getAllSpecialistPerformance,
  getInvestigationSpecialistMetrics
};
