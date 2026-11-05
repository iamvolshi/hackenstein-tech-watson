const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { investigationRelationshipFields } = require("./identityRelationships");

const ctxCache = {};

function db() {
  return getFirestore();
}

async function getInvestigationContext(investigationId) {
  const cached = ctxCache[investigationId];
  if (cached && Date.now() - cached._cachedAt < 30_000) {
    return cached;
  }
  try {
    const snap = await db().collection("investigations").doc(investigationId).get();
    if (!snap.exists) return null;
    const data = snap.data();
    const ctx = {
      userId: data.userId || data.ownerId || null,
      caseId: data.caseId || null,
      projectId: data.projectId || null
    };
    ctxCache[investigationId] = { ...ctx, _cachedAt: Date.now() };
    return ctx;
  } catch {
    return null;
  }
}

function ensureContext(investigationId, userId, projectId, caseId = null) {
  ctxCache[investigationId] = { userId, projectId, caseId, _cachedAt: Date.now() };
}

async function mirrorTelemetry(investigationId, telemetryEntry) {
  const ctx = await getInvestigationContext(investigationId);
  if (!ctx || !ctx.userId || !ctx.projectId) return;
  try {
    await db()
      .collection("users")
      .doc(ctx.userId)
      .collection("projects")
      .doc(ctx.projectId)
      .collection("agentTelemetry")
      .add({
        agent: telemetryEntry.agent || "unknown",
        code: telemetryEntry.code || "UNKNOWN",
        detail: telemetryEntry.detail || null,
        taskId: telemetryEntry.taskId || null,
        ts: telemetryEntry.ts || FieldValue.serverTimestamp(),
        createdAt: FieldValue.serverTimestamp()
      });
  } catch {
    // mirror failures are non-fatal
  }
}

async function ensureInvestigationDoc(investigationId, userId, projectId, relationship = {}) {
  const snap = await db().collection("investigations").doc(investigationId).get();
  if (snap.exists) {
    const data = snap.data();
    const caseMatches = !relationship.caseId || data.caseId === relationship.caseId;
    if (data.userId === userId && data.projectId === projectId && caseMatches) return;
    const error = new Error("Investigation ownership does not match the authenticated user and project.");
    error.code = "INVESTIGATION_OWNERSHIP_MISMATCH";
    throw error;
  } else {
    if (!relationship.caseId) {
      const error = new Error("New investigations require an immutable case relationship.");
      error.code = "INVESTIGATION_RELATIONSHIP_REQUIRED";
      throw error;
    }
    await db().collection("investigations").doc(investigationId).set({
      investigationId,
      ...investigationRelationshipFields({
        uid: userId,
        caseId: relationship.caseId,
        projectId,
        sourceIds: relationship.sourceIds,
        artifactIds: relationship.artifactIds
      }),
      createdAt: FieldValue.serverTimestamp(),
      status: relationship.status || "created"
    });
  }
  ensureContext(investigationId, userId, projectId, relationship.caseId || null);
}

async function assertInvestigationOwner(investigationId, userId) {
  const ctx = await getInvestigationContext(investigationId);
  if (!ctx || ctx.userId !== userId) {
    const error = new Error("Investigation is not owned by the authenticated user.");
    error.code = "INVESTIGATION_ACCESS_DENIED";
    throw error;
  }
  return ctx;
}

module.exports = {
  getInvestigationContext,
  ensureContext,
  mirrorTelemetry,
  ensureInvestigationDoc,
  assertInvestigationOwner
};
