const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

function db() {
  return getFirestore();
}

const RECOMMENDATION_TYPES = Object.freeze([
  "routing_priority",
  "specialist_sequencing",
  "challenge_threshold",
  "confidence_calibration",
  "question_prioritization",
  "strategy_pattern"
]);

async function generateLearningRecommendations(userId) {
  const recommendations = [];

  // 1. Analyze specialist routing effectiveness
  const specPerfSn = await db().collection("specialistPerformance").get();
  const specialistData = [];
  for (const doc of specPerfSn.docs) {
    const sessionsSn = await doc.ref.collection("sessions")
      .orderBy("recordedAt", "desc")
      .limit(20)
      .get();
    const sessions = sessionsSn.docs.map((d) => d.data());
    if (sessions.length === 0) continue;

    const totalComplete = sessions.reduce((s, x) => s + (x.assignmentsComplete || 0), 0);
    const totalAssignments = sessions.reduce((s, x) => s + (x.assignmentsTotal || 0), 0);
    const totalFindings = sessions.reduce((s, x) => s + (x.findingsProduced || 0), 0);
    specialistData.push({
      agent: doc.id,
      completionRate: totalAssignments > 0 ? totalComplete / totalAssignments : 0,
      totalSessions: sessions.length,
      averageFindings: sessions.length > 0 ? totalFindings / sessions.length : 0
    });
  }

  // Routing recommendation: boost specialists with high completion + finding rates
  const topSpecialists = specialistData
    .filter((s) => s.totalSessions >= 2)
    .sort((a, b) => (b.completionRate * 0.6 + b.averageFindings * 0.4) - (a.completionRate * 0.6 + a.averageFindings * 0.4));

  if (topSpecialists.length > 0 && topSpecialists[0].completionRate > 0.8) {
    recommendations.push({
      type: "routing_priority",
      target: topSpecialists[0].agent,
      description: `${topSpecialists[0].agent} shows ${(topSpecialists[0].completionRate * 100).toFixed(0)}% completion rate across ${topSpecialists[0].totalSessions} investigations with ${topSpecialists[0].averageFindings.toFixed(1)} average findings. Consider increasing routing priority.`,
      confidence: Math.min(topSpecialists[0].completionRate, 0.95),
      data: topSpecialists[0],
      category: "routing"
    });
  }

  // 2. Analyze challenge effectiveness
  const challengeSessionsSn = await db().collection("investigationSessions")
    .orderBy("completedAt", "desc")
    .limit(20)
    .get();
  const sessions = challengeSessionsSn.docs.map((d) => d.data());
  const sessionsWithChallenges = sessions.filter((s) => (s.challengeSessions || 0) > 0);

  if (sessionsWithChallenges.length > 0) {
    const avgSuccess = sessionsWithChallenges.reduce((sum, s) => sum + (s.challengeSuccessRate || 0), 0) / sessionsWithChallenges.length;

    if (avgSuccess > 0.9) {
      // Challenge threshold may be too permissive — claims passing too easily
      recommendations.push({
        type: "challenge_threshold",
        target: "challengeQueue",
        description: `Challenge success rate is ${(avgSuccess * 100).toFixed(0)}% across ${sessionsWithChallenges.length} investigations. Consider increasing the minimum priority threshold for semantic reasoning to focus on harder claims.`,
        confidence: Math.min(avgSuccess, 0.85),
        data: { averageSuccessRate: avgSuccess, sessionCount: sessionsWithChallenges.length },
        category: "challenge"
      });
    } else if (avgSuccess < 0.4) {
      recommendations.push({
        type: "challenge_threshold",
        target: "challengeQueue",
        description: `Challenge success rate is ${(avgSuccess * 100).toFixed(0)}%. Consider reviewing deterministic analysis — many claims may need stronger evidence before being accepted.`,
        confidence: 0.7,
        data: { averageSuccessRate: avgSuccess, sessionCount: sessionsWithChallenges.length },
        category: "challenge"
      });
    }
  }

  // 3. Strategy pattern analysis
  const strategiesSn = await db().collection("investigationStrategies")
    .orderBy("completedAt", "desc")
    .limit(30)
    .get();
  const strategies = strategiesSn.docs.map((d) => d.data());

  if (strategies.length >= 3) {
    const patternMap = {};
    for (const s of strategies) {
      const key = (s.uniqueTypes || []).sort().join("→");
      if (!patternMap[key]) patternMap[key] = { count: 0, totalConfidence: 0, totalFindings: 0 };
      patternMap[key].count++;
      patternMap[key].totalConfidence += s.averageFindingConfidence || 0;
      patternMap[key].totalFindings += s.findingsProduced || 0;
    }

    const bestPattern = Object.entries(patternMap)
      .map(([key, data]) => ({
        pattern: key,
        count: data.count,
        avgConfidence: data.count > 0 ? data.totalConfidence / data.count : 0,
        avgFindings: data.count > 0 ? data.totalFindings / data.count : 0
      }))
      .sort((a, b) => b.avgConfidence - a.avgConfidence)[0];

    if (bestPattern && bestPattern.count >= 2) {
      recommendations.push({
        type: "strategy_pattern",
        target: "investigationStrategy",
        description: `The specialist sequence "${bestPattern.pattern}" produces average confidence of ${(bestPattern.avgConfidence * 100).toFixed(0)}% across ${bestPattern.count} investigations. Consider recommending this as the default strategy.`,
        confidence: Math.min(bestPattern.avgConfidence, 0.85),
        data: bestPattern,
        category: "strategy"
      });
    }
  }

  // 4. Recommendation acceptance quality
  const recEntriesSn = await db()
    .collectionGroup("entries")
    .where("createdAt", ">=", new Date(Date.now() - 30 * 24 * 60 * 60 * 1000))
    .get();
  const recEntries = recEntriesSn.docs.map((d) => d.data());
  const accepted = recEntries.filter((r) => r.executionResult?.executed === true).length;
  const rejected = recEntries.filter((r) => r.validation?.valid === false).length;
  const total = accepted + rejected;

  if (total >= 5) {
    const acceptanceRate = accepted / total;
    const recType = acceptanceRate < 0.4 ? "decrease" : acceptanceRate > 0.8 ? "increase" : null;
    if (recType) {
      recommendations.push({
        type: "confidence_calibration",
        target: "recommendationValidator",
        description: `Recommendation acceptance rate is ${(acceptanceRate * 100).toFixed(0)}% (${accepted}/${total}). Recommendations may be too ${recType === "decrease" ? "aggressive" : "conservative"}. Review validation thresholds.`,
        confidence: 0.6,
        data: { accepted, rejected, total, acceptanceRate },
        category: "recommendation"
      });
    }
  }

  // Store recommendations
  for (const rec of recommendations) {
    await db().collection("learningRecommendations").add({
      ...rec,
      userId,
      generatedAt: FieldValue.serverTimestamp(),
      status: "active"
    });
  }

  logger.info("LEARNING_RECOMMENDATIONS_GENERATED", {
    userId,
    count: recommendations.length
  });

  return recommendations;
}

async function getLearningRecommendations(userId, status = "active") {
  const snap = await db()
    .collection("learningRecommendations")
    .where("userId", "==", userId)
    .where("status", "==", status)
    .orderBy("generatedAt", "desc")
    .get();
  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function dismissRecommendation(recommendationId) {
  await db().collection("learningRecommendations").doc(recommendationId).update({
    status: "dismissed",
    dismissedAt: FieldValue.serverTimestamp()
  });
}

module.exports = {
  generateLearningRecommendations,
  getLearningRecommendations,
  dismissRecommendation,
  RECOMMENDATION_TYPES
};
