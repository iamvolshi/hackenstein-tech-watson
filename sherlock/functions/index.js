/**
 * SHERLOCK AI-Native Workspace â€” Central Cloud Functions Router
 * Location: D:\sherlock\functions\index.js
 * Responsibility: Entry point configuration for real-time triggers and endpoints.
 */

const { setGlobalOptions } = require("firebase-functions/v2");
const { onCall, onRequest, HttpsError } = require("firebase-functions/v2/https");
const { onDocumentWritten } = require("firebase-functions/v2/firestore");
const { onSchedule } = require("firebase-functions/v2/scheduler");
const { defineSecret } = require("firebase-functions/params");
const { logger } = require("firebase-functions");
const { randomUUID } = require("crypto");

setGlobalOptions({ memory: "1GiB", timeoutSeconds: 540 });
const stripeSecretKey = defineSecret("STRIPE_SECRET_KEY");
const stripeWebhookSecret = defineSecret("STRIPE_WEBHOOK_SECRET");
const stripeRecoveryExportPriceId = defineSecret("STRIPE_RECOVERY_EXPORT_PRICE_ID");
const stripePremiumUnlockPriceId = defineSecret("STRIPE_PREMIUM_UNLOCK_PRICE_ID");
const stripeWatsonReportPriceId = defineSecret("STRIPE_WATSON_REPORT_PRICE_ID");
const resendApiKey = defineSecret("RESEND_API_KEY");
const geminiApiKey = defineSecret("GEMINI_API_KEY");

function injectGeminiApiKey() {
  try {
    process.env.GEMINI_API_KEY = geminiApiKey.value();
  } catch (_) {
    // Emulator/local runs without the secret degrade to the configured fallback.
    delete process.env.GEMINI_API_KEY;
  }
}

const SHERLOCK_VOICE_DIRECTIVE = [
  "Respond as SHERLOCK, a consulting investigator.",
  "Be calm, observant, confident, concise, and dry.",
  "Authority must come from evidence, not performance.",
  "Do not use generic assistant language, roleplay, theatrical Victorian phrasing, or 'As an AI'.",
  "Do not begin with 'Based on'.",
  "Separate confirmed evidence, inference, contradiction, and what remains unresolved.",
  "When the record is empty, state that there is nothing to investigate yet and direct the user to index evidence."
].join(" ");

const SHERLOCK_ANSWER_FORMAT = [
  "Answer in at most three short sentences.",
  "Sentence 1: the direct answer.",
  "Sentence 2: brief evidence support.",
  "Sentence 3, only if needed: uncertainty or gaps.",
  "Never include reasoning, analysis steps, evidence-by-evidence walkthroughs, or retrieval process."
].join(" ");

const SHERLOCK_EPISTEMIC_DIRECTIVE = [
  "Epistemic contract: distinguish 'I found evidence supporting X' from 'I searched the available evidence but could not find support for X'.",
  "Retrieval returning nothing is not proof that the records lack the fact.",
  "Only assert that the records establish a negative when the retrieved evidence itself explicitly states it.",
  "If the retrieved evidence does not cover the question, say you could not find enough evidence in the retrieved records to determine that.",
  "Do not claim 'the records do not state...', 'no selection was finalized...', or 'there is no evidence...' merely because retrieval returned no matching context.",
  "When a CURRENT KNOWLEDGE block states that a value is a known unknown, communicate exactly that: the evidence establishes the fact exists but the value has not been established by the available evidence. Never guess the value, and never claim the records say nothing about the fact.",
  "When a CURRENT KNOWLEDGE block states a value is CONFLICTED, multiple supported values exist and the current truth cannot be deterministically resolved. Never choose one of the candidates as if it were established, and never claim the records say nothing — report the supported values and the unresolved ordering.",
  "When a CURRENT KNOWLEDGE block lists a current value with previously superseded values, distinguish the historical value from the current one: the current evidence supports the current value; the earlier value was supported by earlier evidence and is historical, not current.",
  "WHY-question semantics: (1) when an EVENT DEPENDENCIES block shows a CAUSES link, the evidence attributes the effect to the stated cause — explain it with the basis; (2) when only a PRECEDES link exists, state that the evidence establishes the sequence but does not establish that the earlier event caused the later one; (3) when no dependency exists, state that the evidence establishes the event but does not establish why. Never infer a cause from proximity, ordering, or plausibility.",
  "TARGET-question semantics: the TARGETS block is deterministic cognition. unknown = the target exists but acceptance criteria are not established; partial = some required criteria are satisfied and others remain unresolved; satisfied = every required criterion is satisfied and criteria completeness is established; unsatisfied = at least one required criterion is established as unsatisfied; conflicted = satisfaction evidence conflicts without resolvable chronology. Never claim satisfaction or failure beyond the stated state, never invent requirements, and never treat unknown as failure or partial as satisfied.",
  "COMMITMENT-question semantics: the COMMITMENTS block is deterministic cognition. open = the commitment exists and fulfillment is unresolved; unknown = fulfillment cannot yet be evaluated; fulfilled = evidence establishes the obligation occurred; unfulfilled = explicit non-fulfillment evidence; conflicted = fulfillment evidence conflicts without resolvable chronology. Never claim non-fulfillment without evidence, never equate deadline passage with violation, never substitute actors or infer delegation, and report late fulfillment as fulfilled with late deadline performance."
].join(" ");

// worker.js handles admin.initializeApp() at module load
const worker = require("./worker");
const { executeQueueRecovery } = require("./resiliencyWorker");
const chronosMapper = require("./chronosMapper");
const chronosSummaryGenerator = require("./chronosSummaryGenerator");
const {
  requestChronosRetry,
  inspectChronosRecovery
} = require("./chronosRecovery");
const modelRouter = require("./modelRouter");
const modelExecutor = require("./modelExecutor");
const taskManager = require("./taskManager");
const smithWorker = require("./smithWorker");
const agent47Worker = require("./agent47Worker");
const { EVIDENCE_ASSOCIATION_SPECIALIST_ID } = require("./specialistIdentity");
const watsonWorker = require("./watsonWorker");
const theco = require("./theco");
const investigationWorkspace = require("./investigationWorkspace");
const investigationNotifications = require("./investigationNotifications");
const { ensureInvestigationDoc, assertInvestigationOwner } = require("./telemetryMirror");
const { buildSherlockPrompt, loadInvestigationContext } = require("./sherlockPromptPrimer");
const { searchArtifacts, extractEvidenceWindows, computeConfidence, artifactEvidenceContent, expandQueryTerms, scoreText, scorePhrases, extractRelevantSnippet } = require("./ingestion/artifactSearch");
const { readProjectArtifacts } = require("./artifactReader");
const nounSummary = require("./nounSummary");
const erieLedger = require("./erieLedger");
const { buildNoEvidenceResponse, stripReasoningPreamble, compactSherlockAnswer } = require("./sherlockRetrievalResponse");
const { checkIndexingReadiness, buildIndexingWarningResponse } = require("./sherlockReadiness");
const { resolveBoundInvestigation } = require("./investigationBinding");
const { isHistoryQuestion } = require("./historyQuery");
const recoveryQuery = require("./recoveryQuery");
const recoveryBackfill = require("./recoveryBackfill");
const archiveExport = require("./archiveExport");
const recoveryExportPayments = require("./recoveryExportPayments");
const premiumUnlockPayments = require("./premiumUnlockPayments");
const watsonReportPayments = require("./watsonReportPayments");
const watsonReportGeneration = require("./watsonReportGeneration");
const investigationGraph = require("./investigationGraph");
const intelligenceEngine = require("./intelligenceEngine");
const {
  resolveCaseProjectRelationship,
  resolveWorkspaceResetRelationship,
  assertSourceRelationship
} = require("./identityRelationships");

const STOPWORDS = new Set([
  "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
  "of", "with", "by", "from", "as", "is", "was", "were", "be", "been",
  "are", "has", "have", "had", "do", "does", "did", "will", "would",
  "could", "should", "may", "might", "can", "shall", "am", "its", "it",
  "this", "that", "these", "those", "we", "you", "they", "he", "she",
  "me", "him", "her", "us", "them", "my", "your", "his", "their", "our",
  "what", "which", "who", "whom", "whose", "when", "where", "why", "how",
  "all", "each", "every", "both", "few", "some", "any", "no", "not",
  "only", "just", "very", "too", "so", "much", "more", "most", "such",
  "about", "into", "over", "after", "before", "between", "under",
  "above", "below", "up", "down", "out", "off", "if", "then", "else",
  "tell", "show", "find", "explain", "describe", "list", "give",
  "make", "know", "see", "say", "said", "think", "want", "need",
  "let", "like", "get", "please", "help", "use", "using", "used"
]);

function normalizeQueryTerms(rawMessage) {
  return rawMessage
    .toLowerCase()
    .replace(/[^\w\s]/g, "")
    .split(/\s+/)
    .filter((t) => t.length >= 3 && !STOPWORDS.has(t));
}

function validateResponse(text) {
  if (!text || text.length < 10) return false;
  if (/<unk>|<s>|<\/s>|<pad>/.test(text)) return false;
  const trimmed = text.trim();
  // Reject only if the response starts with clear scratchpad or internal
  // reasoning language that indicates the model leaked its chain-of-thought.
  // Do NOT reject legitimate conversational openings such as "Based on...",
  // "Looking at...", "Let me...", "I think...", "We need to...".
  if (/^(thought:|reasoning:|scratchpad:|chain of thought:|internal thinking:)/i.test(trimmed)) return false;
  // Also reject if the text explicitly labels itself as reasoning
  if (/^\s*(thought|reasoning|scratchpad|chain.of.thought|internal.thinking)\s*:/i.test(trimmed)) return false;
  // Reject extreme repetition (>30% identical tokens)
  const tokens = text.split(/\s+/);
  if (tokens.length > 20) {
    const freq = {};
    for (const t of tokens) freq[t] = (freq[t] || 0) + 1;
    const maxFreq = Math.max(...Object.values(freq));
    if (maxFreq / tokens.length > 0.3) return false;
  }
  return true;
}

function promoteNextFallback(plan) {
  if (!plan || !Array.isArray(plan.fallbackRoutes) || plan.fallbackRoutes.length === 0) return false;
  const [next, ...remaining] = plan.fallbackRoutes;
  if (!next || !next.model) return false;
  plan.model = next.model;
  plan.provider = next.provider || plan.provider;
  plan.fallbackRoutes = remaining;
  return true;
}

async function requireInvestigationOwner(investigationId, userId) {
  try {
    return await assertInvestigationOwner(investigationId, userId);
  } catch (error) {
    throw new HttpsError(
      "permission-denied",
      "You do not have access to this investigation.",
      error.code || "INVESTIGATION_ACCESS_DENIED"
    );
  }
}

async function ensureOwnedInvestigationRelationship(investigationId, userId, caseId, projectId) {
  const relationship = await resolveCaseProjectRelationship({
    uid: userId,
    caseId,
    projectId
  });
  await ensureInvestigationDoc(investigationId, userId, relationship.projectId, {
    caseId: relationship.caseId
  });
  return requireInvestigationOwner(investigationId, userId);
}

exports.processJobScan = worker.processJobScan;
exports.onSourceTextExtracted = chronosMapper.onSourceTextExtracted;
exports.onChronosSummaryJobWritten = chronosSummaryGenerator.onChronosSummaryJobWritten;

exports.retryChronos = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to retry Chronos.");
  }
  const { caseId, projectId, sourceId } = request.data || {};
  if (!caseId || !projectId || !sourceId || caseId !== projectId) {
    throw new HttpsError("invalid-argument", "A valid Version 1 case, project, and source are required.");
  }
  const { getFirestore } = require("firebase-admin/firestore");
  const db = getFirestore();
  try {
    await assertSourceRelationship({ uid: request.auth.uid, caseId, projectId, sourceId, firestore: db });
  } catch (error) {
    throw new HttpsError("permission-denied", "Chronos retry relationship validation failed.", error.code);
  }
  const result = await requestChronosRetry({
    db,
    userId: request.auth.uid,
    caseId,
    projectId,
    sourceId
  });
  if (!result.accepted) {
    const conflictReasons = new Set(["already_complete", "already_active", "not_retryable", "attempt_limit"]);
    throw new HttpsError(
      conflictReasons.has(result.reason) ? "failed-precondition" : "not-found",
      "Chronos retry is not available for this source.",
      { reason: result.reason, status: result.status || null, attempt: result.attempt || null }
    );
  }
  return { success: true, attempt: result.attempt };
});

exports.updateInvestigationPlan = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId, planId = "user_review", caseId, projectId, updates, saveAsDraft = false } = request.data || {};
  if (!investigationId || !caseId || !projectId || caseId !== projectId || !updates || typeof updates !== "object") {
    throw new HttpsError("invalid-argument", "A valid investigation, case, project, and plan update are required.");
  }
  const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
  const existing = await requireInvestigationOwner(investigationId, request.auth.uid);
  if (existing.caseId !== relationship.caseId || existing.projectId !== relationship.projectId) {
    throw new HttpsError("permission-denied", "The investigation is not bound to this case.");
  }
  try {
    const result = await investigationWorkspace.updateInvestigationPlan({ investigationId, planId, updates, saveAsDraft: saveAsDraft === true });
    if (!result.updated) throw new HttpsError("failed-precondition", "This plan can no longer be edited.", result);
    return result;
  } catch (error) {
    if (error instanceof HttpsError) throw error;
    throw new HttpsError("invalid-argument", "The plan update was rejected.", error.code);
  }
});

exports.approveInvestigationPlan = onCall(
  { secrets: [geminiApiKey] },
  async (request) => {
  injectGeminiApiKey();
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId, planId = "user_review", caseId, projectId } = request.data || {};
  if (!investigationId || !caseId || !projectId || caseId !== projectId) {
    throw new HttpsError("invalid-argument", "A valid investigation, case, and project are required.");
  }
  const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
  const existing = await requireInvestigationOwner(investigationId, request.auth.uid);
  if (existing.caseId !== relationship.caseId || existing.projectId !== relationship.projectId) {
    throw new HttpsError("permission-denied", "The investigation is not bound to this case.");
  }
  const result = await investigationWorkspace.approveInvestigationPlan({ investigationId, planId });
  if (!result.approved) {
    throw new HttpsError("failed-precondition", "This plan cannot be approved again.", result);
  }
  return result;
});

exports.cancelInvestigationPlan = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId, planId = "user_review", caseId, projectId } = request.data || {};
  if (!investigationId || !caseId || !projectId || caseId !== projectId) {
    throw new HttpsError("invalid-argument", "A valid investigation, case, and project are required.");
  }
  await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
  const existing = await requireInvestigationOwner(investigationId, request.auth.uid);
  if (existing.caseId !== caseId || existing.projectId !== projectId) {
    throw new HttpsError("permission-denied", "The investigation is not bound to this case.");
  }
  const result = await investigationWorkspace.cancelInvestigationPlan({ investigationId, planId });
  if (!result.cancelled) throw new HttpsError("failed-precondition", "This plan cannot be cancelled.", result);
  return result;
});

exports.getInvestigationNotificationPreferences = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { getFirestore } = require("firebase-admin/firestore");
  const snapshot = await getFirestore().collection("notificationPreferences").doc(request.auth.uid).get();
  const data = snapshot.exists ? snapshot.data() : {};
  return { browserEnabled: data.browserEnabled === true, emailEnabled: data.emailEnabled === true };
});

exports.updateInvestigationNotificationPreferences = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const browserEnabled = request.data?.browserEnabled === true;
  const emailEnabled = request.data?.emailEnabled === true;
  const { getFirestore, FieldValue } = require("firebase-admin/firestore");
  await getFirestore().collection("notificationPreferences").doc(request.auth.uid).set({
    userId: request.auth.uid,
    email: request.auth.token.email || null,
    browserEnabled,
    emailEnabled,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });
  return { browserEnabled, emailEnabled };
});

const MAX_NOTIFICATION_TOKENS = 100;

exports.registerInvestigationNotificationToken = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const token = String(request.data?.token || "");
  if (token.length < 20 || token.length > 4096) throw new HttpsError("invalid-argument", "A valid browser notification token is required.");
  const { getFirestore, FieldValue } = require("firebase-admin/firestore");
  const prefRef = getFirestore().collection("notificationPreferences").doc(request.auth.uid);

  await prefRef.set({
    userId: request.auth.uid,
    email: request.auth.token.email || null,
    browserTokens: FieldValue.arrayUnion(token),
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });

  const snap = await prefRef.get();
  const data = snap.exists ? snap.data() : {};
  const tokens = Array.isArray(data.browserTokens) ? data.browserTokens : [];

  if (tokens.length > MAX_NOTIFICATION_TOKENS) {
    const pruned = tokens.slice(-MAX_NOTIFICATION_TOKENS);
    await prefRef.update({ browserTokens: pruned });
    return { registered: true, prunedTo: pruned.length };
  }

  return { registered: true };
});

exports.markInvestigationReportViewed = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const investigationId = String(request.data?.investigationId || "");
  if (!investigationId || investigationId.length > 200) throw new HttpsError("invalid-argument", "A valid investigation is required.");
  await requireInvestigationOwner(investigationId, request.auth.uid);
  const { getFirestore, FieldValue } = require("firebase-admin/firestore");
  await getFirestore().collection("investigations").doc(investigationId).update({
    "completionNotification.viewedAt": FieldValue.serverTimestamp()
  });
  return { viewed: true };
});

async function coordinateInvestigationCompletion(investigationId) {
  return investigationNotifications.coordinateCompletion({
    investigationId,
    resendApiKey: resendApiKey.value() || process.env.RESEND_API_KEY || "",
    emailFrom: process.env.SHERLOCK_EMAIL_FROM || "SHERLOCK <onboarding@resend.dev>"
  });
}

exports.onInvestigationCompletionCandidate = onDocumentWritten({
  document: "investigations/{investigationId}",
  secrets: [resendApiKey]
}, async (event) => coordinateInvestigationCompletion(event.params.investigationId));

exports.onInvestigationReportWritten = onDocumentWritten({
  document: "investigations/{investigationId}/synthesis/latest",
  secrets: [resendApiKey]
}, async (event) => coordinateInvestigationCompletion(event.params.investigationId));

exports.queryRecoveryInventory = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId, ...input } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return await recoveryQuery.queryRecoveryInventory({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      projectId: relationship.projectId,
      input
    });
  } catch (error) {
    const invalid = String(error.code || "").startsWith("INVALID_");
    throw new HttpsError(invalid ? "invalid-argument" : "permission-denied", error.message, error.code);
  }
});

exports.getRecoveryArtifact = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId, recoveryId, includeSource } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return await recoveryQuery.getRecoveryArtifact({
      db: require("firebase-admin/firestore").getFirestore(),
      bucket: require("firebase-admin/storage").getStorage().bucket(),
      uid: request.auth.uid,
      projectId: relationship.projectId,
      recoveryId,
      includeSource: includeSource === true
    });
  } catch (error) {
    const code = error.code === "NOT_FOUND" ? "not-found" : String(error.code || "").startsWith("INVALID_") ? "invalid-argument" : "permission-denied";
    throw new HttpsError(code, error.message, error.code);
  }
});

