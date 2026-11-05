const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");

const challengeQueue = require("./challengeQueue");
const deterministicAnalysis = require("./deterministicAnalysis");
const impactAnalysis = require("./impactAnalysis");
const alternativeHypothesis = require("./alternativeHypothesis");
const assumptionDetection = require("./assumptionDetection");
const reasoningSpecialist = require("./reasoningSpecialist");
const recommendationValidator = require("./recommendationValidator");

function db() {
  return getFirestore();
}

/**
 * Run a full challenge session on a single claim.
 * 1. Deterministic analysis
 * 2. Challenge queue check
 * 3. Alternative hypotheses (deterministic)
 * 4. Assumption detection (deterministic)
 * 5. Semantic reasoning (LLM, for high-priority claims)
 * 6. Recommendation validation
 * 7. Execute validated recommendations
 * 8. Record results
 */
async function challengeClaim(investigationId, claimId, options = {}) {
  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) {
    return { challenged: false, error: "Claim not found" };
  }

  logger.info("CHALLENGE_SESSION_START", { investigationId, claimId });

  // Mark as challenging in queue
  await challengeQueue.markChallengeStarted(investigationId, claimId);

  // Phase 1: Deterministic analysis
  const analysis = await deterministicAnalysis.getAnalysisSummary(investigationId, claimId);
  const contradictions = await deterministicAnalysis.detectContradictions(investigationId, claimId);
  const provenance = await deterministicAnalysis.validateProvenance(investigationId, claimId);

  // Phase 2: Alternative hypotheses (deterministic)
  const hypotheses = await alternativeHypothesis.generateDeterministicHypotheses(investigationId, claim);
  await alternativeHypothesis.recordHypotheses(investigationId, claimId, hypotheses);

  // Phase 3: Assumption detection (deterministic)
  const assumptions = await assumptionDetection.detectDeterministicAssumptions(investigationId, claim);
  await assumptionDetection.recordAssumptions(investigationId, claimId, assumptions);

  // Phase 4: Decision — is semantic reasoning warranted?
  const queueEntry = await challengeQueue.getChallengeQueue(investigationId, { status: "challenging", limit: 1 });
  const priority = queueEntry.length > 0 ? queueEntry[0].priority : 0;
  const shouldReason = priority >= (options.minPriorityForReasoning ?? 0.4);

  let reasoning = null;
  if (shouldReason) {
    reasoning = await reasoningSpecialist.reasonAboutClaim(investigationId, claim, {
      findings: options.findings || [],
      evidence: options.evidence || []
    });

    // Phase 5: Validate and execute recommendation
    if (reasoning.combinedRecommendation) {
      const validation = await recommendationValidator.validateRecommendation(
        investigationId, claimId, reasoning.combinedRecommendation
      );

      const executionResult = await recommendationValidator.executeValidatedRecommendation(
        investigationId, claimId, reasoning.combinedRecommendation, validation
      );

      await recommendationValidator.recordRecommendation(
        investigationId, claimId, reasoning.combinedRecommendation, validation, executionResult
      );

      reasoning.validation = validation;
      reasoning.executionResult = executionResult;
    }
  }

  // Phase 6: Impact analysis
  const impact = await impactAnalysis.estimateClaimImpact(investigationId, claimId, {});

  // Phase 7: Mark complete
  const result = {
    challenged: true,
    claimId,
    passed: provenance.valid || assumptions.length === 0,
    analysis,
    contradictions: contradictions.length,
    hypothesisCount: hypotheses.length,
    assumptionCount: assumptions.length,
    hadSemanticReasoning: shouldReason,
    hadRecommendation: !!reasoning?.combinedRecommendation,
    recommendationExecuted: reasoning?.executionResult?.executed || false,
    downstreamCount: impact?.downstreamClaimCount || 0,
    reasoning,
    impact
  };

  await challengeQueue.markChallengeComplete(investigationId, claimId, result);
  await recordChallengeSession(investigationId, claimId, result);

  logger.info("CHALLENGE_SESSION_COMPLETE", {
    investigationId,
    claimId,
    hypotheses: hypotheses.length,
    assumptions: assumptions.length,
    hadSemantic: shouldReason,
    executed: result.recommendationExecuted
  });

  return result;
}

/**
 * Run challenge sessions on all claims in the queue, ordered by priority.
 */
async function processChallengeQueue(investigationId, options = {}) {
  const maxSessions = options.maxSessions || 5;
  const results = [];

  for (let i = 0; i < maxSessions; i++) {
    const next = await challengeQueue.getNextClaimForChallenge(investigationId);
    if (!next) break;
    const result = await challengeClaim(investigationId, next.claimId, options);
    results.push(result);
  }

  logger.info("CHALLENGE_QUEUE_PROCESSED", {
    investigationId,
    sessionsRun: results.length,
    maxSessions
  });

  return results;
}

