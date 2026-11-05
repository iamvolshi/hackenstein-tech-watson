const { logger } = require("firebase-functions");
const { getFirestore, Timestamp } = require("firebase-admin/firestore");
const { geminiAvailable, generateGemini, modelFor } = require("./geminiRouter");

async function recordModelCall(plan, candidate, details) {
  const observation = plan.observability || {};
  if (!observation.investigationId) return;
  const callId = `${plan.decisionId}_${details.attempt}`.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 180);
  await getFirestore()
    .collection("investigations")
    .doc(observation.investigationId)
    .collection("llmCalls")
    .doc(callId)
    .set(modelCallRecord(plan, candidate, details, callId));
}

function modelCallRecord(plan, candidate, details, callId = `${plan.decisionId}_${details.attempt}`) {
  const observation = plan.observability || {};
  return {
    callId,
    decisionId: plan.decisionId,
    provider: candidate.provider,
    model: candidate.model,
    specialist: observation.specialist,
    purpose: observation.purpose,
    promptIdentifier: observation.promptIdentifier,
    startedAt: Timestamp.fromMillis(details.startedAtMs),
    completedAt: details.completedAtMs ? Timestamp.fromMillis(details.completedAtMs) : null,
    latencyMs: details.completedAtMs ? details.completedAtMs - details.startedAtMs : null,
    attempt: details.attempt,
    retryCount: details.attempt - 1,
    status: details.status,
    errorCode: details.errorCode || null,
    inputTokens: details.usage?.inputTokens ?? null,
    outputTokens: details.usage?.outputTokens ?? null,
    totalTokens: details.usage?.totalTokens ?? null,
    estimatedCostUsd: details.usage?.costUsd ?? plan.estimatedCostUsd ?? null
  };
}

function isRetryable(error) {
  const message = String(error?.message || error?.status || error || "").toLowerCase();
  return /429|quota|rate.limit|prepayment.credit/.test(message);
}

/**
 * Execute a model-backed SHERLOCK call against native Google Cloud Gemini.
 * There is NO OpenRouter fallback: provider failures propagate to the caller
 * with a visible, safely logged error.
 */
async function generate(plan, messages, options = {}) {
  if (!plan?.provider) throw new Error("MODEL_EXECUTOR: no provider in execution plan.");
  if (plan.strategy === "deny" || plan.strategy === "escalate") {
    throw new Error(`MODEL_EXECUTOR: cannot execute strategy ${plan.strategy}.`);
  }

  const startedAtMs = Date.now();
  const candidate = { provider: "google-cloud", model: modelFor(plan) };

  if (!geminiAvailable()) {
    const error = new Error("Google Cloud Gemini provider is not available.");
    error.code = "GOOGLE_CLOUD_UNAVAILABLE";
    await recordModelCall(plan, candidate, {
      attempt: 1,
      startedAtMs,
      completedAtMs: Date.now(),
      status: "failed",
      errorCode: "GOOGLE_CLOUD_UNAVAILABLE"
    }).catch(() => {});
    throw error;
  }

  await recordModelCall(plan, candidate, {
    attempt: 1,
    startedAtMs,
    completedAtMs: null,
    status: "running"
  }).catch(() => {});

  try {
    const result = await generateGemini(plan, messages, {
      ...options,
      temperature: options.temperature ?? plan.temperature ?? 0.3,
      maxOutputTokens: options.maxOutputTokens ?? plan.maxOutputTokens ?? 1024
    });
    await recordModelCall(plan, candidate, {
      attempt: 1,
      startedAtMs,
      completedAtMs: Date.now(),
      status: "complete",
      usage: result.usage
    }).catch(() => {});
    return result.text;
  } catch (error) {
    await recordModelCall(plan, candidate, {
      attempt: 1,
      startedAtMs,
      completedAtMs: Date.now(),
      status: "failed",
      errorCode: error.code || error.status || "GOOGLE_CLOUD_EXECUTION_FAILED"
    }).catch(() => {});
    logger.warn("MODEL_EXECUTION_GOOGLE_CLOUD_FAILED", {
      model: candidate.model,
      provider: candidate.provider,
      decisionId: plan.decisionId,
      retryable: isRetryable(error),
      error: error.message
    });
    throw error;
  }
}

module.exports = { generate, modelCallRecord };