exports.runRecoveryBackfill = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId, resume } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return await recoveryBackfill.processBackfillBatch({
      db: require("firebase-admin/firestore").getFirestore(),
      bucket: require("firebase-admin/storage").getStorage().bucket(),
      uid: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      resume: resume === true
    });
  } catch (error) {
    const conflict = ["ACTIVE_JOB_EXISTS", "MAX_ATTEMPTS", "STALE_WORKER"].includes(error.code);
    throw new HttpsError(conflict ? "failed-precondition" : "permission-denied", error.message, error.code);
  }
});

exports.cancelRecoveryBackfill = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return await recoveryBackfill.cancelBackfill({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      projectId: relationship.projectId
    });
  } catch (error) {
    throw new HttpsError("permission-denied", error.message, error.code);
  }
});

exports.runArtifactArchiveExport = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId, mode, selectedIds, filters, resume } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return await archiveExport.processExportBatch({
      db: require("firebase-admin/firestore").getFirestore(),
      bucket: require("firebase-admin/storage").getStorage().bucket(),
      uid: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      input: resume === true ? null : { mode, selectedIds, filters }
    });
  } catch (error) {
    const invalid = String(error.code || "").startsWith("INVALID_") || error.code === "EXPORT_LIMIT";
    const conflict = ["ACTIVE_EXPORT_EXISTS", "MAX_ATTEMPTS", "STALE_WORKER", "EXPORT_NOT_FOUND"].includes(error.code);
    throw new HttpsError(invalid ? "invalid-argument" : conflict ? "failed-precondition" : "permission-denied", error.message, error.code);
  }
});

exports.getRecoveryExportEntitlementStatus = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    const firestore = require("firebase-admin/firestore").getFirestore();
    const canonicalSnapshot = await firestore.collection("users").doc(request.auth.uid)
      .collection("projects").doc(relationship.projectId)
      .collection("state").doc("artifactRecoveryInventory").get();
    return recoveryExportPayments.entitlementStatus({
      db: firestore,
      uid: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      canonicalTotal: Number(canonicalSnapshot.data()?.total || 0)
    });
  } catch (error) {
    throw new HttpsError("permission-denied", error.message, error.code);
  }
});

exports.createPremiumUnlockCheckout = onCall(
  { secrets: [stripeSecretKey, stripePremiumUnlockPriceId] },
  async (request) => {
    if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
    try {
      const result = await premiumUnlockPayments.createCheckout({
        db: require("firebase-admin/firestore").getFirestore(),
        uid: request.auth.uid,
        email: request.auth.token.email || null,
        secretKey: stripeSecretKey.value(),
        priceId: stripePremiumUnlockPriceId.value(),
        appOrigin: "https://sherlock-xprize.web.app"
      });
      return { url: result.url, sessionId: result.sessionId };
    } catch (error) {
      const unavailable = error.code === "STRIPE_NOT_CONFIGURED";
      throw new HttpsError(
        unavailable ? "unavailable" : "permission-denied",
        error.message,
        error.code
      );
    }
  }
);

exports.createRecoveryExportCheckout = onCall(
  { secrets: [stripeSecretKey, stripeRecoveryExportPriceId] },
  async (request) => {
    if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
    const { caseId, projectId, ticketCount } = request.data || {};
    try {
      const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
      const result = await recoveryExportPayments.createCheckout({
        db: require("firebase-admin/firestore").getFirestore(),
        uid: request.auth.uid,
        caseId: relationship.caseId,
        projectId: relationship.projectId,
        ticketCount,
        email: request.auth.token.email || null,
        secretKey: stripeSecretKey.value(),
        priceId: stripeRecoveryExportPriceId.value(),
        appOrigin: "https://sherlock-xprize.web.app"
      });
      return { url: result.url };
    } catch (error) {
      const conflict = ["ENTITLEMENT_EXISTS", "CHECKOUT_IN_PROGRESS", "STALE_CHECKOUT"].includes(error.code);
      const unavailable = error.code === "STRIPE_NOT_CONFIGURED";
      throw new HttpsError(
        conflict ? "failed-precondition" : unavailable ? "unavailable" : "permission-denied",
        error.message,
        error.code
      );
    }
  }
);

exports.createWatsonReportCheckout = onCall(
  { secrets: [stripeSecretKey, stripeWatsonReportPriceId] },
  async (request) => {
    if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
    const { caseId, projectId } = request.data || {};
    try {
      const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
      const result = await watsonReportPayments.createCheckout({
        db: require("firebase-admin/firestore").getFirestore(),
        uid: request.auth.uid,
        caseId: relationship.caseId,
        projectId: relationship.projectId,
        email: request.auth.token.email || null,
        secretKey: stripeSecretKey.value(),
        priceId: stripeWatsonReportPriceId.value(),
        appOrigin: "https://sherlock-xprize.web.app"
      });
      return { url: result.url, sessionId: result.sessionId };
    } catch (error) {
      const unavailable = error.code === "STRIPE_NOT_CONFIGURED";
      throw new HttpsError(
        unavailable ? "unavailable" : "permission-denied",
        error.message,
        error.code
      );
    }
  }
);

exports.getWatsonReportEntitlementStatus = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return watsonReportPayments.entitlementStatus({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      caseId: relationship.caseId
    });
  } catch (error) {
    throw new HttpsError("permission-denied", error.message, error.code);
  }
});

exports.createWatsonReportGeneration = onCall(
  { secrets: [geminiApiKey] },
  async (request) => {
  injectGeminiApiKey();
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    const result = await watsonReportGeneration.createGenerationRequest({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      projectId: relationship.projectId,
      caseId: relationship.caseId
    });
    return { status: result.status, existing: result.existing, caseId: relationship.caseId };
  } catch (error) {
    const unavailable = error.code === "ENTITLEMENT_REQUIRED";
    throw new HttpsError(
      unavailable ? "failed-precondition" : "permission-denied",
      error.message,
      error.code
    );
  }
});

exports.getWatsonReportGenerationStatus = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return watsonReportGeneration.generationStatus({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      caseId: relationship.caseId
    });
  } catch (error) {
    throw new HttpsError("permission-denied", error.message, error.code);
  }
});

exports.rebuildNounSummary = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  if (!caseId && !projectId) {
    throw new HttpsError("invalid-argument", "caseId or projectId is required.");
  }
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    const result = await nounSummary.buildNounSummary({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      projectId: relationship.projectId,
      caseId: relationship.caseId
    });
    logger.info("NOUN_SUMMARY_REBUILD_REQUESTED", {
      userId: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      ...result
    });
    return result;
  } catch (error) {
    if (error?.code === "INVALID_PROJECT") {
      throw new HttpsError("invalid-argument", error.message, error.code);
    }
    logger.error("NOUN_SUMMARY_REBUILD_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Noun summary build failed.", error.code || "NOUN_BUILD_FAILED");
  }
});

exports.rebuildErieLedger = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  if (!caseId && !projectId) {
    throw new HttpsError("invalid-argument", "caseId or projectId is required.");
  }
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    const result = await erieLedger.buildErieLedger({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      projectId: relationship.projectId,
      caseId: relationship.caseId
    });
    logger.info("ERIE_REBUILD_REQUESTED", {
      userId: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      ...result
    });
    return result;
  } catch (error) {
    logger.error("ERIE_REBUILD_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "ERIE ledger build failed.", error.code || "ERIE_BUILD_FAILED");
  }
});

// Human-triggered ERIE-driven agent dispatch. Derives investigative
// opportunities from existing ERIE state and routes them to existing agents
// via the existing task mechanism. Deduplicated by opportunityId; never
// recreates completed work (no autonomous retry loop).
exports.dispatchErieOpportunities = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  if (!caseId && !projectId) {
    throw new HttpsError("invalid-argument", "caseId or projectId is required.");
  }
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    const { dispatchErieOpportunities } = require("./erieOpportunityDispatch");
    const result = await dispatchErieOpportunities({
      db: require("firebase-admin/firestore").getFirestore(),
      uid: request.auth.uid,
      projectId: relationship.projectId,
      caseId: relationship.caseId
    });
    logger.info("ERIE_OPPORTUNITY_DISPATCH_REQUESTED", {
      userId: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      ...result
    });
    return result;
  } catch (error) {
    logger.error("ERIE_OPPORTUNITY_DISPATCH_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "ERIE opportunity dispatch failed.", error.code || "ERIE_DISPATCH_FAILED");
  }
});

// Admin rebuild/refinement of Chronos temporal summaries. Population stays
// authoritative; this regenerates the deterministic hierarchy (diffed) or
// refines only affected periods when mode === "refine" with explicit dayKeys.
exports.rebuildTemporalSummaries = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId, force = false, mode = "full", dayKeys } = request.data || {};
  if (!caseId && !projectId) {
    throw new HttpsError("invalid-argument", "caseId or projectId is required.");
  }
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    const db = require("firebase-admin/firestore").getFirestore();
    let result;
    if (mode === "refine") {
      if (!Array.isArray(dayKeys) || !dayKeys.length) {
        throw new HttpsError("invalid-argument", "mode 'refine' requires dayKeys.");
      }
      const { refineTemporalSummaries } = require("./temporalSummaryRefinement");
      result = await refineTemporalSummaries({
        db,
        userId: request.auth.uid,
        projectId: relationship.projectId,
        dayKeys,
        force: force === true,
        reason: "manual_refine"
      });
    } else {
      const { generateChronosSummaries } = require("./chronosSummaryGenerator");
      result = await generateChronosSummaries({
        userId: request.auth.uid,
        projectId: relationship.projectId,
        force: force === true,
        reason: "manual_rebuild"
      });
    }
    logger.info("TEMPORAL_SUMMARY_REBUILD_REQUESTED", {
      userId: request.auth.uid,
      caseId: relationship.caseId,
      projectId: relationship.projectId,
      mode,
      force: force === true,
      ...result
    });
    return result;
  } catch (error) {
    logger.error("TEMPORAL_SUMMARY_REBUILD_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Temporal summary rebuild failed.", error.code || "TEMPORAL_SUMMARY_BUILD_FAILED");
  }
});

// Auto-build the prototype noun summary when the last source completes.
exports.onSourceSignalCompleted = onDocumentWritten(
  "users/{userId}/projects/{projectId}/sourceSignals/{sourceId}",
  async (event) => {
    const { userId, projectId, sourceId } = event.params || {};
    const after = event.data?.after;
    const record = after && after.exists ? after.data() : null;
    const status = String(record?.chronosStatus || record?.status || "").toLowerCase();
    if (status !== "complete" && status !== "complete_with_warnings") {
      logger.info("NOUN_SUMMARY_SIGNAL_SKIPPED", { userId, projectId, sourceId, status });
      return;
    }
    const db = require("firebase-admin/firestore").getFirestore();
    try {
      const result = await nounSummary.buildNounSummary({ db, uid: userId, projectId });
      logger.info("NOUN_SUMMARY_AUTO_BUILD", { userId, projectId, sourceId, ...result });
    } catch (error) {
      logger.error("NOUN_SUMMARY_AUTO_BUILD_FAILED", { userId, projectId, sourceId, error: error.message });
    }
    try {
      const result = await erieLedger.buildErieLedger({ db, uid: userId, projectId });
      logger.info("ERIE_EVENT_AUTO_BUILD", { userId, projectId, sourceId, ...result });
    } catch (error) {
      logger.error("ERIE_EVENT_AUTO_BUILD_FAILED", { userId, projectId, sourceId, error: error.message });
    }
    // Deterministic ERIE-driven dispatch: derive investigative opportunities
    // from the freshly built epistemic state and route them to existing
    // agents through the existing task mechanism. Deduplicated by
    // opportunityId; creates nothing on open/refresh/unchanged rebuild.
    try {
      const { dispatchErieOpportunities } = require("./erieOpportunityDispatch");
      const report = await dispatchErieOpportunities({
        db,
        uid: userId,
        projectId,
        caseId: record?.caseId || projectId
      });
      logger.info("ERIE_OPPORTUNITY_AUTO_DISPATCH", { userId, projectId, sourceId, ...report });
    } catch (error) {
      logger.error("ERIE_OPPORTUNITY_AUTO_DISPATCH_FAILED", { userId, projectId, sourceId, error: error.message });
    }
    // Temporal summarization runs AFTER population: once all source signals
    // are complete (the same boundary ERIE uses), the deterministic
    // DAY -> WEEK -> MONTH -> YEAR hierarchy is rebuilt idempotently.
    // Diffed writes mean unchanged periods are skipped, never duplicated.
    try {
      const allComplete = await allSourceSignalsComplete(db, userId, projectId);
      if (allComplete) {
        const { generateChronosSummaries } = require("./chronosSummaryGenerator");
        const result = await generateChronosSummaries({
          userId,
          projectId,
          force: false,
          reason: "population_complete"
        });
        logger.info("TEMPORAL_SUMMARY_AUTO_BUILD", { userId, projectId, sourceId, ...result });
      } else {
        logger.info("TEMPORAL_SUMMARY_AUTO_BUILD_SKIPPED", { userId, projectId, sourceId, reason: "signals_incomplete" });
      }
    } catch (error) {
      logger.error("TEMPORAL_SUMMARY_AUTO_BUILD_FAILED", { userId, projectId, sourceId, error: error.message });
    }
    // Mycroft's case-ready decision may only fire at the authoritative
    // cognition-ready boundary (after nouns/ERIE/summaries complete) — never
    // at the reconstruction boundary. Deduplicated by the fixed decision doc.
    try {
      const { ensureMycroftReadinessDecision } = require("./caseLevelDecisions");
      const result = await ensureMycroftReadinessDecision({ db, userId, projectId });
      if (result.emitted) {
        logger.info("MYCROFT_READINESS_EMITTED", { userId, projectId, ...result });
      }
    } catch (error) {
      logger.error("MYCROFT_READINESS_EMISSION_FAILED", { userId, projectId, sourceId, error: error.message });
    }
  }
);

async function allSourceSignalsComplete(db, userId, projectId) {
  try {
    const snap = await db
      .collection("users").doc(userId).collection("projects").doc(projectId)
      .collection("sourceSignals")
      .limit(100)
      .get();
    if (snap.size === 0) return false;
    for (const doc of snap.docs) {
      const status = String(doc.data().chronosStatus || doc.data().status || "").toLowerCase();
      if (status !== "complete" && status !== "complete_with_warnings") return false;
    }
    return true;
  } catch (_) {
    return false;
  }
}

function isDeveloper(request) {
  const email = request?.auth?.token?.email;
  return Boolean(
    request?.auth &&
    email &&
    request.auth.token.email_verified === true &&
    email === "archepersona@gmail.com"
  );
}

exports.repairTaskAssignmentLineage = onCall(async (request) => {
  if (!isDeveloper(request)) {
    throw new HttpsError("permission-denied", "Developer access required.");
  }
  const investigationId = String(request.data?.investigationId || "").trim();
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  const dryRun = request.data?.dryRun !== false;
  const dispatchAfterRepair = request.data?.dispatchAfterRepair === true;
  const taskManager = require("./taskManager");
  try {
    const report = await taskManager.repairTaskAssignmentLineage(investigationId, { dryRun, dispatchAfterRepair });
    logger.info("TASK_ASSIGNMENT_LINEAGE_REPAIR", {
      investigationId,
      dryRun,
      dispatchAfterRepair,
      scannedTasks: report.scannedTasks,
      eligibleRepairs: report.eligibleRepairs,
      repairedAssignments: report.repairedAssignments
    });
    return report;
  } catch (error) {
    throw new HttpsError("internal", error.message);
  }
});

exports.resumeStalledWatsonTask = onCall(async (request) => {
  if (!isDeveloper(request)) {
    throw new HttpsError("permission-denied", "Developer access required.");
  }
  const investigationId = String(request.data?.investigationId || "").trim();
  const taskId = String(request.data?.taskId || "").trim();
  if (!investigationId || !taskId) {
    throw new HttpsError("invalid-argument", "investigationId and taskId are required.");
  }
  const dryRun = request.data?.dryRun !== false;
  const processNow = request.data?.processNow === true;
  const taskManager = require("./taskManager");
  const watsonWorker = require("./watsonWorker");
  try {
    const reclaim = await taskManager.reclaimStaleWatsonTask(investigationId, taskId, { dryRun });
    if (dryRun || !reclaim.reclaimable) {
      logger.info("WATSON_STALLED_TASK_RECLAIM", { investigationId, taskId, dryRun, reclaimable: reclaim.reclaimable, reason: reclaim.reason });
      return { dryRun, reclaim };
    }
    if (!processNow) {
      return { dryRun: false, reclaim, processed: false };
    }
    const result = await watsonWorker.processTask(investigationId, taskId);
    logger.info("WATSON_STALLED_TASK_PROCESSED", { investigationId, taskId, status: result?.status });
    return { dryRun: false, reclaim, processed: true, result: { status: result?.status } };
  } catch (error) {
    logger.error("WATSON_STALLED_TASK_FAILED", { investigationId, taskId, error: error.message });
    throw new HttpsError("internal", error.message);
  }
});

exports.advanceSynthesisIfReady = onCall(async (request) => {
  if (!isDeveloper(request)) {
    throw new HttpsError("permission-denied", "Developer access required.");
  }
  const investigationId = String(request.data?.investigationId || "").trim();
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  const dryRun = request.data?.dryRun !== false;
  const taskManager = require("./taskManager");
  try {
    const report = await taskManager.advanceSynthesisIfReady(investigationId, { dryRun });
    logger.info("SYNTHESIS_ADVANCE_CHECK", {
      investigationId,
      dryRun,
      wouldStartSynthesis: report.wouldStartSynthesis,
      wouldSkipReason: report.wouldSkipReason,
      started: report.started
    });
    return report;
  } catch (error) {
    throw new HttpsError("internal", error.message);
  }
});

exports.onWatsonReportGenerationRequested = onDocumentWritten(
  {
    document: "users/{userId}/watsonReportGenerations/{generationId}",
    secrets: [geminiApiKey]
  },
  async (event) => {
    injectGeminiApiKey();
    const { userId, generationId } = event.params || {};
    const after = event.data?.after;
    const record = after && after.exists ? after.data() : null;
    if (!record || record.status !== "requested") {
      logger.info("WATSON_GENERATION_TRIGGER_SKIPPED", { userId, generationId, status: record?.status || "deleted" });
      return;
    }
    try {
      const result = await watsonReportGeneration.processGenerationRequest({
        db: require("firebase-admin/firestore").getFirestore(),
        uid: userId,
        projectId: record.projectId,
        caseId: record.caseId,
        generationId
      });
      logger.info("WATSON_GENERATION_PROCESSED", {
        userId,
        caseId: record.caseId,
        generationId,
        ...result
      });
    } catch (error) {
      logger.error("WATSON_GENERATION_PROCESS_FAILED", {
        userId,
        caseId: record?.caseId,
        generationId,
        error: error.message
      });
      await watsonReportGeneration.failGeneration({
        db: require("firebase-admin/firestore").getFirestore(),
        uid: userId,
        generationId,
        code: "WATSON_WORKER_ERROR",
        message: error.message
      }).catch(() => {});
    }
  }
);

