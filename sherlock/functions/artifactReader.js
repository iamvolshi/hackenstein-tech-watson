/**
 * Read first-class recovered artifacts for a project.
 * Equality-only filters use Firestore's automatic single-field indexes.
 */
const { FieldValue } = require("firebase-admin/firestore");
const { createHash } = require("crypto");
const { resolveTextPayload } = require("./ingestion/artifactPayload");

const LEGACY_PROJECT_ID = "project_sherlock_live";

async function hydrateArtifactPayloads(data) {
  const next = { ...data };
  const fields = ["extractedContent", "searchableContent"];

  for (const fieldName of fields) {
    const hasInline = typeof next[fieldName] === "string";
    const hasExternal = next.payloads?.[fieldName]?.storagePath
      || (next.contentLocation?.fieldName === fieldName && next.contentLocation?.storagePath);

    if (!hasInline && hasExternal) {
      next[fieldName] = await resolveTextPayload(next, { fieldName });
    }
  }

  return next;
}

async function readProjectArtifacts(projectBase, { sourceId = null, caseId = null } = {}) {
  let query = projectBase.collection("artifacts");
  if (sourceId) query = query.where("sourceId", "==", sourceId);
  if (caseId) query = query.where("caseId", "==", caseId);

  const snapshot = await query.get();
  return Promise.all(snapshot.docs.map(async (doc) => ({
    id: doc.id,
    data: await hydrateArtifactPayloads(doc.data())
  })));
}

function recordSourceId(record) {
  return record?.data?.sourceId || record?.id || null;
}

function selectArtifactFirstRecords(artifactRecords = [], legacyRecords = []) {
  const canonicalSourceIds = new Set(artifactRecords.map(recordSourceId).filter(Boolean));
  const compatibilityRecords = legacyRecords.filter((record) => {
    const sourceId = recordSourceId(record);
    return sourceId && !canonicalSourceIds.has(sourceId);
  });
  const compatibilitySourceIds = [...new Set(compatibilityRecords.map(recordSourceId).filter(Boolean))];

  return {
    records: [...artifactRecords, ...compatibilityRecords],
    readPath: artifactRecords.length
      ? (compatibilityRecords.length ? "artifacts_with_scanResults_compatibility" : "artifacts")
      : (compatibilityRecords.length ? "scanResults_legacy" : "artifacts"),
    compatibilityRecords,
    compatibilitySourceIds,
    artifactRecordCount: artifactRecords.length,
    artifactSourceCount: canonicalSourceIds.size,
    legacyRecordCount: legacyRecords.length
  };
}

function safeSourceHashes(sourceIds = []) {
  return [...new Set(sourceIds.filter(Boolean))]
    .slice(0, 50)
    .map((sourceId) => createHash("sha256").update(String(sourceId)).digest("hex").slice(0, 16));
}

function inferRelationshipMode(projectBase, explicitMode = null) {
  if (explicitMode) return explicitMode;
  if (projectBase?.id === LEGACY_PROJECT_ID) return "historical-explicit-fallback";
  if (projectBase?.id) return "canonical-v1";
  return "unknown";
}

function buildCompatibilityTelemetryEvent(projectBase, subsystem, selection = {}, overrides = {}) {
  const sourceIds = selection?.compatibilitySourceIds || [];
  const successfulFallbacks = Number(overrides.successfulFallbacks ?? sourceIds.length);
  const failedFallbacks = Number(overrides.failedFallbacks || 0);
  const artifactReads = Number(overrides.artifactReads ?? selection.artifactRecordCount ?? 0);
  const relationshipMode = inferRelationshipMode(projectBase, overrides.relationshipMode);
  const safeSubsystem = String(subsystem || "unknown").replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 80);

  return {
    subsystem: safeSubsystem,
    relationshipMode,
    totalReads: 1,
    artifactReads: Math.max(0, artifactReads),
    artifactMisses: Math.max(0, successfulFallbacks + failedFallbacks),
    successfulFallbacks: Math.max(0, successfulFallbacks),
    failedFallbacks: Math.max(0, failedFallbacks),
    historicalHits: relationshipMode === "historical-explicit-fallback" ? Math.max(0, successfulFallbacks) : 0,
    version1Hits: relationshipMode === "canonical-v1" ? Math.max(0, successfulFallbacks) : 0,
    sourceHashes: safeSourceHashes(sourceIds)
  };
}

async function recordCompatibilityUsage(projectBase, subsystem, selection, overrides = {}) {
  const event = buildCompatibilityTelemetryEvent(projectBase, subsystem, selection, overrides);

  try {
    const metricRef = projectBase.collection("state").doc("scanResultsCompatibility");
    const metricSnap = await metricRef.get();
    const increments = {
      totalReads: FieldValue.increment(event.totalReads),
      artifactReads: FieldValue.increment(event.artifactReads),
      artifactMisses: FieldValue.increment(event.artifactMisses),
      successfulFallbacks: FieldValue.increment(event.successfulFallbacks),
      failedFallbacks: FieldValue.increment(event.failedFallbacks),
      historicalHits: FieldValue.increment(event.historicalHits),
      version1Hits: FieldValue.increment(event.version1Hits),
      totalHits: FieldValue.increment(event.successfulFallbacks),
      lastSubsystem: event.subsystem,
      lastRelationshipMode: event.relationshipMode,
      lastObservedAt: FieldValue.serverTimestamp(),
      lastSourceHashes: event.sourceHashes
    };
    if (!metricSnap.exists) {
      increments.observationStartedAt = FieldValue.serverTimestamp();
    }
    await Promise.all([
      metricRef.set(increments, { merge: true }),
      metricRef.collection("subsystems").doc(event.subsystem).set({
        ...increments,
        hits: FieldValue.increment(event.successfulFallbacks)
      }, { merge: true })
    ]);
    return true;
  } catch (error) {
    console.warn("scanResults compatibility telemetry failed", {
      subsystem,
      error: error.message
    });
    return false;
  }
}

module.exports = {
  readProjectArtifacts,
  hydrateArtifactPayloads,
  selectArtifactFirstRecords,
  buildCompatibilityTelemetryEvent,
  recordCompatibilityUsage
};
