const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

/**
 * Publish a recommendation from a specialist.
 *
 * @param {string} investigationId
 * @param {Object} recommendation
 * @param {string} recommendation.specialist - The specialist agent ID (e.g. "smith", "watson")
 * @param {string} recommendation.type - Recommendation type ("deepen", "explore", "resolve", "corroborate")
 * @param {string} recommendation.targetDomain - Domain this applies to (timeline, identity, etc.)
 * @param {string} recommendation.description - Human-readable recommendation
 * @param {string} [recommendation.rationale] - Why this work is recommended
 * @param {number} [recommendation.expectedValue=0.5] - Expected investigative value 0-1
 * @param {number} [recommendation.estimatedCost=0.5] - Estimated computational cost 0-1
 * @param {string} [recommendation.suggestedQuestion] - A specific question to investigate
 * @param {string[]} [recommendation.evidenceIds=[]] - Related evidence
 * @param {Object} [recommendation.metadata={}] - Additional metadata
 */
async function publishRecommendation(investigationId, recommendation) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("specialistRecommendations")
    .collection("items")
    .doc();

  const doc = {
    recommendationId: ref.id,
    specialist: recommendation.specialist || "unknown",
    type: recommendation.type || "explore",
    targetDomain: recommendation.targetDomain || "overall",
    description: recommendation.description || "",
    rationale: recommendation.rationale || "",
    expectedValue: Math.max(0, Math.min(1, recommendation.expectedValue || 0.5)),
    estimatedCost: Math.max(0, Math.min(1, recommendation.estimatedCost || 0.5)),
    suggestedQuestion: recommendation.suggestedQuestion || null,
    evidenceIds: recommendation.evidenceIds || [],
    metadata: recommendation.metadata || {},
    status: "active",
    priorityInfluence: 0,
    createdAt: FieldValue.serverTimestamp()
  };

  await ref.set(doc);
  logger.info("SPECIALIST_RECOMMENDATION", {
    investigationId,
    specialist: doc.specialist,
    type: doc.type,
    targetDomain: doc.targetDomain
  });

  return doc;
}

/**
 * Get all active specialist recommendations for an investigation.
 * Sorted by expected value descending (highest value first).
 */
async function getActiveRecommendations(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("specialistRecommendations")
    .collection("items")
    .where("status", "==", "active")
    .orderBy("expectedValue", "desc")
    .get();

  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/**
 * Get recommendations from a specific specialist.
 */
async function getSpecialistRecommendations(investigationId, specialist) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("specialistRecommendations")
    .collection("items")
    .where("specialist", "==", specialist)
    .where("status", "==", "active")
    .orderBy("expectedValue", "desc")
    .get();

  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/**
 * Mark a recommendation as resolved (investigated).
 */
async function resolveRecommendation(investigationId, recommendationId) {
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("specialistRecommendations")
    .collection("items")
    .doc(recommendationId)
    .update({
      status: "resolved",
      resolvedAt: FieldValue.serverTimestamp()
    });
}

/**
 * Mark a recommendation as deferred.
 */
async function deferRecommendation(investigationId, recommendationId, reason) {
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("specialistRecommendations")
    .collection("items")
    .doc(recommendationId)
    .update({
      status: "deferred",
      deferralReason: reason || "Deferred by priority engine",
      deferredAt: FieldValue.serverTimestamp()
    });
}

/**
 * Calculate priority influence from specialist recommendations.
 * Returns a map of domain → influence boost (0-1).
 */
async function calculateRecommendationInfluence(investigationId, domainConfidence) {
  const recommendations = await getActiveRecommendations(investigationId);
  if (recommendations.length === 0) return {};

  const domainInfluence = {};
  for (const rec of recommendations) {
    const domain = rec.targetDomain || "overall";
    const currentConf = domainConfidence[domain]?.score;
    const confidenceGap = currentConf != null ? 1 - currentConf : 0.5;

    // Influence = expectedValue * confidenceGap / estimatedCost
    const costFactor = rec.estimatedCost > 0 ? (1 / rec.estimatedCost) : 1;
    const influence = Math.min(1, rec.expectedValue * confidenceGap * costFactor * 0.5);

    domainInfluence[domain] = Math.max(domainInfluence[domain] || 0, influence);
  }

  return domainInfluence;
}

/**
 * Integrate specialist recommendations into question priority scoring.
 * Called during reprioritization to boost questions in domains with strong recommendations.
 */
async function integrateRecommendationsIntoPriorities(investigationId) {
  const domainConfSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("domainConfidence")
    .get();
  const domainConfidence = domainConfSnap.exists ? (domainConfSnap.data().domains || {}) : {};

  const influence = await calculateRecommendationInfluence(investigationId, domainConfidence);

  const questionsSnap = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("questions")
    .where("status", "==", "unanswered")
    .get();

  for (const doc of questionsSnap.docs) {
    const q = doc.data();
    const domain = q.category || "overall";
    const domainBoost = influence[domain] || 0;

    if (domainBoost > 0) {
      const currentScore = q.priorityScore || 0.5;
      const boostedScore = Math.min(1, currentScore + domainBoost * 0.1);

      await doc.ref.update({
        priorityScore: boostedScore,
        priorityFactors: {
          ...(q.priorityFactors || {}),
          specialistRecommendationBoost: Math.round(domainBoost * 100) / 100
        },
        priorityExplanation: q.priorityExplanation
          ? `${q.priorityExplanation}. Specialist recommendation boosts domain "${domain}".`
          : `Specialist recommendation for "${domain}" domain increased priority.`,
        priorityUpdatedAt: FieldValue.serverTimestamp()
      });

      logger.info("RECOMMENDATION_INFLUENCED_PRIORITY", {
        investigationId,
        questionId: q.questionId || doc.id,
        domain,
        boost: domainBoost
      });
    }
  }
}

module.exports = {
  publishRecommendation,
  getActiveRecommendations,
  getSpecialistRecommendations,
  resolveRecommendation,
  deferRecommendation,
  calculateRecommendationInfluence,
  integrateRecommendationsIntoPriorities
};
