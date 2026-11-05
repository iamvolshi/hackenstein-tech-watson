const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

/**
 * Record learning metrics when an investigation completes.
 * These metrics improve future prioritization and specialist routing.
 */
async function recordInvestigationMetrics(investigationId) {
  const investigation = await db()
    .collection("investigations")
    .doc(investigationId)
    .get()
    .then((d) => d.exists ? { id: d.id, ...d.data() } : null);

  if (!investigation) return null;

  const [findingsSnap, assignmentsSnap, questionsSnap, claimsSnap, llmCallsSnap] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("findings").get(),
    db().collection("investigations").doc(investigationId).collection("assignments").get(),
    db().collection("investigations").doc(investigationId).collection("questions").get(),
    db().collection("investigations").doc(investigationId).collection("claims").get(),
    db().collection("investigations").doc(investigationId).collection("llmCalls").get()
  ]);

  const findings = findingsSnap.docs.map((d) => d.data());
  const assignments = assignmentsSnap.docs.map((d) => d.data());
  const questions = questionsSnap.docs.map((d) => d.data());
  const claims = claimsSnap.docs.map((d) => d.data());
  const llmCalls = llmCallsSnap.docs.map((d) => d.data());

  // Specialist effectiveness: ratio of complete assignments per agent
  const specialistEffectiveness = {};
  for (const asgn of assignments) {
    const agent = asgn.agent || "unknown";
    if (!specialistEffectiveness[agent]) {
      specialistEffectiveness[agent] = { total: 0, complete: 0, failed: 0 };
    }
    specialistEffectiveness[agent].total++;
    if (asgn.status === "complete") specialistEffectiveness[agent].complete++;
    if (asgn.status === "failed") specialistEffectiveness[agent].failed++;
  }

  // Question resolution rate
  const totalQuestions = questions.length;
  const answeredQuestions = questions.filter((q) => q.status === "answered").length;

  // Claim creation rate
  const totalClaims = claims.length;
  const confirmedClaims = claims.filter((c) => c.status === "confirmed").length;

  // Contradiction resolution
  const contradictions = findings.filter((f) => f.contradictions && f.contradictions.length > 0).length;

  // Cost metrics
  const totalCost = llmCalls.reduce((sum, c) => sum + (Number(c.estimatedCostUsd) || 0), 0);
  const totalTokens = llmCalls.reduce((sum, c) => sum + (Number(c.totalTokens) || 0), 0);

  // Successful paths: which question categories led to confirmed claims?
  const successfulCategories = {};
  for (const claim of claims) {
    if (claim.status === "confirmed" && claim.domain) {
      successfulCategories[claim.domain] = (successfulCategories[claim.domain] || 0) + 1;
    }
  }

  const metrics = {
    investigationId,
    depth: investigation.investigationDepth || 0,
    duration: investigation.completedAt && investigation.startedAt
      ? (new Date(investigation.completedAt.toDate?.() || investigation.completedAt).getTime() -
         new Date(investigation.startedAt.toDate?.() || investigation.startedAt).getTime())
      : null,
    totalFindings: findings.length,
    totalAssignments: assignments.length,
    totalQuestions,
    answeredQuestions,
    questionResolutionRate: totalQuestions > 0 ? Math.round(answeredQuestions / totalQuestions * 100) / 100 : null,
    totalClaims,
    confirmedClaims,
    contradictionCount: contradictions,
    specialistEffectiveness,
    successfulCategories,
    totalCostUsd: Math.round(totalCost * 10000) / 10000,
    totalTokens,
    revisionCount: investigation.reportRevision || 1,
    completedAt: FieldValue.serverTimestamp()
  };

  // Store metrics
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("learningMetrics")
    .set(metrics, { merge: true });

  // Also store in a global learning collection for cross-investigation patterns
  await db()
    .collection("learningMetrics")
    .doc(investigationId)
    .set(metrics);

  logger.info("LEARNING_METRICS_RECORDED", {
    investigationId,
    totalClaims,
    questionResolutionRate: metrics.questionResolutionRate,
    specialistCount: Object.keys(specialistEffectiveness).length
  });

  return metrics;
}

/**
 * Get learning metrics for a specific investigation.
 */
async function getInvestigationMetrics(investigationId) {
  const doc = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("learningMetrics")
    .get();
  return doc.exists ? doc.data() : null;
}

/**
 * Get cross-investigation learning insights.
 * Analyzes patterns across all completed investigations to improve future ones.
 */
async function getLearningInsights(userId) {
  const metricsSnap = await db()
    .collection("learningMetrics")
    .where("completedAt", ">=", new Date(Date.now() - 90 * 24 * 60 * 60 * 1000)) // Last 90 days
    .get();

  const allMetrics = metricsSnap.docs.map((d) => d.data());
  if (allMetrics.length === 0) {
    return {
      totalInvestigations: 0,
      averageQuestionResolution: null,
      averageClaimRate: null,
      bestSpecialists: [],
      effectiveCategories: []
    };
  }

  // Aggregate specialist effectiveness
  const specialistAgg = {};
  for (const m of allMetrics) {
    for (const [agent, stats] of Object.entries(m.specialistEffectiveness || {})) {
      if (!specialistAgg[agent]) specialistAgg[agent] = { total: 0, complete: 0 };
      specialistAgg[agent].total += stats.total || 0;
      specialistAgg[agent].complete += stats.complete || 0;
    }
  }
  const bestSpecialists = Object.entries(specialistAgg)
    .map(([agent, stats]) => ({
      agent,
      effectiveness: stats.total > 0 ? stats.complete / stats.total : 0,
      total: stats.total
    }))
    .filter((s) => s.total > 0)
    .sort((a, b) => b.effectiveness - a.effectiveness);

  // Aggregate successful categories
  const categoryAgg = {};
  for (const m of allMetrics) {
    for (const [cat, count] of Object.entries(m.successfulCategories || {})) {
      categoryAgg[cat] = (categoryAgg[cat] || 0) + count;
    }
  }
  const effectiveCategories = Object.entries(categoryAgg)
    .map(([category, count]) => ({ category, count }))
    .sort((a, b) => b.count - a.count);

  const avgQuestionRes = allMetrics
    .filter((m) => m.questionResolutionRate != null)
    .reduce((sum, m, _, arr) => sum + m.questionResolutionRate / arr.length, 0);

  const avgClaimRate = allMetrics
    .filter((m) => m.totalClaims != null && m.totalFindings != null && m.totalFindings > 0)
    .reduce((sum, m, _, arr) => sum + (m.totalClaims / m.totalFindings) / arr.length, 0);

  return {
    totalInvestigations: allMetrics.length,
    averageQuestionResolution: Math.round(avgQuestionRes * 100) / 100,
    averageClaimRate: Math.round(avgClaimRate * 100) / 100,
    bestSpecialists: bestSpecialists.slice(0, 5),
    effectiveCategories: effectiveCategories.slice(0, 5)
  };
}

/**
 * Get learning-informed priority boost for a question category.
 * Uses past investigation success rates to inform current priority.
 */
async function getCategoryPriorityBoost(userId, category) {
  const insights = await getLearningInsights(userId);
  const catData = insights.effectiveCategories?.find((c) => c.category === category);
  if (!catData) return 0;
  return Math.min(catData.count / 10, 0.2); // Up to 0.2 boost
}

module.exports = {
  recordInvestigationMetrics,
  getInvestigationMetrics,
  getLearningInsights,
  getCategoryPriorityBoost
};