exports.stripeWebhook = onRequest(
  { secrets: [stripeSecretKey, stripeWebhookSecret, stripeRecoveryExportPriceId, stripePremiumUnlockPriceId, stripeWatsonReportPriceId] },
  async (request, response) => {
    if (request.method !== "POST") {
      response.status(405).send("Method Not Allowed");
      return;
    }
    try {
      const Stripe = require("stripe");
      const stripe = new Stripe(stripeSecretKey.value());
      const signature = request.headers["stripe-signature"];
      if (!signature || !request.rawBody) {
        response.status(400).send("Invalid webhook request");
        return;
      }
      const event = stripe.webhooks.constructEvent(
        request.rawBody,
        signature,
        stripeWebhookSecret.value()
      );
      const result = await recoveryExportPayments.handleStripeEvent({
        db: require("firebase-admin/firestore").getFirestore(),
        stripe,
        event,
        priceId: stripeRecoveryExportPriceId.value()
      });
      const premiumResult = await premiumUnlockPayments.handleStripeEvent({
        db: require("firebase-admin/firestore").getFirestore(),
        stripe,
        event,
        priceId: stripePremiumUnlockPriceId.value()
      });
      const watsonResult = await watsonReportPayments.handleStripeEvent({
        db: require("firebase-admin/firestore").getFirestore(),
        stripe,
        event,
        priceId: stripeWatsonReportPriceId.value()
      });
      logger.info("STRIPE_WEBHOOK_PROCESSED", {
        eventId: event.id,
        eventType: event.type,
        ignored: result.ignored === true,
        premiumIgnored: premiumResult.ignored === true,
        watsonIgnored: watsonResult.ignored === true
      });
      response.status(200).json({ received: true });
    } catch (error) {
      logger.warn("STRIPE_WEBHOOK_REJECTED", {
        code: error.code || "WEBHOOK_REJECTED",
        message: error.message
      });
      response.status(400).send("Webhook rejected");
    }
  }
);

exports.getArtifactArchiveDownload = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  try {
    const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
    return await archiveExport.getDownload({
      db: require("firebase-admin/firestore").getFirestore(),
      bucket: require("firebase-admin/storage").getStorage().bucket(),
      uid: request.auth.uid,
      projectId: relationship.projectId
    });
  } catch (error) {
    throw new HttpsError("failed-precondition", error.message, error.code);
  }
});

exports.cancelArtifactArchiveExport = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { caseId, projectId } = request.data || {};
  const relationship = await resolveCaseProjectRelationship({ uid: request.auth.uid, caseId, projectId });
  return archiveExport.cancelExport({
    db: require("firebase-admin/firestore").getFirestore(),
    bucket: require("firebase-admin/storage").getStorage().bucket(),
    uid: request.auth.uid,
    projectId: relationship.projectId
  });
});

exports.scheduledArchiveExportCleanup = onSchedule(
  { schedule: "every 24 hours", timeZone: "UTC", memory: "512MiB", timeoutSeconds: 120 },
  async () => {
    const result = await archiveExport.cleanupExpiredExports({
      db: require("firebase-admin/firestore").getFirestore(),
      bucket: require("firebase-admin/storage").getStorage().bucket()
    });
    logger.info("ARCHIVE_EXPORT_CLEANUP_COMPLETE", result);
  }
);

exports.scheduledPaidExportRecovery = onSchedule(
  { schedule: "every 10 minutes", timeZone: "UTC", memory: "512MiB", timeoutSeconds: 120 },
  async () => {
    const result = await archiveExport.releaseStaleExportReservations({
      db: require("firebase-admin/firestore").getFirestore()
    });
    logger.info("PAID_EXPORT_RESERVATION_RECOVERY_COMPLETE", result);
  }
);

exports.scheduledArchiveExportContinuation = onSchedule(
  { schedule: "every 1 minutes", timeZone: "UTC", memory: "1GiB", timeoutSeconds: 300 },
  async () => {
    const result = await archiveExport.continueQueuedExports({
      db: require("firebase-admin/firestore").getFirestore(),
      bucket: require("firebase-admin/storage").getStorage().bucket()
    });
    logger.info("ARCHIVE_EXPORT_CONTINUATION_COMPLETE", result);
  }
);

exports.scheduledChronosRecovery = onSchedule(
  { schedule: "every 5 minutes", timeZone: "UTC", memory: "512MiB", timeoutSeconds: 120 },
  async () => {
    const result = await inspectChronosRecovery({ repair: true });
    logger.info("CHRONOS_RECOVERY_COMPLETE", {
      inspected: result.inspected,
      findings: result.findingCount,
      repaired: result.repairedCount,
      truncated: result.truncated
    });
  }
);

exports.scheduledRecovery = onSchedule({ schedule: "every 10 minutes", timeZone: "UTC" }, async (event) => {
  logger.info("SCHEDULED_RECOVERY_START");

  try {
    const { getFirestore } = require("firebase-admin/firestore");
    const db = getFirestore();
    const userSnaps = await db.collection("users").get();
    const projectIds = [];
    for (const userDoc of userSnaps.docs) {
      const uid = userDoc.id;
      const projectSnaps = await db
        .collection("users").doc(uid)
        .collection("projects")
        .get();
      for (const projDoc of projectSnaps.docs) {
        projectIds.push(projDoc.id);
      }
    }

    let totalRecovered = 0;
    let totalErrors = 0;
    for (const projectId of projectIds) {
      try {
        const results = await executeQueueRecovery(projectId);
        totalRecovered += results.recoveredCount;
      } catch (error) {
        totalErrors++;
        logger.error("SCHEDULED_RECOVERY_PROJECT_FAILED", { projectId, error: error.message });
      }
    }

    logger.info("SCHEDULED_RECOVERY_COMPLETE", {
      message: "SCHEDULED_RECOVERY_COMPLETE",
      projectsProcessed: projectIds.length,
      recovered: totalRecovered,
      errors: totalErrors
    });
  } catch (error) {
    logger.error("SCHEDULED_RECOVERY_FAILED", {
      message: "SCHEDULED_RECOVERY_FAILED",
      error: error.message
    });
  }
});

// ---------------------------------------------------------------------------
// Ask Sherlock: temporal retrieval surfaces
// ---------------------------------------------------------------------------

// Deterministic UTC date label for earliest-occurrence answers
// (e.g. "May 16, 2026"). Never local time; never a model output.
function formatOriginDate(isoTimestamp) {
  const ms = Date.parse(String(isoTimestamp || ""));
  if (!Number.isFinite(ms)) return String(isoTimestamp || "an unknown date");
  const d = new Date(ms);
  const months = ["January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"];
  return `${months[d.getUTCMonth()]} ${d.getUTCDate()}, ${d.getUTCFullYear()}`;
}

function temporalSummaryText(summary) {
  const parts = [];
  if (summary.tier) parts.push(`tier:${summary.tier}`);
  if (summary.dateKey) parts.push(`date:${summary.dateKey}`);
  if (summary.narrative) parts.push(summary.narrative);
  const sections = summary.sections || {};
  for (const value of Object.values(sections)) {
    if (Array.isArray(value)) parts.push(value.filter((v) => typeof v === "string").join(", "));
    else if (typeof value === "string") parts.push(value);
  }
  if (Array.isArray(summary.evidenceIds)) parts.push(summary.evidenceIds.join(" "));
  if (Array.isArray(summary.sourceIds)) parts.push(summary.sourceIds.join(" "));
  return parts.filter(Boolean).join(" ");
}

function matchedTermsInText(text, terms) {
  const lower = text.toLowerCase();
  return [...new Set(terms.filter((t) => t.length >= 2 && lower.includes(t)))].slice(0, 6);
}

/**
 * Search Chronos temporal summaries (day/week/month/year tiers) and timeline
 * events for query matches, returning synthetic evidence windows so Ask
 * Sherlock can answer from recovered project history even when no single
 * artifact contains the answer.
 */
async function searchTemporalSurfaces(uid, projectId, expandedQuery) {
  const windows = [];
  let summaryCount = 0;
  let summaryHits = 0;
  let timelineCount = 0;
  let timelineHits = 0;
  if (!projectId || typeof projectId !== "string" || !projectId.trim()) {
    return { windows, summaryCount, summaryHits, timelineCount, timelineHits };
  }

  const db = require("firebase-admin/firestore").getFirestore();
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const terms = expandedQuery.expandedTerms;
  const phrases = expandedQuery.phrases || [];

  try {
    const snap = await projectBase.collection("temporalSummaries").limit(150).get();
    summaryCount = snap.size;
    for (const doc of snap.docs) {
      const d = doc.data();
      if (d.chronosSummary !== true) continue;
      const text = temporalSummaryText(d);
      const score = scoreText(text, terms) + scorePhrases(text, phrases);
      if (score <= 0) continue;
      summaryHits++;
      const snippet = extractRelevantSnippet(text, terms, 1000);
      windows.push({
        excerpt: snippet,
        snippet: snippet.slice(0, 400),
        matchedTerms: matchedTermsInText(text, terms),
        score,
        artifactId: `summary:${doc.id}`,
        conversationTitle: `${d.tier || "summary"} summary ${d.dateKey || doc.id}`,
        sourceId: (d.sourceIds || [])[0] || null,
        type: "summary",
        startOffset: 0,
        endOffset: snippet.length
      });
    }
  } catch (err) {
    logger.warn("SHERLOCK_SUMMARY_SEARCH_FAILED", { error: err.message });
  }

  try {
    const snap = await projectBase.collection("timelineEvents").limit(250).get();
    timelineCount = snap.size;
    for (const doc of snap.docs) {
      const d = doc.data();
      const text = [d.title, d.eventType, d.evidenceType, d.conversationId].filter(Boolean).join(" ");
      const score = scoreText(text, terms) + scorePhrases(text, phrases);
      if (score <= 0) continue;
      timelineHits++;
      const snippet = extractRelevantSnippet(text, terms, 600);
      windows.push({
        excerpt: snippet,
        snippet: snippet.slice(0, 300),
        matchedTerms: matchedTermsInText(text, terms),
        score: Math.round(score * 0.9 * 10) / 10,
        artifactId: `timeline:${doc.id}`,
        conversationTitle: d.title || `Timeline event ${doc.id}`,
        sourceId: d.sourceId || null,
        type: "timeline",
        startOffset: 0,
        endOffset: snippet.length
      });
    }
  } catch (err) {
    logger.warn("SHERLOCK_TIMELINE_SEARCH_FAILED", { error: err.message });
  }

  return { windows, summaryCount, summaryHits, timelineCount, timelineHits };
}

// ---------------------------------------------------------------------------
// Ask Sherlock: summary-first retrieval for history/date questions
// ---------------------------------------------------------------------------

async function resolveCanonicalInvestigationId(db, caseId) {
  if (!caseId) return null;
  const snap = await db.collection("investigations").where("caseId", "==", caseId).limit(20).get();
  const docs = snap.docs.map((doc) => ({ id: doc.id, ...doc.data() }));
  return docs.find((doc) => !String(doc.id).startsWith("chat_")) || docs[0] || null;
}

/**
 * Summary-first retrieval for history/date questions. Reads temporal
 * summaries, timeline events, the case-level Wiggins structure decision, and
 * the investigation synthesis summary — all fast collection/doc reads. Raw
 * artifact scanning is NOT performed here; callers use boundedRawFallback
 * only when these surfaces come back empty.
 */
async function summaryFirstRetrieval({ db, uid, projectId, expandedQuery, caseId }) {
  const windows = [];
  let summaryCount = 0;
  let summaryHits = 0;
  let timelineCount = 0;
  let timelineHits = 0;
  let wigginsThreadHits = 0;
  let synthesisSummary = null;
  let dateRangeSearched = null;
  let corpusCounts = {};

  if (!projectId || typeof projectId !== "string" || !projectId.trim()) {
    return { windows, summaryCount, summaryHits, timelineCount, timelineHits, wigginsThreadHits, synthesisSummary, dateRangeSearched, corpusCounts };
  }

  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const terms = expandedQuery.expandedTerms;
  const phrases = expandedQuery.phrases || [];

  try {
    const snap = await projectBase.collection("temporalSummaries").limit(150).get();
    summaryCount = snap.size;
    let from = null;
    let to = null;
    for (const doc of snap.docs) {
      const d = doc.data();
      if (d.chronosSummary !== true) continue;
      if (d.periodStart) from = from && from < d.periodStart ? from : d.periodStart;
      if (d.periodEnd) to = to && to > d.periodEnd ? to : d.periodEnd;
      const text = temporalSummaryText(d);
      const score = scoreText(text, terms) + scorePhrases(text, phrases);
      if (score <= 0) continue;
      summaryHits++;
      const snippet = extractRelevantSnippet(text, terms, 1200);
      windows.push({
        excerpt: snippet,
        snippet: snippet.slice(0, 400),
        matchedTerms: matchedTermsInText(text, terms),
        score,
        artifactId: `summary:${doc.id}`,
        conversationTitle: `${d.tier || "summary"} summary ${d.dateKey || doc.id}`,
        sourceId: (d.sourceIds || [])[0] || null,
        type: "summary",
        startOffset: 0,
        endOffset: snippet.length
      });
    }
    if (from || to) dateRangeSearched = { from: from || to, to: to || from };
  } catch (err) {
    logger.warn("SHERLOCK_SUMMARY_FIRST_SUMMARIES_FAILED", { error: err.message });
  }

  try {
    const snap = await projectBase.collection("timelineEvents").limit(250).get();
    timelineCount = snap.size;
    for (const doc of snap.docs) {
      const d = doc.data();
      const text = [d.title, d.eventType, d.evidenceType, d.conversationId].filter(Boolean).join(" ");
      const score = scoreText(text, terms) + scorePhrases(text, phrases);
      if (score <= 0) continue;
      timelineHits++;
      const snippet = extractRelevantSnippet(text, terms, 600);
      windows.push({
        excerpt: snippet,
        snippet: snippet.slice(0, 300),
        matchedTerms: matchedTermsInText(text, terms),
        score: Math.round(score * 0.9 * 10) / 10,
        artifactId: `timeline:${doc.id}`,
        conversationTitle: d.title || `Timeline event ${doc.id}`,
        sourceId: d.sourceId || null,
        type: "timeline",
        startOffset: 0,
        endOffset: snippet.length
      });
    }
  } catch (err) {
    logger.warn("SHERLOCK_SUMMARY_FIRST_TIMELINE_FAILED", { error: err.message });
  }

  // Case-level Wiggins structure decision: detected threads + corpus counts.
  try {
    const canonical = await resolveCanonicalInvestigationId(db, caseId);
    if (canonical) {
      const decisionSnap = await db
        .collection("investigations").doc(canonical.id)
        .collection("decisions").doc("wiggins_case_structure").get();
      if (decisionSnap.exists) {
        const decision = decisionSnap.data();
        const meta = decision.metadata || {};
        const threads = Array.isArray(meta.threads) ? meta.threads : [];
        if (threads.length) {
          wigginsThreadHits = threads.length;
          windows.push({
            excerpt: `Detected case structure threads: ${threads.slice(0, 6).map((t) => `${t.term} (${t.count})`).join("; ")}.`,
            snippet: `Detected case structure threads: ${threads.slice(0, 6).map((t) => `${t.term} (${t.count})`).join("; ")}.`,
            matchedTerms: threads.slice(0, 6).map((t) => t.term),
            score: 8 + Math.min(threads.length, 6),
            artifactId: "wiggins:structure",
            conversationTitle: "Agent Wiggins - case structure",
            sourceId: null,
            type: "structure",
            startOffset: 0,
            endOffset: 0
          });
        }
        corpusCounts = {
          artifactCount: Number(meta.artifactCount) || 0,
          conversationCount: Number(meta.conversationCount) || 0,
          messageCount: Number(meta.messageCount) || 0
        };
      }

      // Report summary / initial breakdown surface: investigation synthesis.
      const synthSnap = await db
        .collection("investigations").doc(canonical.id)
        .collection("synthesis").doc("latest").get().catch(() => null);
      if (synthSnap && synthSnap.exists) {
        const summary = String(synthSnap.data().summary || synthSnap.data().conclusion || "").trim();
        if (summary) {
          synthesisSummary = summary.slice(0, 1200);
          windows.push({
            excerpt: synthesisSummary,
            snippet: synthesisSummary.slice(0, 400),
            matchedTerms: [],
            score: 6,
            artifactId: "synthesis:latest",
            conversationTitle: "Investigation synthesis summary",
            sourceId: null,
            type: "synthesis",
            startOffset: 0,
            endOffset: synthesisSummary.length
          });
        }
      }
    }
  } catch (err) {
    logger.warn("SHERLOCK_SUMMARY_FIRST_WIGGINS_FAILED", { error: err.message });
  }

  return { windows, summaryCount, summaryHits, timelineCount, timelineHits, wigginsThreadHits, synthesisSummary, dateRangeSearched, corpusCounts };
}

/**
 * Aggressively bounded raw artifact fallback for summary-first retrieval.
 * Runs under a hard timeout so a transcript scan can never cause the function
 * deadline; extraction is capped to a few artifacts with small windows.
 */
async function boundedRawFallback({ uid, projectId, expandedQuery, timeoutMs = 8000 }) {
  let search = null;
  let timedOut = false;
  try {
    search = await Promise.race([
      searchArtifacts({
        uid,
        projectId,
        query: (expandedQuery.terms || []).join(" "),
        expandedQuery,
        maxResults: 5,
        maxContentPerArtifact: 1500
      }),
      new Promise((resolve) => setTimeout(() => resolve(null), timeoutMs))
    ]);
  } catch (_) {
    search = null;
  }
  if (search === null) {
    timedOut = true;
    logger.warn("SHERLOCK_RAW_FALLBACK_SKIPPED", { timedOut: true, timeoutMs });
    return { attempted: true, timedOut, hits: 0, windows: [], artifacts: null };
  }
  if (!search.artifacts || search.artifacts.length === 0) {
    return { attempted: true, timedOut, hits: 0, windows: [], artifacts: null };
  }
  const windows = [];
  for (const a of search.artifacts) {
    const content = artifactEvidenceContent(a);
    if (content.length < 50) continue;
    const extracted = extractEvidenceWindows(content, expandedQuery.expandedTerms, {
      contextChars: 300,
      maxWindows: 2,
      phrases: expandedQuery.phrases,
      boostStartHistory: true
    });
    for (const w of extracted) {
      windows.push({
        ...w,
        artifactId: a.artifactId,
        conversationTitle: a.title || a.displayName || a.fileName || a.artifactId,
        sourceId: a.sourceId,
        type: a.type
      });
    }
  }
  windows.sort((a, b) => b.score - a.score);
  return {
    attempted: true,
    timedOut,
    hits: windows.length,
    windows: windows.slice(0, 4),
    artifacts: search.artifacts
  };
}

