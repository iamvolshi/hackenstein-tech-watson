/**
 * COST BOSS — Decision Engine
 *
 * Evaluates a normalized routing request and produces an execution plan.
 * Rule-based decisions only — no LLM calls.
 *
 * Rule order:
 *   1. Validate request
 *   2. Normalize defaults
 *   3. Check capability
 *   4. Check required context size
 *   5. Check max cost constraint
 *   6. Check latency constraint
 *   7. Check provider availability
 *   8. Select primary route
 *   9. Build fallback route if allowed
 *   10. Produce reason codes
 *   11. Record decision
 *   12. Return execution plan
 */

const { REASON_CODES } = require("./reasonCodes");
const { lookup, isAvailable } = require("./modelRegistry");

/* ------------------------------------------------------------------ */
/*  Capability → default strategy + params                            */
/* ------------------------------------------------------------------ */

const CAPABILITY_ROUTES = {

  fast: {
    strategy: "economy",
    temperature: 0.2,
    maxOutputTokens: 512,
    model: process.env.COST_BOSS_FAST_MODEL || "deepseek/deepseek-v4-flash:free",
    costTier: "low",
    avgLatencyMs: 800
  },

  balanced: {
    strategy: "single_model",
    temperature: 0.3,
    maxOutputTokens: 1024,
    model: process.env.COST_BOSS_BALANCED_MODEL || "deepseek/deepseek-v4-flash:free",
    costTier: "low",
    avgLatencyMs: 800
  },

  reasoning: {
    strategy: "reasoning",
    temperature: 0.1,
    maxOutputTokens: 2048,
    model: process.env.COST_BOSS_REASONING_MODEL || "nvidia/nemotron-3-super-120b-a12b:free",
    costTier: "low",
    avgLatencyMs: 2000
  }

};

/* ------------------------------------------------------------------ */
/*  Fallback chains                                                    */
/* ------------------------------------------------------------------ */

const FALLBACK_CHAINS = {
  fast: [
    { model: "nvidia/nemotron-3-super-120b-a12b:free", costTier: "low", avgLatencyMs: 2000 }
  ],
  balanced: [
    { model: "nvidia/nemotron-3-super-120b-a12b:free", costTier: "low", avgLatencyMs: 2000 }
  ],
  reasoning: [
    { model: "deepseek/deepseek-v4-flash:free", costTier: "low", avgLatencyMs: 800 }
  ]
};

/* ------------------------------------------------------------------ */
/*  Decision logic                                                     */
/* ------------------------------------------------------------------ */

function decide(normalized) {
  const reasonCodes = [];
  const { capability, allowFallback, maxLatencyMs, maxCostUsd, requiredContextTokens } = normalized;

  // 3. Check capability exists
  const primaryRoute = CAPABILITY_ROUTES[capability];
  if (!primaryRoute) {
    return buildDeny(reasonCodes, ["NO_VALID_ROUTE", "CAPABILITY_MATCH"], capability);
  }

  reasonCodes.push(REASON_CODES.CAPABILITY_MATCH);

  // 4. Check context requirement
  const modelMeta = lookup(primaryRoute.model);
  if (requiredContextTokens && modelMeta && modelMeta.contextWindow) {
    if (requiredContextTokens > modelMeta.contextWindow) {
      reasonCodes.push(REASON_CODES.CONTEXT_LIMIT_EXCEEDED);
      if (!allowFallback) {
        return buildEscalate(reasonCodes, capability);
      }
      const fallbackRoute = selectFallback(capability, { requiredContextTokens });
      if (fallbackRoute) {
        reasonCodes.push(REASON_CODES.FALLBACK_CONFIGURED);
        return buildPlan(normalized, fallbackRoute, capability, reasonCodes, "fallback");
      }
      return buildEscalate(reasonCodes, capability);
    }
    reasonCodes.push(REASON_CODES.CONTEXT_REQUIREMENT_MET);
  }

  // 5. Check cost constraint
  if (maxCostUsd != null && primaryRoute.costTier === "high" && maxCostUsd < 0.005) {
    reasonCodes.push(REASON_CODES.COST_LIMIT_EXCEEDED);
    if (allowFallback) {
      const cheaper = selectCheapestFallback(capability);
      if (cheaper) {
        reasonCodes.push(REASON_CODES.FALLBACK_CONFIGURED);
        return buildPlan(normalized, cheaper, capability, reasonCodes, "economy");
      }
    }
    return buildEscalate(reasonCodes, capability);
  }
  reasonCodes.push(REASON_CODES.WITHIN_COST_LIMIT);

  // 6. Check latency constraint
  if (maxLatencyMs != null && primaryRoute.avgLatencyMs > maxLatencyMs) {
    reasonCodes.push(REASON_CODES.LATENCY_LIMIT_EXCEEDED);
    if (allowFallback) {
      const faster = selectFasterFallback(capability, maxLatencyMs);
      if (faster) {
        reasonCodes.push(REASON_CODES.FALLBACK_CONFIGURED);
        return buildPlan(normalized, faster, capability, reasonCodes, "fallback");
      }
    }
    return buildEscalate(reasonCodes, capability);
  }
  reasonCodes.push(REASON_CODES.WITHIN_LATENCY_TARGET);

  // 7. Check provider availability
  if (!modelMeta || !isAvailable(primaryRoute.model)) {
    reasonCodes.push(REASON_CODES.MODEL_DISABLED);
    if (allowFallback) {
      const fb = selectFallback(capability);
      if (fb) {
        reasonCodes.push(REASON_CODES.FALLBACK_CONFIGURED);
        return buildPlan(normalized, fb, capability, reasonCodes, "fallback");
      }
    }
    return buildDeny(reasonCodes, ["NO_VALID_ROUTE", "MODEL_DISABLED"], capability);
  }

  // 8. Select primary
  reasonCodes.push(REASON_CODES.PRIMARY_MODEL_SELECTED);
  reasonCodes.push(REASON_CODES.WITHIN_POLICY);

  return buildPlan(normalized, primaryRoute, capability, reasonCodes, primaryRoute.strategy);
}

