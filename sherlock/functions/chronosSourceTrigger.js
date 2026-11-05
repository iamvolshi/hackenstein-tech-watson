const { logger } = require("firebase-functions");
const { onDocumentWritten } = require("firebase-functions/v2/firestore");
const { getFirestore } = require("firebase-admin/firestore");
const { runChronosBuild } = require("./chronosMapper");
const {
  initializeChronos,
  failChronos,
  classifyChronosError,
  recordLifecycleTelemetry,
} = require("./chronosLifecycle");

async function handleSourceTextExtracted(event) {
  const afterData = event.data?.after?.data();
  const beforeData = event.data?.before?.data();
  if (!afterData || afterData.status !== "text_extracted") return;
  if (beforeData && beforeData.status === "text_extracted") return;

  const db = getFirestore();
  const { userId, projectId, sourceId } = event.params;
  const attempt = 1;
  const projectBase = db.collection("users").doc(userId).collection("projects").doc(projectId);

  try {
    // Canonical artifacts are expected to exist here. The ingestion worker writes
    // them before it advances the source to text_extracted. Their presence is the
    // prerequisite for a first Chronos build, not evidence of re-ingestion.
    const initialized = await initializeChronos({
      db,
      userId,
      caseId: afterData.caseId,
      projectId,
      sourceId,
      attempt,
    });
    if (!initialized.applied) return initialized;

    await recordLifecycleTelemetry(projectBase, "queued");
    return await runChronosBuild({
      db,
      userId,
      projectId,
      sourceId,
      sourceData: afterData,
      attempt,
    });
  } catch (error) {
    const category = classifyChronosError(error, "TRIGGER_FAILED");
    await failChronos({
      db,
      userId,
      projectId,
      sourceId,
      attempt,
      category,
      diagnosticCode: error.code || category,
    }).catch(() => null);
    await projectBase.collection("sourceSignals").doc(sourceId).set({
      chronosErrorDetail: String(error?.message || "").slice(0, 240)
    }, { merge: true }).catch(() => null);
    await recordLifecycleTelemetry(projectBase, "failed", {
      failureCategory: category,
    }).catch(() => null);
    logger.error("CHRONOS_BUILD_FAILED", {
      sourceId,
      projectId,
      category,
      attempt,
      error: error.message,
    });
    return { applied: false, category };
  }
}

exports.handleSourceTextExtracted = handleSourceTextExtracted;
exports.onSourceTextExtracted = onDocumentWritten(
  "users/{userId}/projects/{projectId}/sources/{sourceId}",
  handleSourceTextExtracted
);
