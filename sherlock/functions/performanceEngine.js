const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

const investigationSession = require("./investigationSession");
const specialistPerformance = require("./specialistPerformance");
const strategyAnalytics = require("./strategyAnalytics");
const learningEngine = require("./learningEngine");
const trustMetrics = require("./trustMetrics");
const explainabilityEngine = require("./explainabilityEngine");

async function recordAll(investigationId) {
  logger.info("PERFORMANCE_ENGINE_RECORD_ALL", { investigationId });

  const results = {};

  try {
    const session = await investigationSession.recordSession(investigationId);
    results.session = session;
  } catch (err) {
    logger.warn("SESSION_RECORD_FAILED", { investigationId, error: err.message });
  }

  try {
    const spec = await specialistPerformance.recordSpecialistMetrics(investigationId);
    results.specialistMetrics = spec;
  } catch (err) {
    logger.warn("SPECIALIST_METRICS_FAILED", { investigationId, error: err.message });
  }

  try {
    const strategy = await strategyAnalytics.recordStrategy(investigationId);
    results.strategy = strategy;
  } catch (err) {
    logger.warn("STRATEGY_RECORD_FAILED", { investigationId, error: err.message });
  }

  try {
    const trust = await trustMetrics.computeTrustMetrics(investigationId);
    results.trust = trust;
  } catch (err) {
    logger.warn("TRUST_METRICS_FAILED", { investigationId, error: err.message });
  }

  logger.info("PERFORMANCE_ENGINE_RECORD_COMPLETE", {
    investigationId,
    hasSession: !!results.session,
    hasSpecialistMetrics: !!results.specialistMetrics,
    hasStrategy: !!results.strategy,
    hasTrust: !!results.trust
  });

  return results;
}

async function generateRecommendations(userId) {
  return learningEngine.generateLearningRecommendations(userId);
}

async function getDashboard(investigationId) {
  const [session, specMetrics, strategy, trust] = await Promise.all([
    investigationSession.getSession(investigationId),
    specialistPerformance.getInvestigationSpecialistMetrics(investigationId),
    strategyAnalytics.getInvestigationStrategy(investigationId),
    trustMetrics.getTrustMetrics(investigationId)
  ]);

  return {
    session,
    specialistMetrics: specMetrics,
    strategy,
    trust
  };
}

async function getCrossInvestigationInsights(userId) {
  const [recentSessions, allSpecPerf, strategyComparison, trustComparison, recommendations] = await Promise.all([
    investigationSession.getRecentSessions(userId),
    specialistPerformance.getAllSpecialistPerformance(),
    strategyAnalytics.compareStrategies(userId),
    trustMetrics.compareTrustAcrossInvestigations(userId),
    learningEngine.getLearningRecommendations(userId)
  ]);

  return {
    recentSessions,
    specialistPerformance: allSpecPerf,
    strategyAnalytics: strategyComparison,
    trustComparison,
    learningRecommendations: recommendations
  };
}

module.exports = {
  recordAll,
  generateRecommendations,
  getDashboard,
  getCrossInvestigationInsights,
  // Sub-module re-exports for direct access
  investigationSession,
  specialistPerformance,
  strategyAnalytics,
  learningEngine,
  trustMetrics,
  explainabilityEngine
};