/* ------------------------------------------------------------------ */
/*  Fallback helpers                                                   */
/* ------------------------------------------------------------------ */

function selectFallback(capability, constraints) {
  const chain = FALLBACK_CHAINS[capability] || [];
  for (const fb of chain) {
    if (constraints?.requiredContextTokens) {
      const meta = lookup(fb.model);
      if (meta && meta.contextWindow && constraints.requiredContextTokens > meta.contextWindow) continue;
    }
    if (isAvailable(fb.model)) return fb;
  }
  return null;
}

function selectCheapestFallback(capability) {
  const chain = FALLBACK_CHAINS[capability] || [];
  const enabled = chain.filter((fb) => isAvailable(fb.model));
  enabled.sort((a, b) => {
    const tierOrder = { low: 0, medium: 1, high: 2 };
    return (tierOrder[a.costTier] || 0) - (tierOrder[b.costTier] || 0);
  });
  return enabled[0] || null;
}

function selectFasterFallback(capability, maxLatencyMs) {
  const chain = FALLBACK_CHAINS[capability] || [];
  const candidates = chain.filter((fb) => fb.avgLatencyMs <= maxLatencyMs && isAvailable(fb.model));
  candidates.sort((a, b) => a.avgLatencyMs - b.avgLatencyMs);
  return candidates[0] || null;
}

/* ------------------------------------------------------------------ */
/*  Plan builders                                                      */
/* ------------------------------------------------------------------ */

function buildPlan(normalized, route, capability, reasonCodes, strategy) {
  const modelMeta = lookup(route.model);
  return {
    decisionId: `costboss_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    capabilityRequested: normalized.capability,
    capabilitySelected: capability,
    strategy,
    provider: modelMeta ? modelMeta.provider : "unknown",
    model: route.model,
    temperature: route.temperature ?? CAPABILITY_ROUTES[capability]?.temperature ?? 0.3,
    maxOutputTokens: route.maxOutputTokens ?? CAPABILITY_ROUTES[capability]?.maxOutputTokens ?? 1024,
    allowFallback: normalized.allowFallback,
    fallbackRoutes: buildFallbackModels(normalized.capability),
    reasonCodes,
    constraintsApplied: {
      maxLatencyMs: normalized.maxLatencyMs,
      maxCostUsd: normalized.maxCostUsd,
      requiredContextTokens: normalized.requiredContextTokens
    },
    estimatedCostUsd: null,
    estimatedLatencyMs: route.avgLatencyMs || null,
    decidedAt: new Date().toISOString()
  };
}

function buildEscalate(reasonCodes, capability) {
  reasonCodes.push(REASON_CODES.ESCALATION_REQUIRED);
  const primaryRoute = CAPABILITY_ROUTES[capability];
  return {
    decisionId: `costboss_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    capabilityRequested: capability,
    capabilitySelected: capability,
    strategy: "escalate",
    provider: null,
    model: primaryRoute?.model || null,
    temperature: primaryRoute?.temperature || 0.3,
    maxOutputTokens: primaryRoute?.maxOutputTokens || 1024,
    allowFallback: true,
    fallbackRoutes: [],
    reasonCodes,
    constraintsApplied: {},
    estimatedCostUsd: null,
    estimatedLatencyMs: null,
    decidedAt: new Date().toISOString()
  };
}

function buildDeny(reasonCodes, codes, capability) {
  codes.forEach((c) => reasonCodes.push(c));
  return {
    decisionId: `costboss_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    capabilityRequested: capability,
    capabilitySelected: capability,
    strategy: "deny",
    provider: null,
    model: null,
    temperature: null,
    maxOutputTokens: null,
    allowFallback: false,
    fallbackRoutes: [],
    reasonCodes,
    constraintsApplied: {},
    estimatedCostUsd: null,
    estimatedLatencyMs: null,
    decidedAt: new Date().toISOString()
  };
}

function buildFallbackModels(capability) {
  const chain = FALLBACK_CHAINS[capability] || [];
  return chain
    .filter((fb) => isAvailable(fb.model))
    .map((fb) => {
      const meta = lookup(fb.model);
      return { provider: meta ? meta.provider : "unknown", model: fb.model };
    });
}

module.exports = { decide, CAPABILITY_ROUTES };
