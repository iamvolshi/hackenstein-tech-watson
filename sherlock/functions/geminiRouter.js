/**
 * GOOGLE CLOUD GEMINI ROUTER — authoritative native model routing.
 *
 * Primary and ONLY model provider for SHERLOCK model-backed execution.
 * Runs against native Google Cloud Vertex AI with the Cloud Functions
 * runtime identity (Application Default Credentials) — no API key.
 *
 * Model: gemini-3.7-flash (native Vertex identifier, NOT google/gemini-3.7-flash)
 * Project: sherlock-xprize (or GCLOUD_PROJECT / GOOGLE_CLOUD_PROJECT)
 * Location: global (or GOOGLE_CLOUD_LOCATION)
 *
 * There is no OpenRouter fallback. Provider failures propagate visibly.
 */
const { GoogleGenAI } = require("@google/genai");
const { logger } = require("firebase-functions");

const GOOGLE_CLOUD_PROJECT = process.env.GCLOUD_PROJECT
  || process.env.GOOGLE_CLOUD_PROJECT
  || "sherlock-xprize";
const GOOGLE_CLOUD_LOCATION = process.env.GOOGLE_CLOUD_LOCATION || "global";
const SHERLOCK_GEMINI_MODEL = process.env.SHERLOCK_GEMINI_MODEL || "gemini-3.7-flash";
const WATSON_GEMINI_MODEL = process.env.WATSON_GEMINI_MODEL || "gemini-3.7-flash";

function geminiAvailable() {
  // Native Google Cloud execution uses the runtime service account via ADC;
  // no API key is required, so the provider is always available.
  return true;
}

/**
 * Resolve the model for an execution plan. Both tiers default to
 * gemini-3.7-flash; env overrides are preserved for deploy-time tuning.
 */
function modelFor(plan) {
  const purpose = String(plan?.purpose || plan?.observability?.purpose || "").toLowerCase();
  const agent = String(plan?.agent || plan?.observability?.specialist || "").toLowerCase();
  const isWatsonTier = purpose.includes("watson")
    || purpose.includes("report")
    || purpose.includes("reconstruct")
    || purpose.includes("deep")
    || purpose.includes("premium")
    || agent === "watson"
    || agent === "theco";
  return isWatsonTier ? WATSON_GEMINI_MODEL : SHERLOCK_GEMINI_MODEL;
}

/**
 * Make a native Google Cloud Gemini call via Vertex AI + ADC.
 * Never logs credentials, tokens, or keys.
 */
async function generateGemini(plan, messages, options = {}) {
  const model = modelFor(plan);
  const client = new GoogleGenAI({
    vertexai: true,
    project: GOOGLE_CLOUD_PROJECT,
    location: GOOGLE_CLOUD_LOCATION
  });

  const userContent = typeof messages === "string"
    ? messages
    : Array.isArray(messages)
      ? messages.join("\n")
      : String(messages);

  const config = {
    temperature: options.temperature ?? plan?.temperature ?? 0.3,
    maxOutputTokens: options.maxOutputTokens ?? plan?.maxOutputTokens ?? 1024
  };
  if (options.systemInstruction) {
    config.systemInstruction = options.systemInstruction;
  }

  const response = await client.models.generateContent({
    model,
    contents: userContent,
    config
  });

  const text = response?.text || null;
  const finishReason = response?.candidates?.[0]?.finishReason
    || response?.candidates?.[0]?.finish_reason
    || null;
  const usage = response?.usageMetadata ? {
    inputTokens: response.usageMetadata.promptTokenCount ?? null,
    outputTokens: response.usageMetadata.candidatesTokenCount ?? null,
    totalTokens: response.usageMetadata.totalTokenCount ?? null
  } : null;

  logger.info("MODEL_EXECUTION_GOOGLE_CLOUD", {
    provider: "google-cloud",
    model,
    project: GOOGLE_CLOUD_PROJECT,
    location: GOOGLE_CLOUD_LOCATION,
    decisionId: plan?.decisionId || null,
    finishReason,
    outputTokenCount: usage?.outputTokens ?? null
  });

  return {
    text: text || "The record yielded no usable answer.",
    usage,
    finishReason,
    provider: "google-cloud",
    model
  };
}

module.exports = {
  GOOGLE_CLOUD_PROJECT,
  GOOGLE_CLOUD_LOCATION,
  SHERLOCK_GEMINI_MODEL,
  WATSON_GEMINI_MODEL,
  geminiAvailable,
  modelFor,
  generateGemini
};