/**
 * Full stress test — comprehensive challenge of a single claim.
 * Generates alternative hypotheses, tests assumptions, runs reasoning,
 * analyzes contradictions, and produces a validated recommendation.
 */
async function stressTestClaim(investigationId, claimId, options = {}) {
  const ce = require("./claimEngine");
  const claim = await ce.getClaim(investigationId, claimId);
  if (!claim) return { stressTested: false, error: "Claim not found" };

  logger.info("STRESS_TEST_START", { investigationId, claimId });

  // Enqueue first to ensure tracking
  await challengeQueue.enqueueClaim(investigationId, claim);

  // Full challenge session
  const challengeResult = await challengeClaim(investigationId, claimId, {
    ...options,
    minPriorityForReasoning: 0
  });

  // Additional: detect circular dependencies across the graph
  const circularDeps = await deterministicAnalysis.detectCircularDependencies(investigationId);

  // Additional: find orphaned claims
  const orphans = await deterministicAnalysis.detectOrphanClaims(investigationId);

  const stressResult = {
    stressTested: true,
    claimId,
    statement: (claim.statement || "").slice(0, 200),
    originalConfidence: claim.confidence,
    originalStatus: claim.status,
    challenge: challengeResult,
    circularDependencies: circularDeps,
    orphanClaims: orphans,
    stressTestComplete: true,
    stressTestedAt: new Date().toISOString()
  };

  await recordStressTest(investigationId, claimId, stressResult);

  logger.info("STRESS_TEST_COMPLETE", {
    investigationId,
    claimId,
    passed: challengeResult.passed
  });

  return stressResult;
}

/**
 * Initialize the challenge engine for an investigation.
 * Loads all claims into the challenge queue and performs initial analysis.
 */
async function initializeChallengeEngine(investigationId) {
  logger.info("CHALLENGE_ENGINE_INIT", { investigationId });

  // Rebuild queue from existing claims
  const queueResults = await challengeQueue.rebuildQueue(investigationId);

  // Check for circular dependencies
  const circularDeps = await deterministicAnalysis.detectCircularDependencies(investigationId);

  // Find orphan claims
  const orphans = await deterministicAnalysis.detectOrphanClaims(investigationId);

  const result = {
    initialized: true,
    investigationId,
    claimsEnqueued: queueResults.length,
    circularDependencyCount: circularDeps.length,
    orphanClaimCount: orphans.length,
    initializedAt: new Date().toISOString()
  };

  // Store initialization result
  await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("challengeEngine")
    .set(result, { merge: true });

  // Record warning for circular deps
  if (circularDeps.length > 0) {
    logger.warn("CIRCULAR_DEPENDENCIES_DETECTED", {
      investigationId,
      count: circularDeps.length,
      paths: circularDeps.map((d) => d.description).join("; ")
    });
  }

  return result;
}

async function recordChallengeSession(investigationId, claimId, result) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("challengeSessions")
    .collection("sessions")
    .doc();

  await ref.set({
    sessionId: ref.id,
    claimId,
    result,
    createdAt: FieldValue.serverTimestamp()
  });
}

async function recordStressTest(investigationId, claimId, result) {
  const ref = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("stressTests")
    .collection("tests")
    .doc();

  await ref.set({
    testId: ref.id,
    claimId,
    result,
    createdAt: FieldValue.serverTimestamp()
  });
}

async function getChallengeSessions(investigationId, claimId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("challengeSessions")
    .collection("sessions")
    .where("claimId", "==", claimId)
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getStressTests(investigationId) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("intelligence")
    .doc("stressTests")
    .collection("tests")
    .orderBy("createdAt", "desc")
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

async function getEngineStatus(investigationId) {
  const [engineSnap, queueStats, analysisSnap, sessionSnap, stressSnap] = await Promise.all([
    db().collection("investigations").doc(investigationId).collection("intelligence").doc("challengeEngine").get(),
    challengeQueue.getChallengeQueueStats(investigationId),
    db().collection("investigations").doc(investigationId).collection("intelligence").doc("challengeSessions").collection("sessions").get(),
    db().collection("investigations").doc(investigationId).collection("intelligence").doc("stressTests").collection("tests").get()
  ]);

  return {
    engine: engineSnap.exists ? engineSnap.data() : { initialized: false },
    queue: queueStats,
    totalSessions: sessionSnap.size,
    totalStressTests: stressSnap.size
  };
}

module.exports = {
  challengeClaim,
  processChallengeQueue,
  stressTestClaim,
  initializeChallengeEngine,
  getChallengeSessions,
  getStressTests,
  getEngineStatus
};
