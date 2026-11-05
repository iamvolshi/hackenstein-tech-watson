/**
 * COST BOSS — Model Registry
 *
 * Source of truth for available models and their metadata.
 * Routing logic reads from here; no worker hardcodes model names.
 *
 * Environment overrides:
 *   COST_BOSS_FAST_MODEL       — overrides the model for fast capability
 *   COST_BOSS_BALANCED_MODEL   — overrides the model for balanced capability
 *   COST_BOSS_REASONING_MODEL  — overrides the model for reasoning capability
 */

const REGISTRY = {
  "nvidia/nemotron-3-super-120b-a12b:free": {
    provider: "openrouter",
    capabilities: ["balanced", "reasoning"],
    contextWindow: 1000000,
    relativeCost: "low",
    relativeLatency: "medium",
    enabled: true
  },

  "deepseek/deepseek-v4-flash:free": {
    provider: "openrouter",
    capabilities: ["fast", "balanced"],
    contextWindow: 128000,
    relativeCost: "low",
    relativeLatency: "low",
    enabled: true
  }
};

function lookup(modelId) {
  if (!modelId || typeof modelId !== "string") return null;
  return REGISTRY[modelId] || null;
}

function isEnabled(modelId) {
  const entry = lookup(modelId);
  return entry ? entry.enabled : false;
}

function providerAvailable(provider) {
  return provider === "openrouter" && Boolean(process.env.OPENROUTER_API_KEY);
}

function isAvailable(modelId) {
  const entry = lookup(modelId);
  return Boolean(entry && entry.enabled && providerAvailable(entry.provider));
}

function all() {
  return Object.keys(REGISTRY).reduce((acc, key) => {
    acc[key] = { ...REGISTRY[key] };
    return acc;
  }, {});
}

module.exports = { lookup, isEnabled, isAvailable, providerAvailable, all, REGISTRY };
