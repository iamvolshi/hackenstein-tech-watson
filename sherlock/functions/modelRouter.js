/**
 * COST BOSS — Model Router (Public Interface)
 *
 * Entry point for all model routing in the SHERLOCK system.
 * No worker hardcodes a model name. No worker knows which provider is selected.
 *
 * Usage:
 *   resolve("balanced")                          // simple string (backward compat)
 *   resolve({ capability, purpose, agent, ... }) // structured request
 *
 * See functions/costBoss/ for the internal implementation modules.
 */

const { normalizeRequest, VALID_CAPABILITIES } = require("./costBoss/normalizeRequest");
const { decide } = require("./costBoss/decisionEngine");
const { recordDecision } = require("./costBoss/telemetry");

/**
 * Resolve a routing request to an execution plan.
 *
 * @param {string|Object} request - capability string or structured request object.
 * @returns {Object} execution plan with provider, model, temperature, maxOutputTokens, etc.
 */
function resolve(request) {
  const normalized = normalizeRequest(request);
  const decision = decide(normalized);
  if (request && typeof request === "object") {
    decision.observability = {
      investigationId: request.investigationId || null,
      specialist: request.agent || null,
      purpose: request.purpose || request.capability || null,
      promptIdentifier: request.promptIdentifier || request.promptVersion || request.purpose || null
    };
  }

  // Fire-and-forget telemetry — never blocks the caller
  recordDecision(decision, normalized).catch(() => {});

  return decision;
}

/**
 * Return just the model ID string (convenience for simple callers).
 */
function modelId(request) {
  return resolve(request).model;
}

/**
 * Return the full inventory of registered capabilities and their default models.
 */
function inventory() {
  const { CAPABILITY_ROUTES } = require("./costBoss/decisionEngine");
  return Object.entries(CAPABILITY_ROUTES).map(([name, route]) => ({
    capability: name,
    strategy: route.strategy,
    model: route.model,
    temperature: route.temperature,
    maxOutputTokens: route.maxOutputTokens,
    costTier: route.costTier
  }));
}

module.exports = { resolve, modelId, inventory, VALID_CAPABILITIES };
