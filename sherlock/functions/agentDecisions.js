/**
 * Canonical AgentDecision model and scoped writer.
 *
 * One decision object, two storage scopes that match agent responsibility:
 *   - project scope:       users/{uid}/projects/{projectId}/decisions/{id}
 *                          (ingestion agents — e.g. Chronos documents how
 *                           evidence came into existence)
 *   - investigation scope: investigations/{investigationId}/decisions/{id}
 *                          (reasoning agents — e.g. Sherlock, Watson, Wiggins,
 *                           Lestrade, theco document conclusions reached from
 *                           that evidence)
 *
 * The model deliberately does NOT carry prompts, reasoning, or chain-of-thought.
 * It is an auditable outcome record: what an agent decided, with what
 * confidence, over which evidence, and why (reason codes), plus a short
 * human-readable summary. Emitted decisions render directly in the frontend
 * decision ledger (src/decisionLedgerModel.js).
 */

const { getFirestore, FieldValue } = require("firebase-admin/firestore");

const SCOPES = Object.freeze({
  PROJECT: "project",
  INVESTIGATION: "investigation"
});

/* ─── Firestore-safe sanitizer (removes undefined, keeps null) ─── */
function cleanFirestoreValue(value) {
  if (value === undefined) return undefined;
  if (Array.isArray(value)) {
    return value.map(cleanFirestoreValue).filter((item) => item !== undefined);
  }
  if (value && typeof value === "object" && typeof value.toMillis !== "function") {
    const out = {};
    for (const [key, item] of Object.entries(value)) {
      if (item === undefined) continue;
      out[key] = cleanFirestoreValue(item);
    }
    return out;
  }
  return value;
}

/**
 * Build a canonical AgentDecision document.
 *
 * @param {Object} input
 * @param {string} input.agent - canonical agent id (smith, watson,
 *   evidence_association_specialist, theco, chronos, sherlock)
 * @param {string} input.decision - decision code (ACCEPT_EVIDENCE, ...)
 * @param {string} [input.action] - short verb phrase describing the action taken
 * @param {string} [input.status] - outcome status (accepted|flagged|rejected|complete|...)
 * @param {number} [input.confidence] - 0..1 numeric confidence
 * @param {number} [input.durationMs] - elapsed time for the decision
 * @param {string[]} [input.evidenceIds]
 * @param {string[]} [input.sourceIds]
 * @param {string[]} [input.artifactIds]
 * @param {string[]} [input.reasonCodes]
 * @param {string} [input.summary] - short human-readable one-liner
 * @param {string} [input.rationale] - plain-English "why it matters" text
 * @param {Object} [input.metadata] - extra structured context (counts, ids, refs)
 * @param {string} [input.taskId]
 * @param {string} [input.planId]
 * @returns {Object} clean canonical decision payload (without id/timestamps)
 */
function buildAgentDecision(input) {
  const source = input || {};
  return cleanFirestoreValue({
    agent: source.agent || "unknown",
    taskId: source.taskId || null,
    planId: source.planId || null,
    decision: source.decision || "UNKNOWN",
    action: source.action || null,
    status: source.status || null,
    confidence: typeof source.confidence === "number" ? source.confidence : null,
    durationMs: typeof source.durationMs === "number" ? source.durationMs : null,
    evidenceIds: Array.isArray(source.evidenceIds) ? source.evidenceIds : [],
    sourceIds: Array.isArray(source.sourceIds) ? source.sourceIds : [],
    artifactIds: Array.isArray(source.artifactIds) ? source.artifactIds : [],
    reasonCodes: Array.isArray(source.reasonCodes) ? source.reasonCodes : [],
    summary: source.summary || null,
    rationale: source.rationale || null,
    metadata: source.metadata && typeof source.metadata === "object" ? source.metadata : {},
    scope: source.scope || null
  });
}

/**
 * Record a canonical AgentDecision into the appropriate scope.
 *
 * @param {Object} opts
 * @param {Object} [opts.db] - Firestore instance (defaults to getFirestore())
 * @param {string} [opts.investigationId] - present → investigation scope
 * @param {string} [opts.userId] - required for project scope
 * @param {string} [opts.projectId] - required for project scope
 * @param {Object} opts.input - canonical decision fields (see buildAgentDecision)
 * @param {string} [opts.docId] - fixed decision doc id (otherwise auto-generated)
 * @returns {Promise<Object>} the stored document ({ decisionId, ...payload })
 */
async function recordAgentDecision({ db = getFirestore(), investigationId = null, userId = null, projectId = null, input = {}, docId = null }) {
  const scope = investigationId ? SCOPES.INVESTIGATION : SCOPES.PROJECT;
  const doc = buildAgentDecision({ ...input, scope });

  let ref;
  if (scope === SCOPES.INVESTIGATION) {
    ref = db
      .collection("investigations")
      .doc(investigationId)
      .collection("decisions");
  } else {
    if (!userId || !projectId) {
      throw new Error("recordAgentDecision: project scope requires userId and projectId.");
    }
    ref = db
      .collection("users")
      .doc(userId)
      .collection("projects")
      .doc(projectId)
      .collection("decisions");
  }

  const decisionRef = docId ? ref.doc(docId) : ref.doc();
  const payload = {
    decisionId: decisionRef.id,
    ...doc,
    createdAt: FieldValue.serverTimestamp()
  };
  await decisionRef.set(payload, { merge: true });
  return { id: decisionRef.id, ...payload };
}

module.exports = {
  SCOPES,
  cleanFirestoreValue,
  buildAgentDecision,
  recordAgentDecision
};
