/**
 * COST BOSS — Decision Telemetry
 *
 * Writes routing decisions to Firestore when an investigation ID is available.
 * Falls back to Firebase Functions logging only when no ID exists.
 */

const { logger } = require("firebase-functions");
const { Timestamp } = require("firebase-admin/firestore");

function getFirestore() {
  try {
    return require("firebase-admin").firestore();
  } catch {
    return null;
  }
}

/**
 * Record a routing decision.
 *
 * @param {Object} decision - the execution plan returned by decisionEngine.
 * @param {Object} normalized - the normalized request.
 */
async function recordDecision(decision, normalized) {
  const { investigationId, agent, purpose, taskId } = normalized;

  const doc = {
    decisionId: decision.decisionId,
    agent: agent || "unknown",
    purpose: purpose || "unspecified",
    taskId: taskId || null,
    capabilityRequested: decision.capabilityRequested,
    capabilitySelected: decision.capabilitySelected,
    strategy: decision.strategy,
    provider: decision.provider,
    model: decision.model,
    reasonCodes: decision.reasonCodes || [],
    fallbackModels: (decision.fallbackRoutes || []).map((r) => r.model),
    status: decision.strategy === "deny" ? "denied" : "selected",
    createdAt: Timestamp.now()
  };

  if (investigationId) {
    const db = getFirestore();
    if (db) {
      try {
        await db
          .collection("investigations")
          .doc(investigationId)
          .collection("costBossDecisions")
          .doc(decision.decisionId)
          .set(doc);
        return;
      } catch (err) {
        logger.warn("COST_BOSS_TELEMETRY_WRITE_FAILED", { error: err.message, decisionId: decision.decisionId });
      }
    }
  }

  // Fallback: log only
  logger.info("COST_BOSS_DECISION", doc);
}

module.exports = { recordDecision };
