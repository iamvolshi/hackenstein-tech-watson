/**
 * COST BOSS — Request Normalizer
 *
 * Validates and normalizes incoming routing requests.
 * Supports both simple string and structured object forms.
 */

const VALID_CAPABILITIES = ["fast", "balanced", "reasoning"];
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  normalizeSpecialistId
} = require("../specialistIdentity");
const VALID_AGENTS = ["sherlock", "smith", EVIDENCE_ASSOCIATION_SPECIALIST_ID, "watson"];
const VALID_PRIORITIES = ["low", "normal", "high", "critical"];

/**
 * Normalize a routing request to a canonical structured form.
 *
 * @param {string|Object} request - capability string or request object.
 * @returns {Object} normalized request.
 * @throws {Error} if capability is invalid.
 */
function normalizeRequest(request) {
  // Simple string form
  if (typeof request === "string") {
    if (!VALID_CAPABILITIES.includes(request)) {
      throw new Error(
        `COST_BOSS: unknown capability "${request}". Valid: ${VALID_CAPABILITIES.join(", ")}`
      );
    }
    return {
      capability: request,
      purpose: "unspecified",
      agent: "unknown",
      allowFallback: true,
      priority: "normal"
    };
  }

  // Structured object form
  if (!request || typeof request !== "object" || Array.isArray(request)) {
    throw new Error("COST_BOSS: request must be a capability string or a structured object.");
  }

  const capability = request.capability;
  if (!capability || !VALID_CAPABILITIES.includes(capability)) {
    throw new Error(
      `COST_BOSS: unknown capability "${capability}". Valid: ${VALID_CAPABILITIES.join(", ")}`
    );
  }

  const requestedAgent = request.agent || "unknown";
  const agent = requestedAgent === "unknown" ? "unknown" : normalizeSpecialistId(requestedAgent);
  if (agent !== "unknown" && !VALID_AGENTS.includes(agent)) {
    throw new Error(`COST_BOSS: unknown agent "${agent}". Valid: ${VALID_AGENTS.join(", ")}`);
  }

  const priority = request.priority || "normal";
  if (!VALID_PRIORITIES.includes(priority)) {
    throw new Error(`COST_BOSS: invalid priority "${priority}". Valid: ${VALID_PRIORITIES.join(", ")}`);
  }

  return {
    capability,
    purpose: request.purpose || "unspecified",
    agent,
    investigationId: request.investigationId || null,
    taskId: request.taskId || null,
    maxLatencyMs: typeof request.maxLatencyMs === "number" ? request.maxLatencyMs : null,
    maxCostUsd: typeof request.maxCostUsd === "number" ? request.maxCostUsd : null,
    allowFallback: request.allowFallback !== false,
    requiredContextTokens: typeof request.requiredContextTokens === "number" ? request.requiredContextTokens : null,
    priority
  };
}

module.exports = { normalizeRequest, VALID_CAPABILITIES, VALID_AGENTS, VALID_PRIORITIES };