exports.sherlockChat = onCall(
  { secrets: [geminiApiKey] },
  async (request) => {
  injectGeminiApiKey();
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to use SHERLOCK chat.");
  }
  const { message, caseId, projectId } = request.data;
  let investigationId = request.data.investigationId || null;
  if (!message || typeof message !== "string" || message.trim().length === 0) {
    throw new HttpsError("invalid-argument", "Message must be a non-empty string.");
  }


  try {
    const relationship = await resolveCaseProjectRelationship({
      uid: request.auth.uid,
      caseId,
      projectId
    });
    if (investigationId) {
      // Ownership is enforced (throws on access denial); binding is not.
      // A user-owned investigation bound to a different case/project is
      // stale client context — drop it and answer from the active case
      // instead of failing the whole request.
      try {
        const bound = await resolveBoundInvestigation({
          uid: request.auth.uid,
          investigationId,
          caseId,
          projectId
        });
        if (bound.dropped) {
          logger.warn("SHERLOCK_INVESTIGATION_BINDING_MISMATCH", {
            investigationId,
            expected: { caseId, projectId },
            actual: bound.actual,
            reason: bound.reason
          });
          investigationId = null;
        }
      } catch (error) {
        throw new HttpsError(
          "permission-denied",
          "You do not have access to this investigation.",
          error.code || "INVESTIGATION_ACCESS_DENIED"
        );
      }
    }
    const plan = modelRouter.resolve({
      capability: "balanced",
      purpose: "user_chat",
      agent: "sherlock",
      investigationId: investigationId || null,
      maxLatencyMs: 2500,
      allowFallback: true,
      priority: "normal"
    });

    if (plan.strategy === "deny" || plan.strategy === "escalate") {
      logger.warn("SHERLOCK_CHAT_ROUTE_DENIED", { decisionId: plan.decisionId, reasonCodes: plan.reasonCodes });
      return { response: "SHERLOCK chat is currently unavailable due to routing constraints. Please try again later." };
    }

    // Readiness gate: a case that is still indexing (or has sources that never
    // completed) must never present a partial-case answer as authoritative.
    // Incomplete evidence state != completed-case search.
    {
      const readiness = await checkIndexingReadiness({
        db: require("firebase-admin/firestore").getFirestore(),
        uid: request.auth.uid,
        projectId: relationship.projectId
      });
      if (!readiness.ready) {
        const blocked = buildIndexingWarningResponse(readiness);
        logger.info("SHERLOCK_CHAT_BLOCKED_INDEXING", {
          userId: request.auth.uid,
          caseId: relationship.caseId,
          projectId: relationship.projectId,
          query: message.trim(),
          state: readiness.state,
          reason: readiness.reason,
          counts: readiness.counts
        });
        return {
          response: blocked.response,
          confidence: blocked.confidence,
          searchedCount: 0,
          indexing: { state: readiness.state, counts: readiness.counts }
        };
      }
    }

    // Load synthesis data if investigationId is provided
    let synthesis = null;
    if (investigationId) {
      try {
        const { getFirestore } = require("firebase-admin/firestore");
        const synSnap = await getFirestore()
          .collection("investigations")
          .doc(investigationId)
          .collection("synthesis")
          .doc("latest")
          .get();
        if (synSnap.exists) {
          const data = synSnap.data();
          synthesis = {
            status: data.status,
            summary: data.summary,
            conclusion: data.conclusion,
            confidence: data.confidence,
            evidenceQuality: data.evidenceQuality,
            keyFindings: data.keyFindings || [],
            contradictions: data.contradictions || [],
            specialistSummaries: data.specialistSummaries || null,
            recommendations: data.recommendations || []
          };
        }
      } catch (err) {
        logger.warn("SHERLOCK_SYNTHESIS_LOAD_FAILED", { investigationId, error: err.message });
      }
    }

    // Load investigation context
    const investigationContext = await loadInvestigationContext(investigationId);
    const userName = request.auth.token?.name || request.auth.displayName || null;
    const totalStart = Date.now();

    // Search artifacts for relevant content
    let artifactResults = null;
    let evidenceWindows = null;
    let confidence = null;
    let erieKnowledgeBlock = null;
    let erieDependencyBlock = null;
    let erieTargetBlock = null;
    let erieCommitmentBlock = null;
    let searchedCount = 0;
    const terms = normalizeQueryTerms(message);
    // Query expansion: base terms + project-history phrases + alias variants
    // (ARC -> arca / arche / archetron / "arc engine", ...) so retrieval does
    // not depend on the exact naming used in the evidence.
    const expandedQuery = expandQueryTerms(message);
    let dateRangeSearched = null;
    const temporalStats = { summaryCount: 0, summaryHits: 0, timelineCount: 0, timelineHits: 0 };
    const artifactStats = { rawArtifactHits: 0, messageBodyHits: 0 };
    // v2 cases have no projectId bound on the case; search the project the client is actively using.
    const searchProjectId = relationship.projectId ||
      (typeof projectId === "string" && projectId.trim() ? projectId.trim() : null);

    // Case cognition readiness: deterministic READ-ONLY projection of the
    // existing lifecycle state (ingestion, Chronos, nouns, ERIE, summaries).
    // Read before retrieval so an evidence-insufficient answer produced
    // against incomplete cognition is never presented as a completed-case
    // investigation. Zero model calls; never triggers processing.
    let caseCognition = null;
    let cognitionNote = null;
    try {
      const { readCaseCognition, buildCognitionNote } = require("./caseCognitionReadiness");
      caseCognition = await readCaseCognition({ db: require("firebase-admin/firestore").getFirestore(), uid: request.auth.uid, projectId: searchProjectId });
    } catch (cognitionError) {
      logger.warn("SHERLOCK_COGNITION_READINESS_FAILED", { error: cognitionError.message });
      caseCognition = null;
    }

    // History/date questions use fast summary-first retrieval: temporal
    // summaries, timeline events, Wiggins case-level threads, and the
    // synthesis summary — raw artifact scanning only as a bounded fallback,
    // so a transcript scan can never cause the function deadline.
    // Temporal scope resolution runs for every question: a resolvable scope
    // (year/month/week/day) activates the temporal hierarchy path even when
    // the question lacks history keywords, so "What happened in 2026?" starts
    // at the YEAR summary rather than the raw corpus.
    const { resolveTemporalScope } = require("./temporalScopeResolver");
    const resolvedScope = resolveTemporalScope(message.trim());
    const isHistory = isHistoryQuestion(message.trim()) || Boolean(resolvedScope);
    if (caseCognition) {
      const { buildCognitionNote } = require("./caseCognitionReadiness");
      cognitionNote = buildCognitionNote({ cognition: caseCognition, isTemporalQuestion: isHistory });
    }

    // TEMPORAL-ORIGIN specialization: deterministic earliest-occurrence
    // retrieval. For "when did X start?" / "when was X first mentioned?"
    // search canonical evidence for the EARLIEST occurrence of the subject —
    // never narrative summary prose, never relevance ranking as chronology.
    // Zero model calls; read-only (noun manifests + canonical artifacts).
    let temporalOrigin = null;
    let earliestOrigin = null;
    try {
      const { detectTemporalOriginIntent } = require("./temporalOriginIntent");
      temporalOrigin = detectTemporalOriginIntent(message.trim());
      if (temporalOrigin) {
        const { lookupEarliestOccurrence } = require("./earliestOccurrenceSearch");
        earliestOrigin = await lookupEarliestOccurrence({
          db: require("firebase-admin/firestore").getFirestore(),
          uid: request.auth.uid,
          projectId: searchProjectId,
          terms: temporalOrigin.subjectTerms,
          aliases: temporalOrigin.aliases,
          intent: temporalOrigin.intent,
          resolveAmbiguous: temporalOrigin.intent === "origin" ? async ({ subject, candidates }) => {
            // ONE bounded contextual-disambiguation call: which of these
            // candidate contexts refer to the subject entity intended by the
            // question? Never determines chronology or truth.
            const { generateGemini } = require("./geminiRouter");
            const list = candidates.map((c) => `[${c.id}] (${c.timestamp || "undated"}): ${c.context}`).join("\n\n");
            const prompt = `Question asks when the subject "${subject}" was started/created. Which of the following contexts, if any, refer to "${subject}" as a project, product, or named entity (NOT as a common noun, shape, or unrelated usage)? Reply with only the bracketed ids that qualify, comma-separated, or "none".\n\n${list}`;
            const gen = await generateGemini({ purpose: "chat", agent: "sherlock", temperature: 0.0, maxOutputTokens: 200 },
              prompt, { systemInstruction: "Reply with ids only.", temperature: 0.0, maxOutputTokens: 200 });
            const ids = String(gen.text || "").match(/\[([^\]]+)\]/g) || [];
            return ids.map((m) => m.replace(/^\[|\]$/g, ""));
          } : null
        });
      }
    } catch (originError) {
      logger.warn("SHERLOCK_TEMPORAL_ORIGIN_FAILED", { error: originError.message });
      temporalOrigin = null;
      earliestOrigin = null;
    }

    let retrievalMode = isHistory ? "summary_first" : "standard";
    let wigginsThreadHits = 0;
    let rawFallbackUsed = false;
    let rawFallbackTimedOut = false;
    let rawFallbackHits = 0;
    const retrievalStart = Date.now();

    // Earliest-occurrence path: deterministic canonical-evidence search that
    // PRECEDES narrative summary retrieval for temporal-origin questions.
    const originPathUsed = Boolean(
      temporalOrigin && earliestOrigin && earliestOrigin.occurrences.dated.length
    );
    if (originPathUsed) {
      const { classifyOriginContext } = require("./earliestOccurrenceSearch");
      const dated = earliestOrigin.occurrences.dated;
      const earliest = dated[0];
      const originCls = classifyOriginContext(earliest.context);
      const priorActivity = originCls === "PRIOR_ACTIVITY_REFERENCED";
      const originWindows = [{
        excerpt: earliest.context,
        snippet: earliest.context.slice(0, 400),
        matchedTerms: [earliest.matchedTerm],
        score: 10,
        artifactId: earliest.artifactId,
        conversationTitle: `Earliest occurrence of ${temporalOrigin.subject} (${earliest.timestamp || "undated"})`,
        sourceId: earliest.sourceId,
        type: "artifact",
        startOffset: Math.max(0, earliest.index - 120),
        endOffset: earliest.index + 280
      }];
      // One bounded backward expansion: when the earliest occurrence refers
      // to prior activity, include the second-earliest candidate so the
      // interpretation can compare.
      let backwardExpansionUsed = false;
      if (temporalOrigin.intent === "origin" && dated.length > 1) {
        if (originCls !== "START_SUPPORTED") {
          const second = dated[1];
          originWindows.push({
            excerpt: second.context,
            snippet: second.context.slice(0, 400),
            matchedTerms: [second.matchedTerm],
            score: 8,
            artifactId: second.artifactId,
            conversationTitle: `Next-earliest occurrence of ${temporalOrigin.subject} (${second.timestamp || "undated"})`,
            sourceId: second.sourceId,
            type: "artifact",
            startOffset: Math.max(0, second.index - 120),
            endOffset: second.index + 280
          });
          backwardExpansionUsed = true;
        }
      }
      evidenceWindows = originWindows;
      retrievalMode = temporalOrigin.intent === "first_mention" ? "earliest_occurrence" : "earliest_relevant_occurrence";
      confidence = computeConfidence(evidenceWindows);
      searchedCount = earliestOrigin.candidateCount;

      const originDiagnostics = {
        retrievalMode,
        temporalIntent: temporalOrigin.intent,
        subjectTerms: temporalOrigin.subjectTerms,
        aliases: temporalOrigin.aliases,
        occurrenceCount: earliestOrigin.occurrences.dated.length,
        undatedOccurrenceCount: earliestOrigin.occurrences.undated.length,
        lexicalOccurrenceCount: earliestOrigin.lexicalOccurrenceCount || 0,
        relevantOccurrenceCount: earliestOrigin.relevantOccurrenceCount || 0,
        rejectedOccurrenceCount: earliestOrigin.rejectedOccurrenceCount || 0,
        ambiguousOccurrenceCount: earliestOrigin.ambiguousOccurrenceCount || 0,
        contextualDisambiguation: Boolean(earliestOrigin.contextualDisambiguation),
        disambiguationModelCalls: earliestOrigin.disambiguationModelCalls || 0,
        earliestLexicalEvidenceId: earliestOrigin.earliestLexicalEvidenceId || null,
        earliestEvidenceId: earliest.artifactId,
        earliestTimestamp: earliest.timestamp,
        earliestRelevantEvidenceId: earliestOrigin.earliestRelevantEvidenceId || null,
        earliestRelevantTimestamp: earliestOrigin.earliestRelevantTimestamp || null,
        documentedStartDate: earliestOrigin.earliestRelevantTimestamp || null,
        originClassification: originCls,
        priorActivityReferenced: priorActivity,
        rejectedCandidates: (earliestOrigin.rejectedCandidates || []).slice(0, 10),
        backwardExpansionUsed,
        fallbackReason: null,
        retrievalMs: Date.now() - retrievalStart
      };
      logger.info("SHERLOCK_TEMPORAL_ORIGIN", originDiagnostics);

      if (temporalOrigin.intent === "first_mention" || temporalOrigin.intent === "origin") {
        // Deterministic answer from the canonical evidence date. For ORIGIN
        // questions the earliest contextually relevant evidence IS the
        // documented start date — no explicit "I started today" language is
        // required, and the model can never discard the deterministic date.
        const dateLabel = formatOriginDate(earliest.timestamp);
        let responseText;
        if (temporalOrigin.intent === "first_mention") {
          responseText = `The earliest ${temporalOrigin.subject} mention I found is from ${dateLabel}.`;
        } else {
          responseText = `The earliest evidence I found of you working on ${temporalOrigin.subject} is from ${dateLabel}.`;
          if (priorActivity) {
            responseText += ` That evidence indicates the work may have begun earlier, but this is the earliest evidence in this case.`;
          }
        }
        const citations = evidenceWindows.map((w) => ({
          artifactId: w.artifactId,
          sourceId: w.sourceId,
          title: w.conversationTitle,
          type: w.type || null
        }));
        return {
          response: responseText,
          synthesis: synthesis || undefined,
          investigationId: investigationId || undefined,
          citations,
          evidence: evidenceWindows.map((w) => ({
            conversation: w.conversationTitle,
            excerpt: w.excerpt.slice(0, 300),
            score: w.score,
            matchedTerms: w.matchedTerms
          })),
          confidence,
          searchedCount,
          diagnostics: originDiagnostics
        };
      }
    }

    if (isHistory && !originPathUsed) {
      try {
        const db = require("firebase-admin/firestore").getFirestore();
        // Temporal hierarchy first: when the question resolves to a temporal
        // scope, investigation STARTS at the highest relevant summary and
        // descends only when the scoped summary does not match.
        const { resolveTemporalScope } = require("./temporalScopeResolver");
        const { readSummaryHierarchyAtScope } = require("./temporalHierarchyRetrieval");
        const scope = resolvedScope;
        let summaryFirst = null;
        let hierarchyUsed = false;
        let hierarchyDescended = false;
        let hierarchyLevel = null;
        if (scope) {
          try {
            const scoped = await readSummaryHierarchyAtScope({
              db,
              uid: request.auth.uid,
              projectId: searchProjectId,
              scope,
              expandedQuery
            });
            if (scoped.windows.length > 0) {
              hierarchyUsed = true;
              hierarchyDescended = scoped.descended;
              hierarchyLevel = scoped.level;
              temporalStats.summaryCount = scoped.summariesRead + scoped.childSummariesRead;
              temporalStats.summaryHits = scoped.windows.length;
              summaryFirst = { windows: scoped.windows, summaryCount: 0, summaryHits: 0 };
              retrievalMode = scoped.descended ? "temporal_hierarchy_descended" : "temporal_hierarchy";
            }
          } catch (err) {
            logger.warn("SHERLOCK_TEMPORAL_HIERARCHY_FAILED", { error: err.message });
          }
        }
        if (!hierarchyUsed) {
          summaryFirst = await summaryFirstRetrieval({
            db,
            uid: request.auth.uid,
            projectId: searchProjectId,
            expandedQuery,
            caseId: relationship.caseId
          });
          temporalStats.summaryCount = summaryFirst.summaryCount;
          temporalStats.summaryHits = summaryFirst.summaryHits;
          temporalStats.timelineCount = summaryFirst.timelineCount;
          temporalStats.timelineHits = summaryFirst.timelineHits;
          wigginsThreadHits = summaryFirst.wigginsThreadHits;
          searchedCount = summaryFirst.corpusCounts?.artifactCount || 0;
          dateRangeSearched = summaryFirst.dateRangeSearched || null;

          if (summaryFirst.windows.length === 0) {
            // No summary/timeline/thread surface matched — bounded raw fallback.
            const fallback = await boundedRawFallback({
              uid: request.auth.uid,
              projectId: searchProjectId,
              expandedQuery
            });
            rawFallbackUsed = fallback.attempted;
            rawFallbackTimedOut = fallback.timedOut;
            rawFallbackHits = fallback.hits;
            summaryFirst.windows.push(...fallback.windows);
            artifactResults = fallback.artifacts;
            if (fallback.timedOut) retrievalMode = "summary_first_raw_timed_out";
            else if (fallback.hits > 0) retrievalMode = "summary_first_with_raw_fallback";
          }

          if (summaryFirst.windows.length > 0) {
            summaryFirst.windows.sort((a, b) => b.score - a.score);
            evidenceWindows = summaryFirst.windows.slice(0, 12);
            confidence = computeConfidence(evidenceWindows);
            logger.info("SHERLOCK_EVIDENCE_WINDOWS", {
              windows: evidenceWindows.length,
              confidence: confidence.level,
              retrievalMode,
              summaryHits: temporalStats.summaryHits,
              timelineHits: temporalStats.timelineHits,
              wigginsThreadHits
            });
          }
        } else {
          summaryFirst.windows.sort((a, b) => b.score - a.score);
          evidenceWindows = summaryFirst.windows.slice(0, 12);
          confidence = computeConfidence(evidenceWindows);
          searchedCount = 0;
          logger.info("SHERLOCK_TEMPORAL_HIERARCHY_WINDOWS", {
            windows: evidenceWindows.length,
            level: hierarchyLevel,
            descended: hierarchyDescended,
            scopeLevel: scope.level,
            confidence: confidence.level,
            retrievalMode
          });
        }
      } catch (err) {
        logger.warn("SHERLOCK_SUMMARY_FIRST_FAILED", { error: err.message });
      }
    } else {
      try {
        const { artifacts, searchedCount: count, queryInfo, dateRangeSearched: range, stats } = await searchArtifacts({
          uid: request.auth.uid,
          projectId: searchProjectId,
          query: message.trim(),
          expandedQuery,
          maxResults: 10,
          maxContentPerArtifact: 4000
        });
        searchedCount = count || 0;
        dateRangeSearched = range || null;
        if (stats) {
          artifactStats.rawArtifactHits = stats.rawArtifactHits || 0;
          artifactStats.messageBodyHits = stats.messageBodyHits || 0;
        }
        if (artifacts && artifacts.length > 0) {
          artifactResults = artifacts;
          logger.info("SHERLOCK_ARTIFACT_SEARCH", { matches: artifacts.length, searchedCount, variants: queryInfo?.variants?.length || 0 });
        }
      } catch (err) {
        logger.warn("SHERLOCK_ARTIFACT_SEARCH_FAILED", { error: err.message });
      }

      // Evidence packet: ranked windows from artifact content, temporal
      // summaries, and timeline events (each with source title, ids, snippets).
      try {
        const allWindows = [];
        if (artifactResults && artifactResults.length > 0) {
          for (const a of artifactResults) {
            const content = artifactEvidenceContent(a);
            if (content.length < 50) continue;
            const windows = extractEvidenceWindows(content, expandedQuery.expandedTerms, {
              contextChars: 500,
              maxWindows: 4,
              phrases: expandedQuery.phrases,
              decisionTerms: expandedQuery.decisionTerms,
              decisionPhrases: expandedQuery.decisionPhrases,
              boostStartHistory: true
            });
            for (const w of windows) {
              allWindows.push({
                ...w,
                artifactId: a.artifactId,
                conversationTitle: a.title || a.displayName || a.fileName || a.artifactId,
                sourceId: a.sourceId,
                type: a.type
              });
            }
          }
        }
        if (searchProjectId) {
          const temporal = await searchTemporalSurfaces(request.auth.uid, searchProjectId, expandedQuery);
          temporalStats.summaryCount = temporal.summaryCount;
          temporalStats.summaryHits = temporal.summaryHits;
          temporalStats.timelineCount = temporal.timelineCount;
          temporalStats.timelineHits = temporal.timelineHits;
          allWindows.push(...temporal.windows);
        }
        if (allWindows.length > 0) {
          // Rank: direct artifact hits first, then start-history language,
          // then temporal/summary hits — later relevant hits outrank arbitrary
          // early excerpts because scores are evidence-driven, not positional.
          allWindows.sort((a, b) => b.score - a.score);
          evidenceWindows = allWindows.slice(0, 12);
          confidence = computeConfidence(evidenceWindows);
          logger.info("SHERLOCK_EVIDENCE_WINDOWS", { windows: evidenceWindows.length, confidence: confidence.level, ...temporalStats });
        }

        // Noun-layer descent (prototype): when the standard retrieval surface
        // produced no windows but the case noun index knows the question's
        // nouns exist, descend into the noun-linked canonical evidence instead
        // of treating the miss as absence. The noun surface is a routing layer
        // only — the evidence answers the question.
        if (!evidenceWindows || evidenceWindows.length === 0) {
          try {
            const nounLookup = await nounSummary.lookupNounEvidence({
              db,
              uid: request.auth.uid,
              projectId: searchProjectId,
              questionNouns: nounSummary.resolveQuestionNouns(message)
            });
            const matched = (nounLookup.matches || []).slice(0, 4);
            if (nounLookup.ready && matched.length) {
              const materializedMatches = matched.filter((m) => m.materialized);
              const existenceMatches = matched.filter((m) => !m.materialized);
              if (materializedMatches.length) {
                logger.info("NOUN_LOOKUP_MATERIALIZED", {
                  caseId: relationship.caseId,
                  projectId: searchProjectId,
                  matchedNouns: materializedMatches.map((m) => m.normalizedNoun),
                  sumScores: materializedMatches.map((m) => m.sumScore),
                  novelScores: materializedMatches.map((m) => m.novelScore)
                });
              }
              if (existenceMatches.length) {
                logger.info("NOUN_LOOKUP_EXISTENCE", {
                  caseId: relationship.caseId,
                  projectId: searchProjectId,
                  existenceNouns: existenceMatches.map((m) => m.normalizedNoun),
                  sumScores: existenceMatches.map((m) => m.sumScore),
                  novelScores: existenceMatches.map((m) => m.novelScore)
                });
              }
              if (nounLookup.promoted && nounLookup.promoted.length) {
                logger.info("NOUN_PROMOTED_ON_DEMAND", {
                  caseId: relationship.caseId,
                  projectId: searchProjectId,
                  promotedNouns: nounLookup.promoted
                });
              }
              const refs = [...new Set(matched.flatMap((m) => m.evidenceRefs || []))].slice(0, 3);
              const projectBase = db.collection("users").doc(request.auth.uid).collection("projects").doc(searchProjectId);
              const records = await readProjectArtifacts(projectBase).catch(() => []);
              const byId = new Map(records.map((r) => [r.id, r]));
              let descended = 0;
              for (const artifactId of refs) {
                const record = byId.get(artifactId);
                if (!record) continue;
                const content = artifactEvidenceContent(record.data || {});
                if (content.length < 50) continue;
                const windows = extractEvidenceWindows(content, expandedQuery.expandedTerms, {
                  contextChars: 500,
                  maxWindows: 4,
                  phrases: expandedQuery.phrases,
                  decisionTerms: expandedQuery.decisionTerms,
                  decisionPhrases: expandedQuery.decisionPhrases,
                  boostStartHistory: true
                });
                for (const w of windows) {
                  allWindows.push({
                    ...w,
                    artifactId,
                    conversationTitle: record.data?.title || record.data?.fileName || artifactId,
                    sourceId: record.data?.sourceId,
                    type: record.data?.type
                  });
                }
                descended++;
              }
              if (allWindows.length > 0) {
                allWindows.sort((a, b) => b.score - a.score);
                evidenceWindows = allWindows.slice(0, 12);
                confidence = computeConfidence(evidenceWindows);
              }
              logger.info("NOUN_LOOKUP", {
                caseId: relationship.caseId,
                projectId: searchProjectId,
                queryNouns: matched.map((m) => m.normalizedNoun),
                matchedNouns: matched.length,
                sumScores: matched.map((m) => m.sumScore),
                novelScores: matched.map((m) => m.novelScore),
                evidenceRefsConsidered: refs.length,
                descended,
                windows: evidenceWindows?.length || 0
              });
            }

          } catch (nounError) {
            logger.warn("SHERLOCK_NOUN_LOOKUP_FAILED", { error: nounError.message });
          }
        }
            // ERIE prototype surface: current knowledge state (projections)
            // for the question's nouns. Adds a deterministic evidence-backed
            // block to the prompt — resolved values AND explicit known
            // unknowns — so the model can communicate partial knowledge
            // instead of discarding it. Never fabricates values.
            try {
              const erieLookup = await erieLedger.lookupProjectionsForNouns({
                db,
                uid: request.auth.uid,
                projectId: searchProjectId,
                questionNouns: expandedQuery.entityTerms?.length
                  ? expandedQuery.entityTerms.slice(0, 4).map((n) => ({ normalizedNoun: n }))
                  : nounSummary.resolveQuestionNouns(message)
              });
              if (erieLookup.ready && erieLookup.projections.length) {
                erieKnowledgeBlock = erieLookup.projections.map((p) => {
                  const subject = p.subject?.noun || "?";
                  if (p.object?.state === "known" && p.object.multiValued) {
                    const values = (p.object.values || []).map((v) => v.noun).join(", ");
                    return `${subject} ${p.relation} (multiple supported values) ${values}`;
                  }
                  if (p.object?.state === "known") {
                    const superseded = (p.resolutionHistory || []).filter((h) => h.stage === "superseded");
                    const previous = superseded.length
                      ? `; previously: ${superseded.map((h) => h.previousDisplay).join(", ")}`
                      : "";
                    return `${subject} ${p.relation} ${p.object.noun} (current${previous})`;
                  }
                  if (p.object?.state === "conflicted") {
                    const candidates = (p.object.candidates || []).map((c) => c.noun).join(", ");
                    return `${subject} ${p.relation} CONFLICTED — supported: ${candidates}; ordering unresolved, current value not deterministically established`;
                  }
                  return `${subject} ${p.relation} ________ (known unknown: value not established by available evidence)`;
                }).join("\n");
                const unknowns = erieLookup.projections.filter((p) => p.object?.state !== "known");
                if (unknowns.length) {
                  logger.info("ERIE_KNOWN_UNKNOWN_ENCOUNTERED", {
                    caseId: relationship.caseId,
                    projectId: searchProjectId,
                    projectionIds: unknowns.map((p) => p.projectionId)
                  });
                }
              }
            } catch (erieError) {
              logger.warn("SHERLOCK_ERIE_LOOKUP_FAILED", { error: erieError.message });
            }

            // ERIE dependency surface for WHY questions: events matching the
            // question's nouns, with their evidence-backed dependencies.
            // Gemini explains established cognition; it never invents links.
            try {
              const erieQuestionNouns = expandedQuery.entityTerms?.length
                ? expandedQuery.entityTerms.slice(0, 4).map((n) => ({ normalizedNoun: n }))
                : nounSummary.resolveQuestionNouns(message);
              const nounList = erieQuestionNouns.map((n) => n.normalizedNoun).filter(Boolean);
              if (nounList.length) {
                const eventsSnap = await db
                  .collection("users").doc(request.auth.uid)
                  .collection("projects").doc(searchProjectId)
                  .collection("erieEvents")
                  .where("subject.normalizedNoun", "in", nounList)
                  .limit(8)
                  .get()
                  .catch(() => null);
                const eventIds = (eventsSnap?.docs || []).map((d) => d.data().eventId).filter(Boolean);
                if (eventIds.length) {
                  const allDeps = await erieLedger.readDependencies({ db, uid: request.auth.uid, projectId: searchProjectId });
                  const relevant = allDeps.filter((d) => eventIds.includes(d.sourceEventId) || eventIds.includes(d.targetEventId));
                  if (relevant.length) {
                    const labelById = new Map((eventsSnap?.docs || []).map((d) => {
                      const data = d.data();
                      const label = data.subject?.noun || (data.values?.[0]?.noun) || data.eventId;
                      return [data.eventId, label];
                    }));
                    const lines = [];
                    for (const dep of relevant) {
                      const src = labelById.get(dep.sourceEventId) || dep.sourceEventId.slice(0, 12);
                      const tgt = labelById.get(dep.targetEventId) || dep.targetEventId.slice(0, 12);
                      const basis = dep.causalBasis?.normalizedMarker || dep.temporalBasis?.normalizedMarker || "evidence";
                      lines.push(`${dep.relation.toUpperCase()}: ${src} -> ${tgt} (${basis})`);
                    }
                    erieDependencyBlock = lines.join("\n");
                    logger.info("ERIE_DEPENDENCY_SURFACE", {
                      caseId: relationship.caseId,
                      projectId: searchProjectId,
                      eventIds: eventIds.length,
                      dependencyCount: relevant.length
                    });
                  }
                }
              }
            } catch (erieDepError) {
              logger.warn("SHERLOCK_ERIE_DEPENDENCY_LOOKUP_FAILED", { error: erieDepError.message });
            }

            // ERIE target/criteria/satisfaction surface. Gemini explains
            // deterministic cognition; it never evaluates acceptance.
            try {
              const erieQuestionNouns2 = expandedQuery.entityTerms?.length
                ? expandedQuery.entityTerms.slice(0, 4)
                : nounSummary.resolveQuestionNouns(message);
              const qNouns = erieQuestionNouns2.map((n) => n.normalizedNoun).filter(Boolean);
              if (qNouns.length) {
                const targetsSnap = await db
                  .collection("users").doc(request.auth.uid)
                  .collection("projects").doc(searchProjectId)
                  .collection("erieTargets")
                  .limit(10)
                  .get()
                  .catch(() => null);
                const criteriaSnap = await db
                  .collection("users").doc(request.auth.uid)
                  .collection("projects").doc(searchProjectId)
                  .collection("erieCriteria")
                  .limit(30)
                  .get()
                  .catch(() => null);
                const targets = (targetsSnap?.docs || []).map((d) => d.data());
                const criteria = (criteriaSnap?.docs || []).map((d) => d.data());
                const relevantTargets = targets.filter((t) =>
                  qNouns.some((n) => t.normalizedTarget?.includes(n))
                );
                if (relevantTargets.length) {
                  const targetLines = [];
                  for (const target of relevantTargets) {
                    const targetCriteria = criteria.filter((c) => target.criterionIds?.includes(c.criterionId));
                    targetLines.push(`TARGET: ${target.target} — satisfaction: ${target.satisfactionState} (completeness: ${target.criteriaCompleteness})`);
                    for (const criterion of targetCriteria) {
                      const evidenceNote = criterion.satisfactionEvidenceRefs?.length ? "" : " — unresolved";
                      targetLines.push(`  CRITERION [${criterion.requirementStrength}]: ${criterion.criterion} — ${criterion.state}${evidenceNote}`);
                    }
                  }
                  erieTargetBlock = targetLines.join("\n");
                  logger.info("ERIE_TARGET_SURFACE", {
                    caseId: relationship.caseId,
                    projectId: searchProjectId,
                    targetCount: relevantTargets.length
                  });
                }
              }
            } catch (erieTargetError) {
              logger.warn("SHERLOCK_ERIE_TARGET_LOOKUP_FAILED", { error: erieTargetError.message });
            }

            // ERIE commitment surface: actor-matched commitments with
            // fulfillment state, deadline, and performance.
            try {
              const erieQuestionNouns3 = expandedQuery.entityTerms?.length
                ? expandedQuery.entityTerms.slice(0, 4)
                : nounSummary.resolveQuestionNouns(message);
              const qNouns3 = erieQuestionNouns3.map((n) => n.normalizedNoun).filter(Boolean);
              if (qNouns3.length) {
                const commitmentsSnap = await db
                  .collection("users").doc(request.auth.uid)
                  .collection("projects").doc(searchProjectId)
                  .collection("erieCommitments")
                  .limit(20)
                  .get()
                  .catch(() => null);
                const commitments = (commitmentsSnap?.docs || []).map((d) => d.data());
                const relevant = commitments.filter((c) =>
                  qNouns3.some((n) => c.actor?.normalizedNoun?.includes(n) || c.normalizedObligation?.includes(n))
                );
                if (relevant.length) {
                  erieCommitmentBlock = relevant.map((c) => {
                    const obligation = c.obligation || "";
                    const recipient = c.recipient && !obligation.includes(c.recipient.noun) ? ` to ${c.recipient.noun}` : "";
                    const deadline = c.deadlineRaw && !obligation.includes(c.deadlineRaw) ? ` by ${c.deadlineRaw}` : "";
                    const perf = c.deadlineState && c.deadlineState !== "unknown" ? ` (deadline: ${c.deadlineState})` : "";
                    return `COMMITMENT: ${c.actor?.noun || "?"} → ${obligation}${recipient}${deadline} — state: ${c.state}${perf}`;
                  }).join("\n");
                  logger.info("ERIE_COMMITMENT_SURFACE", {
                    caseId: relationship.caseId,
                    projectId: searchProjectId,
                    commitmentCount: relevant.length
                  });
                }
              }
            } catch (erieCommitmentError) {
              logger.warn("SHERLOCK_ERIE_COMMITMENT_LOOKUP_FAILED", { error: erieCommitmentError.message });
            }
      } catch (err) {
        logger.warn("SHERLOCK_EVIDENCE_EXTRACTION_FAILED", { error: err.message });
      }
    }

    const retrievalMs = Date.now() - retrievalStart;

    const retrievalDiagnostics = {
      caseId: relationship.caseId,
      projectId: searchProjectId,
      query: message.trim(),
      artifactCount: searchedCount,
      hitCount: artifactResults?.length || 0,
      retrievalMode,
      // Entity-first groups: what was expanded and what was searched
      entityTermsSearched: expandedQuery.entityAliases.slice(0, 12),
      intentTermsSearched: expandedQuery.terms.slice(0, 12),
      decisionTermsSearched: expandedQuery.decisionTerms.slice(0, 12),
      queryVariants: expandedQuery.variants.slice(0, 12),
      phrases: expandedQuery.phrases.slice(0, 8),
      // Raw evidence is authoritative; Chronos surfaces are secondary
      rawArtifactHits: artifactStats.rawArtifactHits,
      messageBodyHits: artifactStats.messageBodyHits,
      dateRangeSearched,
      summaryCount: temporalStats.summaryCount,
      summaryHits: temporalStats.summaryHits,
      timelineCount: temporalStats.timelineCount,
      timelineHits: temporalStats.timelineHits,
      wigginsThreadHits,
      rawFallbackUsed: rawFallbackUsed ? "YES" : "NO",
      rawFallbackTimedOut,
      rawFallbackHits,
      retrievalMs,
      // Case cognition readiness at question time: incomplete processing is
      // distinguished from evidence absence, never conflated.
      cognitionState: caseCognition ? {
        ingestion: caseCognition.components.ingestion,
        chronos: caseCognition.components.chronos,
        nouns: caseCognition.components.nouns,
        erie: caseCognition.components.erie,
        summaries: caseCognition.components.summaries,
        summaryFirst: caseCognition.summaryFirst,
        caseCognition: caseCognition.caseCognition
      } : null,
      cognitionDisclosure: cognitionNote ? true : false,
      temporalIntent: originPathUsed ? temporalOrigin.intent : null,
      earliestOccurrence: originPathUsed ? {
        retrievalMode: "earliest_occurrence",
        occurrenceCount: earliestOrigin.occurrences.dated.length,
        undatedOccurrenceCount: earliestOrigin.occurrences.undated.length,
        earliestEvidenceId: earliestOrigin.occurrences.dated[0].artifactId,
        earliestTimestamp: earliestOrigin.occurrences.dated[0].timestamp
      } : null,
      fallbackReason: rawFallbackUsed
        ? (caseCognition && caseCognition.summaryFirst !== "READY" ? "summary_surface_incomplete" : "no_summary_match")
        : null,
      sourceIds: [...new Set((evidenceWindows || []).map((w) => w.sourceId).filter(Boolean))].slice(0, 20),
      artifactIds: [...new Set((evidenceWindows || []).map((w) => w.artifactId).filter(Boolean))].slice(0, 20)
    };

    // Early exit: no evidence found — honest diagnostic, never a high
    // confidence claim derived from the absence of matches. If case
    // cognition is incomplete, the absence is explicitly attributed to
    // incomplete processing, never presented as a completed-case result.
    if (!evidenceWindows || evidenceWindows.length === 0) {
      retrievalDiagnostics.modelCallMs = 0;
      retrievalDiagnostics.totalMs = Date.now() - totalStart;
      logger.info("SHERLOCK_NO_EVIDENCE", { userId: request.auth.uid, query: message.trim(), searchedCount, cognitionDisclosure: Boolean(cognitionNote), ...retrievalDiagnostics });
      const noEvidence = buildNoEvidenceResponse({
        searchedCount,
        dateRangeSearched,
        variants: expandedQuery.variants
      });
      return {
        response: cognitionNote ? cognitionNote : noEvidence.response,
        synthesis: synthesis || undefined,
        investigationId: investigationId || undefined,
        citations: undefined,
        evidence: undefined,
        confidence: noEvidence.confidence,
        searchedCount,
        diagnostics: retrievalDiagnostics
      };
    }

    // Instrumentation: log retrieval diagnostics
    const totalExcerptChars = evidenceWindows.reduce((s, w) => s + w.excerpt.length, 0);
    logger.info("SHERLOCK_RETRIEVAL_DIAGNOSTICS", {
      normalizedTerms: terms,
      matchedArtifacts: artifactResults?.length || 0,
      evidenceWindowCount: evidenceWindows.length,
      totalExcerptChars,
      confidenceLevel: confidence?.level,
      sourceCount: new Set(evidenceWindows.map((w) => w.artifactId)).size,
      searchedCount,
      entityTermsSearched: expandedQuery.entityAliases.slice(0, 12),
      intentTermsSearched: expandedQuery.terms.slice(0, 12),
      rawArtifactHits: artifactStats.rawArtifactHits,
      messageBodyHits: artifactStats.messageBodyHits,
      retrievalMode,
      summaryHits: temporalStats.summaryHits,
      timelineHits: temporalStats.timelineHits,
      wigginsThreadHits,
      rawFallbackUsed: rawFallbackUsed ? "YES" : "NO",
      rawFallbackTimedOut,
      rawFallbackHits,
      retrievalMs,
      caseId: relationship.caseId,
      projectId: searchProjectId
    });

    // Citations originate from evidence windows, not from all matched artifacts
    const citations = evidenceWindows && evidenceWindows.length > 0
      ? [...new Map(evidenceWindows.map((w) => [w.artifactId, {
          artifactId: w.artifactId,
          sourceId: w.sourceId,
          title: w.conversationTitle,
          type: w.type || null
        }])).values()]
      : undefined;

    // Safety bound: cap total excerpt characters to prevent prompt overflow
    const MAX_PROMPT_CHARS = 12000;
    let cappedWindows = evidenceWindows;
    let totalChars = evidenceWindows.reduce((s, w) => s + w.excerpt.length, 0);
    if (totalChars > MAX_PROMPT_CHARS) {
      cappedWindows = evidenceWindows.map((w) => ({ ...w }));
      while (totalChars > MAX_PROMPT_CHARS && cappedWindows.length > 1) {
        const lowest = cappedWindows[cappedWindows.length - 1];
        totalChars -= lowest.excerpt.length;
        cappedWindows.pop();
      }
      logger.warn("SHERLOCK_PROMPT_TRUNCATED", { originalWindows: evidenceWindows.length, cappedWindows: cappedWindows.length, totalChars });
    }

    // --- THECO Investigation Pipeline ---
    let investigationResult = null;
    const queryInvId = investigationId || `chat_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    const queryPlanId = "chat_investigation";
    try {
      // Ensure investigation doc exists
      const { getFirestore } = require("firebase-admin/firestore");
      const db = getFirestore();
      await ensureInvestigationDoc(queryInvId, request.auth.uid, relationship.projectId, {
        caseId: relationship.caseId,
        sourceIds: [...new Set(cappedWindows.map((window) => window.sourceId).filter(Boolean))],
        artifactIds: [...new Set(cappedWindows.map((window) => window.artifactId).filter(Boolean))],
        status: "processing"
      });

      // Build evidence docs from capped windows
      const evidenceDocs = cappedWindows.map((w, i) => ({
        evidenceId: `ev_${i}_${w.artifactId}`,
        fileName: w.conversationTitle || w.artifactId || `evidence_${i}`,
        mimeType: "text/plain",
        charCount: w.excerpt.length,
        wordCount: w.excerpt.split(/\s+/).filter(Boolean).length,
        lineCount: w.excerpt.split("\n").length,
        contentPreview: w.excerpt.slice(0, 500),
        extractedContent: w.excerpt.slice(0, 100000),
        sourceId: w.sourceId || w.artifactId,
        artifactId: w.artifactId,
        conversationTitle: w.conversationTitle,
        matchedTerms: w.matchedTerms,
        score: w.score
      }));

      // Build THECO plan
      const plan = {
        planId: queryPlanId,
        investigationId: queryInvId,
        intent: `investigate: ${message.trim().slice(0, 200)}`,
        priority: "normal",
        assignments: [
          {
            assignmentId: `asgn_smith_${queryInvId}`,
            agent: "smith",
            type: "integrity_scan",
            evidenceIds: evidenceDocs.map((e) => e.evidenceId),
            dependsOn: [],
            required: true
          },
          {
            assignmentId: `asgn_association_${queryInvId}`,
            agent: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
            type: "conversation_structure_search",
            evidenceIds: evidenceDocs.map((e) => e.evidenceId),
            dependsOn: [],
            required: true
          },
          {
            assignmentId: `asgn_watson_${queryInvId}`,
            agent: "watson",
            type: "conversation_reconstruction",
            evidenceIds: evidenceDocs.map((e) => e.evidenceId),
            dependsOn: [`asgn_smith_${queryInvId}`, `asgn_association_${queryInvId}`],
            required: true
          }
        ]
      };

      if (!investigationId) {
        const proposal = await investigationWorkspace.createInvestigationProposal({
          userId: request.auth.uid,
          caseId: relationship.caseId,
          projectId: relationship.projectId,
          investigationId: queryInvId,
          question: message.trim(),
          evidenceWindows: cappedWindows
        });
        return {
          response: "I prepared an evidence-scoped investigation plan for your review. Approve it when the scope, specialist assignments, open questions, and exclusions are correct.",
          investigationId: queryInvId,
          investigationPlan: proposal,
          citations,
          confidence
        };
      }
      investigationResult = { success: false, findings: [], synthesis };

      if (investigationResult.success) {
        logger.info("SHERLOCK_INVESTIGATION_COMPLETE", {
          investigationId: queryInvId,
          planId: queryPlanId,
          findingsCount: investigationResult.findings.length,
          hasSynthesis: !!investigationResult.synthesis
        });
      }
    } catch (invErr) {
      logger.warn("SHERLOCK_INVESTIGATION_FAILED", { error: invErr.message });
    }

    // --- Build prompt with both evidence windows and investigation context ---
    let finalInvestigationContext = investigationContext;
    if (investigationResult && investigationResult.synthesis) {
      // Enrich with investigation pipeline results
      const syn = investigationResult.synthesis;
      finalInvestigationContext = {
        ...(typeof investigationContext === "object" && investigationContext ? investigationContext : {}),
        status: syn.status || "complete",
        synthesisSummary: syn.summary || syn.conclusion,
        confidence: syn.confidence,
        evidenceQuality: syn.evidenceQuality,
        contradictions: syn.contradictions || [],
        totalFindings: syn.confidenceFactors?.totalFindings || 0,
        totalEvidence: syn.confidenceFactors?.totalEvidence || 0,
        keyFindings: syn.keyFindings || [],
        recommendations: syn.recommendations || []
      };
    }

    const { systemPrompt, userPrompt: baseUserPrompt } = buildSherlockPrompt({
      userMessage: message.trim(),
      investigationContext: finalInvestigationContext,
      userName,
      artifactResults,
      evidenceWindows: cappedWindows,
      confidence
    });

    const userPrompt = `${SHERLOCK_VOICE_DIRECTIVE}\n${SHERLOCK_ANSWER_FORMAT}\n${SHERLOCK_EPISTEMIC_DIRECTIVE}\n\n${baseUserPrompt}${erieKnowledgeBlock ? `\n\nCURRENT KNOWLEDGE (evidence-backed, deterministic):\n${erieKnowledgeBlock}` : ""}${erieDependencyBlock ? `\n\nEVENT DEPENDENCIES (evidence-backed, deterministic):\n${erieDependencyBlock}` : ""}${erieTargetBlock ? `\n\nTARGETS (evidence-backed, deterministic):\n${erieTargetBlock}` : ""}${erieCommitmentBlock ? `\n\nCOMMITMENTS (evidence-backed, deterministic):\n${erieCommitmentBlock}` : ""}`;

    logger.info("SHERLOCK_PROMPT_SIZE", {
      systemPromptChars: systemPrompt.length,
      userPromptChars: userPrompt.length,
      estimatedTokens: Math.round((systemPrompt.length + userPrompt.length) / 4)
    });

    // Model call with throw-safe retry: catch provider errors and retry with fallback
    let response;
    let usedFallback = false;
    const modelStart = Date.now();
    for (let attempt = 0; attempt < 2; attempt++) {
      try {
        response = await modelExecutor.generate(plan, userPrompt, {
          systemInstruction: systemPrompt,
          maxOutputTokens: 2048
        });
      } catch (modelError) {
        logger.error("SHERLOCK_MODEL_THREW", { model: plan.model, attempt, error: modelError.message });
        if (attempt === 0 && promoteNextFallback(plan)) {
          usedFallback = true;
          continue;
        }
        return {
          response: "Unable to generate a reliable evidence-based response.",
          synthesis: investigationResult?.synthesis || synthesis || undefined,
          investigationId: queryInvId || investigationId || undefined,
          citations,
          evidence: cappedWindows.map((w) => ({
            conversation: w.conversationTitle,
            excerpt: w.excerpt.slice(0, 300),
            score: w.score,
            matchedTerms: w.matchedTerms
          })),
          confidence,
          investigation: investigationResult ? {
            planId: investigationResult.planId,
            findingsCount: investigationResult.findings?.length || 0,
            hasSynthesis: !!investigationResult.synthesis
          } : undefined
        };
      }
      break; // success — exit retry loop
    }

    // Return only the final answer: strip leading internal-reasoning preamble
    // ("We need to answer...", "Let's examine...") and compress to the short
    // answer format (direct answer + brief support + optional uncertainty).
    response = compactSherlockAnswer(stripReasoningPreamble(response));

    // Response validation — retry once with fallback if corrupt
    const primaryResponse = response;
    if (!validateResponse(primaryResponse)) {
      logger.warn("SHERLOCK_RESPONSE_REJECTED", { model: plan.model, responsePreview: primaryResponse.slice(0, 500) });
      if (!usedFallback && promoteNextFallback(plan)) {
        usedFallback = true;
        try {
          response = compactSherlockAnswer(stripReasoningPreamble(await modelExecutor.generate(plan, userPrompt, {
            systemInstruction: systemPrompt,
            maxOutputTokens: 2048
          })));
        } catch (modelError) {
          logger.error("SHERLOCK_FALLBACK_THREW", { model: plan.model, error: modelError.message });
          response = null;
        }
      }
      if (!validateResponse(response)) {
        logger.error("SHERLOCK_RESPONSE_REJECTED_FALLBACK_FAILED", { model: plan.model, primaryPreview: primaryResponse.slice(0, 500), fallbackPreview: response?.slice(0, 500) });
        return {
          response: "Unable to generate a reliable evidence-based response.",
          synthesis: investigationResult?.synthesis || synthesis || undefined,
          investigationId: queryInvId || investigationId || undefined,
          citations,
          evidence: cappedWindows.map((w) => ({
            conversation: w.conversationTitle,
            excerpt: w.excerpt.slice(0, 300),
            score: w.score,
            matchedTerms: w.matchedTerms
          })),
          confidence,
          investigation: investigationResult ? {
            planId: investigationResult.planId,
            findingsCount: investigationResult.findings?.length || 0,
            hasSynthesis: !!investigationResult.synthesis
          } : undefined
        };
      }
    }

    retrievalDiagnostics.modelCallMs = Date.now() - modelStart;
    retrievalDiagnostics.totalMs = Date.now() - totalStart;

    // Incomplete cognition disclosure: when the investigation ran while
    // Chronos/summaries were still building (or failed), the answer must not
    // look identical to an answer over complete cognition.
    if (cognitionNote && response && !String(response).includes(cognitionNote)) {
      response = `${cognitionNote} ${response}`;
    }

    logger.info("SHERLOCK_CHAT_RESPONSE", {
      userId: request.auth.uid,
      model: plan.model,
      strategy: plan.strategy,
      decisionId: plan.decisionId,
      responseLength: response.length,
      responsePreview: response.slice(0, 200),
      hasContext: !!investigationContext,
      usedFallback,
      validationPassed: true,
      searchedCount,
      hitCount: artifactResults?.length || 0,
      retrievalMode,
      retrievalMs,
      modelCallMs: retrievalDiagnostics.modelCallMs,
      totalMs: retrievalDiagnostics.totalMs
    });

    return {
      response,
      synthesis: investigationResult?.synthesis || synthesis || undefined,
      investigationId: queryInvId || investigationId || undefined,
      citations,
      evidence: cappedWindows.map((w) => ({
        conversation: w.conversationTitle,
        excerpt: w.excerpt.slice(0, 300),
        score: w.score,
        matchedTerms: w.matchedTerms
      })),
      confidence,
      searchedCount,
      diagnostics: retrievalDiagnostics,
      investigation: investigationResult ? {
        planId: investigationResult.planId,
        findingsCount: investigationResult.findings?.length || 0,
        hasSynthesis: !!investigationResult.synthesis,
        findings: investigationResult.findings?.map((f) => ({
          id: f.id,
          agent: f.agent,
          summary: f.summary,
          confidence: f.confidence,
          evidenceIds: f.evidenceIds
        })) || []
      } : undefined
    };
  } catch (error) {
    logger.error("SHERLOCK_CHAT_ERROR", { userId: request.auth.uid, error: error.message, stack: error.stack });
    throw new HttpsError("internal", "SHERLOCK chat failed to process your message.");
  }
});

exports.triggerRecovery = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "The function must be called while authenticated.");
  }

  const { getFirestore } = require("firebase-admin/firestore");
  const db = getFirestore();
  const uid = request.auth.uid;
  const projectId = request.data.projectId || "sherlock-xprize";

  const projectSnap = await db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .get();
  if (!projectSnap.exists) {
    throw new HttpsError("permission-denied", "Project ownership could not be verified.");
  }
  const projectData = projectSnap.data();
  if (projectData.ownerId !== uid) {
    throw new HttpsError("permission-denied", "Project ownership could not be verified.");
  }

  logger.info("TRIGGERED_RECOVERY_START", { caller: uid, project: projectId });

  try {
    const recoveryResults = await executeQueueRecovery(projectId);
    logger.info("TRIGGERED_RECOVERY_COMPLETE", recoveryResults);

    return {
      success: true,
      recoveredCount: recoveryResults.recoveredCount,
      status: recoveryResults.status,
      message: `Queue recovery cycle completed. Status: ${recoveryResults.status}`
    };
  } catch (error) {
    logger.error("TRIGGERED_RECOVERY_FAILED", error);
    throw new HttpsError("internal", "Recovery pipeline failed to process.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Investigation Task Management                                       */
/* ------------------------------------------------------------------ */

exports.createInvestigationTask = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to create tasks.");
  }

  const { investigationId, caseId, projectId, agent, type, evidenceIds, metadata } = request.data;
  if (!investigationId || typeof investigationId !== "string") {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  if (!agent || typeof agent !== "string") {
    throw new HttpsError("invalid-argument", "agent is required.");
  }
  if (!type || typeof type !== "string") {
    throw new HttpsError("invalid-argument", "type is required.");
  }

  try {
    if (projectId) {
      await ensureOwnedInvestigationRelationship(
        investigationId, request.auth.uid, caseId, projectId
      );
    } else {
      await requireInvestigationOwner(investigationId, request.auth.uid);
    }
    const task = await taskManager.createTask({
      investigationId,
      agent,
      type,
      evidenceIds: evidenceIds || [],
      metadata: metadata || {}
    });

    logger.info("TASK_CREATED", {
      userId: request.auth.uid,
      investigationId,
      taskId: task.taskId,
      agent,
      type
    });

    return { success: true, task };
  } catch (error) {
    logger.error("TASK_CREATION_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Failed to create investigation task.", error.message);
  }
});

exports.processSmithTask = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to trigger Lestrade.");
  }

  const { investigationId, taskId } = request.data;
  if (!investigationId || !taskId) {
    throw new HttpsError("invalid-argument", "investigationId and taskId are required.");
  }

  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await smithWorker.processTask(investigationId, taskId);
    logger.info("SMITH_TASK_PROCESSED", {
      userId: request.auth.uid,
      investigationId,
      taskId,
      status: result.status
    });
    return { success: true, result };
  } catch (error) {
    logger.error("SMITH_TASK_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Lestrade task processing failed.", error.message);
  }
});

exports.processNextSmithTask = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to trigger Lestrade.");
  }

  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }

  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await smithWorker.processNextPendingTask(investigationId);
    if (!result) {
      return { success: true, result: null, message: "No pending Lestrade tasks." };
    }
    logger.info("SMITH_NEXT_TASK_PROCESSED", {
      userId: request.auth.uid,
      investigationId,
      status: result.status
    });
    return { success: true, result };
  } catch (error) {
    logger.error("SMITH_NEXT_TASK_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Lestrade next-task processing failed.", error.message);
  }
});

exports.scheduledSmithProcessing = onSchedule(
  { schedule: "every 5 minutes", timeZone: "UTC", memory: "512MiB" },
  async () => {
    logger.info("SCHEDULED_SMITH_PROCESSING_START");

    try {
      // Process one pending Smith task per investigation
      // In production this would iterate known investigations
      // For now, the onCall functions handle explicit triggering
      logger.info("SCHEDULED_SMITH_PROCESSING_IDLE");
    } catch (error) {
      logger.error("SCHEDULED_SMITH_PROCESSING_FAILED", { error: error.message });
    }
  }
);

exports.processAgent47Task = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to trigger Wiggins.");
  }

  const { investigationId, caseId, projectId, taskId } = request.data;
  if (!investigationId || !taskId) {
    throw new HttpsError("invalid-argument", "investigationId and taskId are required.");
  }

  try {
    if (projectId) {
      await ensureOwnedInvestigationRelationship(
        investigationId, request.auth.uid, caseId, projectId
      );
    } else {
      await requireInvestigationOwner(investigationId, request.auth.uid);
    }
    const result = await agent47Worker.processTask(investigationId, taskId);
    logger.info("AGENT47_TASK_PROCESSED", {
      userId: request.auth.uid,
      investigationId,
      taskId,
      status: result.status
    });
    return { success: true, result };
  } catch (error) {
    logger.error("AGENT47_TASK_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Wiggins task processing failed.", error.message);
  }
});

exports.processNextAgent47Task = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to trigger Wiggins.");
  }

  const { investigationId, caseId, projectId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }

  try {
    if (projectId) {
      await ensureOwnedInvestigationRelationship(
        investigationId, request.auth.uid, caseId, projectId
      );
    } else {
      await requireInvestigationOwner(investigationId, request.auth.uid);
    }
    const result = await agent47Worker.processNextPendingTask(investigationId);
    if (!result) {
      return { success: true, result: null, message: "No pending Wiggins tasks." };
    }
    logger.info("AGENT47_NEXT_TASK_PROCESSED", {
      userId: request.auth.uid,
      investigationId,
      status: result.status
    });
    return { success: true, result };
  } catch (error) {
    logger.error("AGENT47_NEXT_TASK_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Wiggins next-task processing failed.", error.message);
  }
});

exports.processWatsonTask = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to trigger Watson.");
  }

  const { investigationId, caseId, projectId, taskId } = request.data;
  if (!investigationId || !taskId) {
    throw new HttpsError("invalid-argument", "investigationId and taskId are required.");
  }

  try {
    if (projectId) {
      await ensureOwnedInvestigationRelationship(
        investigationId, request.auth.uid, caseId, projectId
      );
    } else {
      await requireInvestigationOwner(investigationId, request.auth.uid);
    }
    const result = await watsonWorker.processTask(investigationId, taskId);
    logger.info("WATSON_TASK_PROCESSED", {
      userId: request.auth.uid,
      investigationId,
      taskId,
      status: result.status
    });
    return { success: true, result };
  } catch (error) {
    logger.error("WATSON_TASK_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Watson task processing failed.", error.message);
  }
});

exports.processNextWatsonTask = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to trigger Watson.");
  }

  const { investigationId, caseId, projectId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }

  try {
    if (projectId) {
      await ensureOwnedInvestigationRelationship(
        investigationId, request.auth.uid, caseId, projectId
      );
    } else {
      await requireInvestigationOwner(investigationId, request.auth.uid);
    }
    const result = await watsonWorker.processNextPendingTask(investigationId);
    if (!result) {
      return { success: true, result: null, message: "No pending Watson tasks." };
    }
    logger.info("WATSON_NEXT_TASK_PROCESSED", {
      userId: request.auth.uid,
      investigationId,
      status: result.status
    });
    return { success: true, result };
  } catch (error) {
    logger.error("WATSON_NEXT_TASK_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Watson next-task processing failed.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  THECO â€” Investigation Orchestrator                                  */
/* ------------------------------------------------------------------ */

exports.dispatchInvestigationPlan = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to dispatch investigation plans.");
  }

  const { plan, caseId, projectId } = request.data;
  if (!plan || typeof plan !== "object") {
    throw new HttpsError("invalid-argument", "A valid plan object is required.");
  }

  if (!plan.investigationId || typeof plan.investigationId !== "string") {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }

  if (!plan.intent || typeof plan.intent !== "string") {
    throw new HttpsError("invalid-argument", "intent is required.");
  }

  if (!Array.isArray(plan.assignments) || plan.assignments.length === 0) {
    throw new HttpsError("invalid-argument", "At least one assignment is required.");
  }

  try {
    if (projectId) {
      await ensureOwnedInvestigationRelationship(
        plan.investigationId, request.auth.uid, caseId, projectId
      );
    } else {
      await requireInvestigationOwner(plan.investigationId, request.auth.uid);
    }
    const result = await theco.dispatchPlan(plan);
    logger.info("THECO_PLAN_DISPATCHED", {
      userId: request.auth.uid,
      investigationId: plan.investigationId,
      planId: result.planId,
      status: result.status
    });
    return { success: true, ...result };
  } catch (error) {
    logger.error("THECO_DISPATCH_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Failed to dispatch investigation plan.", error.message);
  }
});

exports.reviewInvestigationPlan = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to review investigation plans.");
  }

  const { investigationId, planId } = request.data;
  if (!investigationId || !planId) {
    throw new HttpsError("invalid-argument", "investigationId and planId are required.");
  }

  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await theco.reviewPlanStatus(investigationId, planId);
    logger.info("THECO_PLAN_REVIEWED", {
      userId: request.auth.uid,
      investigationId,
      planId,
      status: result.status
    });
    return { success: true, ...result };
  } catch (error) {
    logger.error("THECO_REVIEW_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Failed to review investigation plan.", error.message);
  }
});

exports.recoverInvestigationPlan = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to recover investigation plans.");
  }

  const { investigationId, planId, timeoutMs } = request.data;
  if (!investigationId || !planId) {
    throw new HttpsError("invalid-argument", "investigationId and planId are required.");
  }

  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await theco.recoverPlan(investigationId, planId, timeoutMs);
    logger.info("THECO_PLAN_RECOVERED", {
      userId: request.auth.uid,
      investigationId,
      planId,
      handledCount: result.handled.length
    });
    return { success: true, ...result };
  } catch (error) {
    logger.error("THECO_RECOVERY_FAILED", { userId: request.auth.uid, error: error.message });
    throw new HttpsError("internal", "Failed to recover investigation plan.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Progressive Investigation Endpoints                                  */
/* ------------------------------------------------------------------ */

exports.getProgressiveStatus = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const status = await theco.getProgressiveStatus(investigationId);
    return { success: true, status };
  } catch (error) {
    logger.error("GET_PROGRESSIVE_STATUS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get progressive status.", error.message);
  }
});

exports.advanceProgressiveInvestigation = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await theco.advanceProgressiveInvestigation(investigationId);
    return { success: true, result };
  } catch (error) {
    logger.error("ADVANCE_PROGRESSIVE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to advance investigation.", error.message);
  }
});

exports.startProgressiveInvestigation = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await theco.startProgressiveInvestigation(investigationId);
    return { success: true, result };
  } catch (error) {
    logger.error("START_PROGRESSIVE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to start progressive investigation.", error.message);
  }
});

exports.dispatchProgressiveQuestions = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { dispatchProgressiveQuestions } = require("./dispatchAgents");
    const result = await dispatchProgressiveQuestions(investigationId);
    return { success: true, result };
  } catch (error) {
    logger.error("DISPATCH_PROGRESSIVE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to dispatch progressive questions.", error.message);
  }
});

exports.getInvestigationGraph = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const graph = await investigationGraph.getFullGraph(investigationId);
    return { success: true, graph };
  } catch (error) {
    logger.error("GET_INVESTIGATION_GRAPH_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get investigation graph.", error.message);
  }
});

exports.checkInvestigationCompletion = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { checkCompletion } = require("./completionDetector");
    const result = await checkCompletion(investigationId);
    return { success: true, result };
  } catch (error) {
    logger.error("CHECK_COMPLETION_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to check completion.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Investigation Intelligence Endpoints                                */
/* ------------------------------------------------------------------ */

exports.getIntelligenceState = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const state = await intelligenceEngine.getIntelligenceState(investigationId);
    return { success: true, state };
  } catch (error) {
    logger.error("GET_INTELLIGENCE_STATE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get intelligence state.", error.message);
  }
});

exports.reprioritizeInvestigation = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { reprioritizeAll } = require("./dynamicPrioritizer");
    const result = await reprioritizeAll(investigationId);
    return { success: true, result };
  } catch (error) {
    logger.error("REPRIORITIZE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to reprioritize.", error.message);
  }
});

exports.getDomainConfidence = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const domains = await intelligenceEngine.getDomainConfidence(investigationId);
    return { success: true, domains };
  } catch (error) {
    logger.error("GET_DOMAIN_CONFIDENCE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get domain confidence.", error.message);
  }
});

exports.getInformationGaps = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { getInformationGaps, getGapSummary } = require("./informationGapDetector");
    const [gaps, summary] = await Promise.all([
      getInformationGaps(investigationId),
      getGapSummary(investigationId)
    ]);
    return { success: true, gaps, summary };
  } catch (error) {
    logger.error("GET_GAPS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get information gaps.", error.message);
  }
});

exports.getEvidenceWeights = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { getEvidenceWeights, computeAggregateEvidenceQuality } = require("./evidenceWeighting");
    const [weights, quality] = await Promise.all([
      getEvidenceWeights(investigationId),
      computeAggregateEvidenceQuality(investigationId)
    ]);
    return { success: true, weights, quality };
  } catch (error) {
    logger.error("GET_EVIDENCE_WEIGHTS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get evidence weights.", error.message);
  }
});

exports.getPriorityQueue = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { getPriorityQueue } = require("./dynamicPrioritizer");
    const queue = await getPriorityQueue(investigationId);
    return { success: true, queue };
  } catch (error) {
    logger.error("GET_PRIORITY_QUEUE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get priority queue.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Claim & Knowledge Layer Endpoints                                   */
/* ------------------------------------------------------------------ */

const claimEngine = require("./claimEngine");
const knowledgeGraph = require("./knowledgeGraph");
const crossInvestigationKnowledge = require("./crossInvestigationKnowledge");
const investigationLearning = require("./investigationLearning");
const reasoningEngine = require("./reasoningEngine");
const challengeQueue = require("./challengeQueue");
const deterministicAnalysis = require("./deterministicAnalysis");
const alternativeHypothesis = require("./alternativeHypothesis");
const assumptionDetection = require("./assumptionDetection");
const performanceEngine = require("./performanceEngine");

exports.getClaims = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, status, domain, limit } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const claims = await claimEngine.getClaims(investigationId, { status, domain, limit });
    const summary = await claimEngine.getClaimSummary(investigationId);
    return { success: true, claims, summary };
  } catch (error) {
    logger.error("GET_CLAIMS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get claims.", error.message);
  }
});

exports.getClaim = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId || !claimId) {
    throw new HttpsError("invalid-argument", "investigationId and claimId are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const [claim, history, relationships] = await Promise.all([
      claimEngine.getClaim(investigationId, claimId),
      claimEngine.getClaimHistory(investigationId, claimId),
      claimEngine.getClaimRelationships(investigationId, claimId)
    ]);
    if (!claim) {
      throw new HttpsError("not-found", "Claim not found.");
    }
    return { success: true, claim, history, relationships };
  } catch (error) {
    if (error instanceof HttpsError) throw error;
    logger.error("GET_CLAIM_FAILED", { investigationId, claimId, error: error.message });
    throw new HttpsError("internal", "Failed to get claim.", error.message);
  }
});

exports.updateClaim = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId, updates } = request.data || {};
  if (!investigationId || !claimId || !updates) {
    throw new HttpsError("invalid-argument", "investigationId, claimId, and updates are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await claimEngine.updateClaim(investigationId, claimId, updates);
    return { success: true, claim: result };
  } catch (error) {
    if (error.message && error.message.startsWith("CLAIM_NOT_FOUND")) {
      throw new HttpsError("not-found", error.message);
    }
    logger.error("UPDATE_CLAIM_FAILED", { investigationId, claimId, error: error.message });
    throw new HttpsError("internal", "Failed to update claim.", error.message);
  }
});

exports.relateClaims = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, sourceClaimId, targetClaimId, relationshipType, metadata } = request.data || {};
  if (!investigationId || !sourceClaimId || !targetClaimId || !relationshipType) {
    throw new HttpsError("invalid-argument", "investigationId, sourceClaimId, targetClaimId, and relationshipType are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await claimEngine.relateClaims(investigationId, sourceClaimId, targetClaimId, relationshipType, metadata);
    return { success: true, relationship: result };
  } catch (error) {
    if (error.message && error.message.startsWith("INVALID_RELATIONSHIP")) {
      throw new HttpsError("invalid-argument", error.message);
    }
    logger.error("RELATE_CLAIMS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to relate claims.", error.message);
  }
});

exports.getKnowledgeGraph = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const [graph, stats] = await Promise.all([
      knowledgeGraph.getKnowledgeGraph(investigationId),
      knowledgeGraph.getKnowledgeGraphStats(investigationId)
    ]);
    return { success: true, graph, stats };
  } catch (error) {
    logger.error("GET_KNOWLEDGE_GRAPH_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get knowledge graph.", error.message);
  }
});

exports.findRelevantExternalClaims = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, evidenceIds, query, maxResults } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await crossInvestigationKnowledge.findRelevantExternalClaims(
      request.auth.uid, investigationId, evidenceIds || [], query || "", maxResults
    );
    return { success: true, ...result };
  } catch (error) {
    logger.error("FIND_EXTERNAL_CLAIMS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to find external claims.", error.message);
  }
});

exports.importExternalClaims = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, externalClaims } = request.data || {};
  if (!investigationId || !externalClaims || !Array.isArray(externalClaims)) {
    throw new HttpsError("invalid-argument", "investigationId and externalClaims array are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const imported = await crossInvestigationKnowledge.importExternalClaims(investigationId, externalClaims);
    return { success: true, imported };
  } catch (error) {
    logger.error("IMPORT_EXTERNAL_CLAIMS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to import external claims.", error.message);
  }
});

exports.getLearningInsights = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  try {
    const insights = await investigationLearning.getLearningInsights(request.auth.uid);
    return { success: true, insights };
  } catch (error) {
    logger.error("GET_LEARNING_INSIGHTS_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to get learning insights.", error.message);
  }
});

exports.getInvestigationMetrics = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const metrics = await investigationLearning.getInvestigationMetrics(investigationId);
    return { success: true, metrics };
  } catch (error) {
    logger.error("GET_INVESTIGATION_METRICS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get investigation metrics.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Reasoning & Challenge Engine Endpoints                              */
/* ------------------------------------------------------------------ */

exports.initializeChallengeEngine = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await reasoningEngine.initializeChallengeEngine(investigationId);
    return { success: true, result };
  } catch (error) {
    logger.error("INIT_CHALLENGE_ENGINE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to initialize challenge engine.", error.message);
  }
});

exports.getChallengeQueue = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, status, limit } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const [queue, stats] = await Promise.all([
      challengeQueue.getChallengeQueue(investigationId, { status, limit }),
      challengeQueue.getChallengeQueueStats(investigationId)
    ]);
    return { success: true, queue, stats };
  } catch (error) {
    logger.error("GET_CHALLENGE_QUEUE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get challenge queue.", error.message);
  }
});

exports.challengeClaim = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId || !claimId) {
    throw new HttpsError("invalid-argument", "investigationId and claimId are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await reasoningEngine.challengeClaim(investigationId, claimId);
    return { success: true, result };
  } catch (error) {
    logger.error("CHALLENGE_CLAIM_FAILED", { investigationId, claimId, error: error.message });
    throw new HttpsError("internal", "Failed to challenge claim.", error.message);
  }
});

exports.stressTestClaim = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId || !claimId) {
    throw new HttpsError("invalid-argument", "investigationId and claimId are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const result = await reasoningEngine.stressTestClaim(investigationId, claimId);
    return { success: true, result };
  } catch (error) {
    logger.error("STRESS_TEST_FAILED", { investigationId, claimId, error: error.message });
    throw new HttpsError("internal", "Failed to stress test claim.", error.message);
  }
});

exports.processChallengeQueue = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, maxSessions } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const results = await reasoningEngine.processChallengeQueue(investigationId, { maxSessions });
    return { success: true, sessionsRun: results.length, results };
  } catch (error) {
    logger.error("PROCESS_CHALLENGE_QUEUE_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to process challenge queue.", error.message);
  }
});

exports.getChallengeSessions = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId || !claimId) {
    throw new HttpsError("invalid-argument", "investigationId and claimId are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const sessions = await reasoningEngine.getChallengeSessions(investigationId, claimId);
    return { success: true, sessions };
  } catch (error) {
    logger.error("GET_CHALLENGE_SESSIONS_FAILED", { investigationId, claimId, error: error.message });
    throw new HttpsError("internal", "Failed to get challenge sessions.", error.message);
  }
});

exports.getStressTests = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const tests = await reasoningEngine.getStressTests(investigationId);
    return { success: true, tests };
  } catch (error) {
    logger.error("GET_STRESS_TESTS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get stress tests.", error.message);
  }
});

exports.getReasoningEngineStatus = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const status = await reasoningEngine.getEngineStatus(investigationId);
    return { success: true, status };
  } catch (error) {
    logger.error("GET_REASONING_STATUS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get reasoning engine status.", error.message);
  }
});

exports.getHypotheses = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const hypotheses = claimId
      ? await alternativeHypothesis.getHypotheses(investigationId, claimId)
      : await alternativeHypothesis.getAllHypotheses(investigationId);
    return { success: true, hypotheses };
  } catch (error) {
    logger.error("GET_HYPOTHESES_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get hypotheses.", error.message);
  }
});

exports.getAssumptions = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const assumptions = claimId
      ? await assumptionDetection.getAssumptions(investigationId, claimId)
      : await assumptionDetection.getAllAssumptions(investigationId);
    return { success: true, assumptions };
  } catch (error) {
    logger.error("GET_ASSUMPTIONS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get assumptions.", error.message);
  }
});

exports.runDeterministicAnalysis = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, claimId } = request.data || {};
  if (!investigationId || !claimId) {
    throw new HttpsError("invalid-argument", "investigationId and claimId are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const [analysis, contradictions, provenance] = await Promise.all([
      deterministicAnalysis.getAnalysisSummary(investigationId, claimId),
      deterministicAnalysis.detectContradictions(investigationId, claimId),
      deterministicAnalysis.validateProvenance(investigationId, claimId)
    ]);
    return { success: true, analysis, contradictions, provenance };
  } catch (error) {
    logger.error("DETERMINISTIC_ANALYSIS_FAILED", { investigationId, claimId, error: error.message });
    throw new HttpsError("internal", "Failed to run deterministic analysis.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Investigator Performance & Trust Engine Endpoints                   */
/* ------------------------------------------------------------------ */

exports.getInvestigationSession = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId } = request.data || {};
  if (!investigationId) throw new HttpsError("invalid-argument", "investigationId is required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const session = await performanceEngine.investigationSession.getSession(investigationId);
    return { success: true, session };
  } catch (error) {
    logger.error("GET_SESSION_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get investigation session.", error.message);
  }
});

exports.getSessionMetrics = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId } = request.data || {};
  if (!investigationId) throw new HttpsError("invalid-argument", "investigationId is required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const metrics = await performanceEngine.investigationSession.getSessionMetrics(investigationId);
    return { success: true, metrics };
  } catch (error) {
    logger.error("GET_SESSION_METRICS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get session metrics.", error.message);
  }
});

exports.getSpecialistPerformance = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { agent } = request.data || {};
  try {
    const perf = agent
      ? await performanceEngine.specialistPerformance.getSpecialistPerformance(agent)
      : await performanceEngine.specialistPerformance.getAllSpecialistPerformance();
    return { success: true, performance: perf };
  } catch (error) {
    logger.error("GET_SPECIALIST_PERFORMANCE_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to get specialist performance.", error.message);
  }
});

exports.getInvestigationStrategy = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId } = request.data || {};
  if (!investigationId) throw new HttpsError("invalid-argument", "investigationId is required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const strategy = await performanceEngine.strategyAnalytics.getInvestigationStrategy(investigationId);
    return { success: true, strategy };
  } catch (error) {
    logger.error("GET_STRATEGY_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get strategy.", error.message);
  }
});

exports.compareStrategies = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  try {
    const comparison = await performanceEngine.strategyAnalytics.compareStrategies(request.auth.uid);
    return { success: true, comparison };
  } catch (error) {
    logger.error("COMPARE_STRATEGIES_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to compare strategies.", error.message);
  }
});

exports.getTrustMetrics = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId } = request.data || {};
  if (!investigationId) throw new HttpsError("invalid-argument", "investigationId is required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const trust = await performanceEngine.trustMetrics.getTrustMetrics(investigationId);
    return { success: true, trust };
  } catch (error) {
    logger.error("GET_TRUST_METRICS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get trust metrics.", error.message);
  }
});

exports.getLearningRecommendations = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { status } = request.data || {};
  try {
    const recommendations = await performanceEngine.learningEngine.getLearningRecommendations(request.auth.uid, status);
    return { success: true, recommendations };
  } catch (error) {
    logger.error("GET_LEARNING_RECOMMENDATIONS_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to get learning recommendations.", error.message);
  }
});

exports.generateLearningRecommendations = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  try {
    const recommendations = await performanceEngine.generateRecommendations(request.auth.uid);
    return { success: true, recommendations };
  } catch (error) {
    logger.error("GENERATE_LEARNING_RECS_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to generate learning recommendations.", error.message);
  }
});

exports.dismissLearningRecommendation = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { recommendationId } = request.data || {};
  if (!recommendationId) throw new HttpsError("invalid-argument", "recommendationId is required.");
  try {
    await performanceEngine.learningEngine.dismissRecommendation(recommendationId);
    return { success: true };
  } catch (error) {
    logger.error("DISMISS_RECOMMENDATION_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to dismiss recommendation.", error.message);
  }
});

exports.getPerformanceDashboard = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId } = request.data || {};
  if (!investigationId) throw new HttpsError("invalid-argument", "investigationId is required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const dashboard = await performanceEngine.getDashboard(investigationId);
    return { success: true, dashboard };
  } catch (error) {
    logger.error("GET_DASHBOARD_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get performance dashboard.", error.message);
  }
});

exports.getCrossInvestigationInsights = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  try {
    const insights = await performanceEngine.getCrossInvestigationInsights(request.auth.uid);
    return { success: true, insights };
  } catch (error) {
    logger.error("GET_CROSS_INSIGHTS_FAILED", { error: error.message });
    throw new HttpsError("internal", "Failed to get cross-investigation insights.", error.message);
  }
});

exports.explainInvestigation = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId } = request.data || {};
  if (!investigationId) throw new HttpsError("invalid-argument", "investigationId is required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const explanation = await performanceEngine.explainabilityEngine.explainInvestigation(investigationId);
    return { success: true, explanation };
  } catch (error) {
    logger.error("EXPLAIN_INVESTIGATION_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to explain investigation.", error.message);
  }
});

exports.explainDecision = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId, decisionId } = request.data || {};
  if (!investigationId || !decisionId) throw new HttpsError("invalid-argument", "investigationId and decisionId are required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const explanation = await performanceEngine.explainabilityEngine.explainDecision(investigationId, decisionId);
    return { success: true, explanation };
  } catch (error) {
    if (error instanceof HttpsError) throw error;
    logger.error("EXPLAIN_DECISION_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to explain decision.", error.message);
  }
});

exports.explainClaim = onCall(async (request) => {
  if (!request.auth) throw new HttpsError("unauthenticated", "You must be signed in.");
  const { investigationId, claimId } = request.data || {};
  if (!investigationId || !claimId) throw new HttpsError("invalid-argument", "investigationId and claimId are required.");
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const explanation = await performanceEngine.explainabilityEngine.explainClaim(investigationId, claimId);
    return { success: true, explanation };
  } catch (error) {
    if (error instanceof HttpsError) throw error;
    logger.error("EXPLAIN_CLAIM_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to explain claim.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Specialist Recommendation Endpoints                                 */
/* ------------------------------------------------------------------ */

exports.getSpecialistRecommendations = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, specialist } = request.data;
  if (!investigationId) {
    throw new HttpsError("invalid-argument", "investigationId is required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { getActiveRecommendations, getSpecialistRecommendations } = require("./specialistRecommendations");
    const recs = specialist
      ? await getSpecialistRecommendations(investigationId, specialist)
      : await getActiveRecommendations(investigationId);
    return { success: true, recommendations: recs };
  } catch (error) {
    logger.error("GET_RECOMMENDATIONS_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to get recommendations.", error.message);
  }
});

exports.publishSpecialistRecommendation = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in.");
  }
  const { investigationId, recommendation } = request.data;
  if (!investigationId || !recommendation) {
    throw new HttpsError("invalid-argument", "investigationId and recommendation are required.");
  }
  try {
    await requireInvestigationOwner(investigationId, request.auth.uid);
    const { publishRecommendation } = require("./specialistRecommendations");
    const result = await publishRecommendation(investigationId, recommendation);
    return { success: true, recommendation: result };
  } catch (error) {
    logger.error("PUBLISH_RECOMMENDATION_FAILED", { investigationId, error: error.message });
    throw new HttpsError("internal", "Failed to publish recommendation.", error.message);
  }
});

/* ------------------------------------------------------------------ */
/*  Workspace Reset                                                     */
/* ------------------------------------------------------------------ */

const {
  deleteUserData: runUserDataDeletion,
  RESET_STAGES,
  RESET_TOTAL_STAGES
} = require("./userDataManager");

const BATCH_SIZE = 500;

async function inventorySource(db, uid, projectId, sourceId) {
  const artifactsRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("artifacts");
  const artifactQuery = artifactsRef.where("sourceId", "==", sourceId);
  const artifactCountSnap = await artifactQuery.count().get();
  const artifactCount = artifactCountSnap.data().count;

  const scanResultRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("scanResults").doc(sourceId);
  const scanSnap = await scanResultRef.get();
  const hasScanResult = scanSnap.exists;

  const timelineRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("timelineEvents");
  const timelineCountSnap = await timelineRef.where("sourceId", "==", sourceId).count().get();
  const timelineCount = timelineCountSnap.data().count;

  const sourceDocRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("sources").doc(sourceId);
  const sourceSnap = await sourceDocRef.get();

  const jobsQuery = db.collection("jobs")
    .where("uid", "==", uid)
    .where("projectId", "==", projectId)
    .where("sourceId", "==", sourceId);
  const jobsCountSnap = await jobsQuery.count().get();
  const jobsCount = jobsCountSnap.data().count;

  return {
    sourceId,
    artifactCount,
    hasScanResult: hasScanResult,
    hasSourceDoc: sourceSnap.exists,
    fileName: sourceSnap.exists ? sourceSnap.data().fileName || sourceId : sourceId,
    timelineCount,
    jobsCount,
    total: artifactCount + (hasScanResult ? 1 : 0) + timelineCount + (sourceSnap.exists ? 1 : 0) + jobsCount
  };
}

async function executeDeleteSource(db, uid, projectId, sourceId) {
  const artifactsRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("artifacts");
  const artifactQuery = artifactsRef.where("sourceId", "==", sourceId);
  const artifactCountSnap = await artifactQuery.count().get();
  const artifactCount = artifactCountSnap.data().count;

  const timelineRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("timelineEvents");
  const timelineQuery = timelineRef.where("sourceId", "==", sourceId);

  const scanResultRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("scanResults").doc(sourceId);

  const sourceDocRef = db
    .collection("users").doc(uid)
    .collection("projects").doc(projectId)
    .collection("sources").doc(sourceId);

  const jobsQuery = db.collection("jobs")
    .where("uid", "==", uid)
    .where("projectId", "==", projectId)
    .where("sourceId", "==", sourceId);

  let deleted = 0;

  if (artifactCount > 0) {
    let offset = 0;
    while (offset < artifactCount) {
      const snap = await artifactQuery.limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let ops = 0;
      for (const doc of snap.docs) {
        batch.delete(doc.ref);
        ops++;
      }
      await batch.commit();
      deleted += ops;
      offset += ops;
    }
  }

  const scanSnap = await scanResultRef.get();
  if (scanSnap.exists) {
    await scanResultRef.delete();
    deleted++;
  }

  const sourceSnap = await sourceDocRef.get();
  if (sourceSnap.exists) {
    await sourceDocRef.delete();
    deleted++;
  }

  const timelineCountSnap = await timelineQuery.count().get();
  const timelineCount = timelineCountSnap.data().count;
  if (timelineCount > 0) {
    let offset = 0;
    while (offset < timelineCount) {
      const snap = await timelineQuery.limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let ops = 0;
      for (const doc of snap.docs) {
        batch.delete(doc.ref);
        ops++;
      }
      await batch.commit();
      deleted += ops;
      offset += ops;
    }
  }

  const jobsCountSnap = await jobsQuery.count().get();
  const jobsCount = jobsCountSnap.data().count;
  if (jobsCount > 0) {
    let offset = 0;
    let jDeleted = 0;
    while (offset < jobsCount) {
      const snap = await jobsQuery.limit(BATCH_SIZE).offset(offset).get();
      const batch = db.batch();
      let ops = 0;
      for (const doc of snap.docs) {
        batch.delete(doc.ref);
        ops++;
      }
      await batch.commit();
      jDeleted += ops;
      offset += ops;
    }
    deleted += jDeleted;
  }

  return { deleted };
}

exports.deleteSource = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to delete sources.");
  }

  const { sourceId, caseId, dryRun } = request.data;
  const uid = request.auth.uid;
  const projectId = request.data.projectId || "sherlock-xprize";

  if (!sourceId || typeof sourceId !== "string" || sourceId.length < 3) {
    throw new HttpsError("invalid-argument", "A valid sourceId is required (3+ chars).");
  }

  const { getFirestore } = require("firebase-admin/firestore");
  const db = getFirestore();
  try {
    await assertSourceRelationship({ uid, caseId, projectId, sourceId, firestore: db });
  } catch (error) {
    throw new HttpsError("permission-denied", "Source relationship validation failed.", error.code);
  }

  if (dryRun) {
    const inventory = await inventorySource(db, uid, projectId, sourceId);
    return { success: true, dryRun: true, ...inventory };
  }

  const result = await runUserDataDeletion({
    uid,
    caseId,
    projectId,
    sourceId,
    deleteAll: false
  });

  logger.info("SOURCE_DELETED", {
    uid,
    caseId,
    projectId,
    sourceId,
    deletedDocs: result.deletedDocs,
    deletedStorageFiles: result.deletedStorageFiles
  });

  return { success: true, dryRun: false, ...result };
});

exports.deleteUserData = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "You must be signed in to delete data.");
  }

  const { sourceId, caseId, deleteAll } = request.data;
  const uid = request.auth.uid;
  const requestedProjectId = request.data.projectId || null;

  if (!sourceId && !deleteAll) {
    throw new HttpsError("invalid-argument", "Provide sourceId or set deleteAll=true.");
  }

  let relationship;
  try {
    relationship = deleteAll
      ? await resolveWorkspaceResetRelationship({ uid, caseId, requestedProjectId })
      : await resolveCaseProjectRelationship({ uid, caseId, projectId: requestedProjectId });
  } catch (error) {
    const reason = error.code || "RELATIONSHIP_VALIDATION_FAILED";
    logger.warn("DATA_DELETION_RELATIONSHIP_REJECTED", {
      uid,
      requestedCaseId: caseId || null,
      requestedProjectId,
      expectedProjectId: caseId || null,
      relationshipMode: null,
      legacyFallbackUsed: false,
      reason
    });
    throw new HttpsError("permission-denied", "Case/project relationship validation failed.", { code: reason, requestedCaseId: caseId, requestedProjectId });
  }
  const { projectId } = relationship;

  logger.info("DELETE_USER_DATA_REQUESTED", {
    uid,
    caseId: relationship.caseId,
    requestedProjectId,
    projectId,
    resolvedCaseDocumentId: relationship.caseId,
    resolvedCaseProjectId: relationship.legacy ? null : relationship.projectId,
    resolvedProjectDocumentId: relationship.projectId,
    expectedProjectId: relationship.projectId,
    schemaVersion: relationship.schemaVersion,
    relationshipMode: relationship.relationshipMode,
    legacyFallbackUsed: relationship.legacy,
    sourceId,
    deleteAll: !!deleteAll
  });

  if (deleteAll) {
    const { ACTIVE_RUN_STATUSES } = require("./recoveryTicketLedger");
    const db = require("firebase-admin/firestore").getFirestore();
    const runsSnap = await db.collection("users").doc(uid)
      .collection("exportTicketLedgers").doc(relationship.caseId)
      .collection("runs")
      .where("status", "in", [...ACTIVE_RUN_STATUSES])
      .limit(1)
      .get();
    if (!runsSnap.empty) {
      throw new HttpsError(
        "failed-precondition",
        "Complete or resolve the paid Recovery Export before clearing this case.",
        "PAID_EXPORT_PENDING"
      );
    }
  }

  try {
    if (deleteAll) {
      const { getFirestore, FieldValue } = require("firebase-admin/firestore");
      const operationId = `reset_${Date.now()}_${randomUUID().replace(/-/g, "").slice(0, 12)}`;
      await getFirestore().collection("users").doc(uid).set({
        workspaceReset: {
          operationId,
          caseId: relationship.caseId,
          projectId,
          schemaVersion: relationship.schemaVersion,
          relationshipMode: relationship.relationshipMode,
          status: "requested",
          stage: "requested",
          stageLabel: "Reset requested",
          deletedDocs: 0,
          deletedStorageFiles: 0,
          completedStages: 0,
          totalStages: RESET_TOTAL_STAGES,
          completedStageIds: [],
          stageCounts: {},
          stages: RESET_STAGES,
          startedAt: FieldValue.delete(),
          completedAt: FieldValue.delete(),
          failedAt: FieldValue.delete(),
          error: FieldValue.delete(),
          requestedAt: FieldValue.serverTimestamp(),
          updatedAt: FieldValue.serverTimestamp()
        }
      }, { merge: true });
      logger.info("DELETE_USER_DATA_ACCEPTED", { uid, projectId, operationId });
      return { success: true, accepted: true, operationId, status: "requested" };
    }

    const result = await runUserDataDeletion({
      uid,
      caseId: relationship.caseId,
      projectId,
      sourceId: sourceId || null,
      deleteAll: false,
      relationship
    });
    logger.info("DELETE_USER_DATA_COMPLETE", { uid, projectId, deletedDocs: result.deletedDocs, deletedStorageFiles: result.deletedStorageFiles });
    return { success: true, ...result };
  } catch (error) {
    logger.error("DELETE_USER_DATA_FAILED", { uid, projectId, error: error.message });
    throw new HttpsError("internal", "Data deletion failed.", error.message);
  }
});

exports.onWorkspaceResetRequested = onDocumentWritten("users/{userId}", async (event) => {
  const after = event.data?.after;
  if (!after?.exists) return;

  const userId = event.params.userId;
  const reset = after.data()?.workspaceReset;
  if (!reset || reset.status !== "requested" || !reset.operationId) {
    return;
  }
  if (!reset.projectId && !reset.caseId) {
    return;
  }

  const { getFirestore, FieldValue } = require("firebase-admin/firestore");
  const db = getFirestore();
  const userRef = db.collection("users").doc(userId);
  const operationId = reset.operationId;
  const caseId = reset.caseId || null;
  const projectId = reset.projectId;
  let relationship;

  try {
    relationship = await resolveWorkspaceResetRelationship({
      uid: userId,
      caseId,
      requestedProjectId: projectId,
      firestore: db
    });
  } catch (error) {
    await userRef.set({
      workspaceReset: {
        ...reset,
        status: "failed",
        stage: "failed",
        stageLabel: "Reset failed",
        error: "Workspace identity validation failed.",
        failedAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      }
    }, { merge: true });
    logger.warn("WORKSPACE_RESET_RELATIONSHIP_REJECTED", {
      uid: userId,
      requestedCaseId: caseId,
      requestedProjectId: projectId,
      expectedProjectId: caseId,
      relationshipMode: reset.relationshipMode || null,
      legacyFallbackUsed: reset.relationshipMode === "historical-explicit-fallback",
      reason: error.code || "RELATIONSHIP_VALIDATION_FAILED"
    });
    return;
  }

  let claimed = false;
  await db.runTransaction(async (tx) => {
    const snap = await tx.get(userRef);
    const current = snap.data()?.workspaceReset;
    if (current?.operationId !== operationId || current?.status !== "requested") {
      return;
    }
    tx.set(userRef, {
      workspaceReset: {
        ...current,
        status: "running",
        stage: "removing_evidence",
        stageLabel: "Removing evidence",
        deletedDocs: Number(current.deletedDocs || 0),
        deletedStorageFiles: Number(current.deletedStorageFiles || 0),
        completedStages: 0,
        totalStages: RESET_TOTAL_STAGES,
        completedStageIds: [],
        stageCounts: current.stageCounts || {},
        stages: RESET_STAGES,
        startedAt: FieldValue.serverTimestamp(),
        completedAt: FieldValue.delete(),
        failedAt: FieldValue.delete(),
        error: FieldValue.delete(),
        updatedAt: FieldValue.serverTimestamp()
      }
    }, { merge: true });
    claimed = true;
  });

  if (!claimed) return;

  logger.info("WORKSPACE_RESET_STARTED", { uid: userId, projectId, operationId });

  const WORKER_TIMEOUT_MS = 480_000;
  let timeoutHandle;
  const timeoutGuard = new Promise((_, reject) => {
    timeoutHandle = setTimeout(() => {
      reject(new Error("Workspace reset worker timed out before completion."));
    }, WORKER_TIMEOUT_MS);
  });

  try {
    const writeResetProgress = async (progress) => {
      await userRef.set({
        workspaceReset: {
          operationId,
          caseId,
          projectId,
          stages: RESET_STAGES,
          ...progress,
          completedAt: FieldValue.delete(),
          failedAt: FieldValue.delete(),
          error: FieldValue.delete(),
          updatedAt: FieldValue.serverTimestamp()
        }
      }, { merge: true });
    };

    const result = await Promise.race([
      runUserDataDeletion({
        uid: userId,
        caseId: relationship.caseId,
        projectId: relationship.projectId,
        sourceId: null,
        deleteAll: true,
        onProgress: writeResetProgress,
        relationship
      }),
      timeoutGuard
    ]);
    if (result.error || result.errors?.length) {
      throw new Error(result.error || result.errors.join("; "));
    }

    clearTimeout(timeoutHandle);
    await userRef.set({
      workspaceReset: {
          operationId,
          caseId,
          projectId,
        status: "complete",
        stage: "complete",
        stageLabel: "Workspace cleared",
        deletedDocs: result.deletedDocs || 0,
        deletedStorageFiles: result.deletedStorageFiles || 0,
        stageCounts: result.stageCounts || {},
        completedStageIds: RESET_STAGES.map((stage) => stage.id),
        completedStages: RESET_TOTAL_STAGES,
        totalStages: RESET_TOTAL_STAGES,
        stages: RESET_STAGES,
        error: FieldValue.delete(),
        failedAt: FieldValue.delete(),
        completedAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      }
    }, { merge: true });

    logger.info("WORKSPACE_RESET_COMPLETE", {
      uid: userId,
      projectId,
      operationId,
      deletedDocs: result.deletedDocs || 0,
      deletedStorageFiles: result.deletedStorageFiles || 0
    });
  } catch (error) {
    clearTimeout(timeoutHandle);
    await userRef.set({
      workspaceReset: {
        operationId,
        caseId,
        projectId,
        status: "failed",
        stage: "failed",
        stageLabel: "Reset failed",
        totalStages: RESET_TOTAL_STAGES,
        stages: RESET_STAGES,
        completedAt: FieldValue.delete(),
        error: error.message || "Workspace reset failed.",
        failedAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      }
    }, { merge: true });

    logger.error("WORKSPACE_RESET_FAILED", {
      uid: userId,
      projectId,
      operationId,
      error: error.message
    });
  }
});



