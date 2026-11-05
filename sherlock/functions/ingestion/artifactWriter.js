const path = require("path");
const { FieldValue } = require("firebase-admin/firestore");
const { classifyEvidenceClass } = require("./evidenceClassifier");
const { prepareTextPayload } = require("./artifactPayload");
const {
  materializeRecoveredArtifact,
  buildRecoveryActivityEvent,
} = require("./recoveredFile");
const { appendIngestionEvents } = require("../ingestionEventWriter");

const MAX_BATCH_SIZE = 500;
const ARTIFACT_INLINE_TEXT_MAX_BYTES = 16 * 1024;
const MATERIALIZATION_CONCURRENCY = 12;
const MATERIALIZATION_CHUNK_SIZE = 36;

async function mapWithConcurrency(items, concurrency, mapper) {
  const results = new Array(items.length);
  let cursor = 0;
  async function worker() {
    while (true) {
      const index = cursor++;
      if (index >= items.length) return;
      results[index] = await mapper(items[index], index);
    }
  }
  await Promise.all(Array.from({ length: Math.min(concurrency, items.length) }, () => worker()));
  return results;
}

async function externalizeArtifactPayloads({ artifact, bucket, uid, projectId, artifactId }) {
  let next = await materializeRecoveredArtifact({ artifact, bucket, uid, projectId, artifactId });

  if (typeof next.extractedContent === "string") {
    const payload = await prepareTextPayload({
      bucket,
      uid,
      projectId,
      ownerType: "artifacts",
      ownerId: artifactId,
      fieldName: "extractedContent",
      text: next.extractedContent,
      inlineMaxBytes: ARTIFACT_INLINE_TEXT_MAX_BYTES
    });
    delete next.extractedContent;
    Object.assign(next, payload.fields);
  }

  if (typeof next.searchableContent === "string") {
    const payload = await prepareTextPayload({
      bucket,
      uid,
      projectId,
      ownerType: "artifacts",
      ownerId: artifactId,
      fieldName: "searchableContent",
      text: next.searchableContent,
      inlineMaxBytes: ARTIFACT_INLINE_TEXT_MAX_BYTES
    });
    delete next.searchableContent;
    next.payloads = { ...(next.payloads || {}), ...(payload.fields.payloads || {}) };
    Object.assign(next, {
      previewText: next.previewText || payload.fields.previewText,
      previewLength: next.previewLength || payload.fields.previewLength,
      payloadByteLength: Math.max(Number(next.payloadByteLength || 0), payload.fields.payloadByteLength),
      payloadCharLength: Math.max(Number(next.payloadCharLength || 0), payload.fields.payloadCharLength),
      payloadHash: next.payloadHash || payload.fields.payloadHash,
      contentExternalized: next.contentExternalized || payload.fields.contentExternalized
    });
    if (!payload.externalized) next.searchableContent = payload.fields.searchableContent;
  }

  return next;
}

async function writeMixedArtifacts({ db, uid, projectId, sourceId, artifacts, bucket, jobId = null }) {
  if (!artifacts || !artifacts.length) return { written: 0 };

  const artifactsRef = db
    .collection("users")
    .doc(uid)
    .collection("projects")
    .doc(projectId)
    .collection("artifacts");

  let written = 0;
  const now = FieldValue.serverTimestamp();

  for (let i = 0; i < artifacts.length; i += MATERIALIZATION_CHUNK_SIZE) {
    const batch = db.batch();
    const slice = artifacts.slice(i, i + MATERIALIZATION_CHUNK_SIZE);
    const prepared = await mapWithConcurrency(slice, MATERIALIZATION_CONCURRENCY, async (art, sliceIndex) => {
      const artifactId = art.id || `${sourceId}_file_${i + sliceIndex}`;
      const artifact = await externalizeArtifactPayloads({ artifact: art, bucket, uid, projectId, artifactId });
      return { artifactId, artifact, activity: buildRecoveryActivityEvent(artifact) };
    });
    const activityEvents = [];
    for (const { artifactId, artifact, activity } of prepared) {
      if (activity) activityEvents.push(activity);
      batch.set(artifactsRef.doc(artifactId), {
        ...artifact,
        sourceId,
        uid,
        projectId,
        importedAt: now,
        updatedAt: now,
      }, { merge: true });
    }

    await batch.commit();
    if (jobId && activityEvents.length) {
      await appendIngestionEvents({ jobId, caseId: projectId, source: "worker", sequenceBase: 1000000 + i, events: activityEvents });
    }
    written += slice.length;
  }

  return { written };
}

function buildFileArtifact({ fileInfo, preview, checksum, sourceId, caseId, sourceFileName, sourceStoragePath, originalFileName }) {
  const meta = preview ? { ...(preview.metadata || {}) } : {};
  if (fileInfo.detector) meta.detector = fileInfo.detector;
  if (fileInfo.detectionConfidence != null) meta.detectionConfidence = fileInfo.detectionConfidence;
  if (fileInfo.path) meta.archivePath = fileInfo.path;

  const rawName = fileInfo.fileName || "file";
  const rawExtensionWithDot = path.extname(rawName);
  const rawExt = rawExtensionWithDot.replace(/^\./, "").toLowerCase();
  const detectedExt = String(fileInfo.extension || "").replace(/^\./, "").toLowerCase();
  const detectedReliable = detectedExt
    && detectedExt !== "dat"
    && detectedExt !== "unknown"
    && (fileInfo.detectionConfidence > 0.3
      || (fileInfo.detector && fileInfo.detector !== "none" && fileInfo.detector !== "filename"));
  const finalExt = detectedReliable ? detectedExt : (rawExt || "dat");
  const base = rawExtensionWithDot ? rawName.slice(0, -rawExtensionWithDot.length) : rawName;
  const finalName = finalExt === rawExt && rawExt ? rawName : `${base}.${finalExt}`;

  const artifact = {
    id: fileInfo.id,
    type: fileInfo.type || "unknown",
    provider: "file_discovery",
    title: finalName,
    fileName: finalName,
    displayName: finalName,
    originalFileName: originalFileName || rawName,
    extension: finalExt,
    mimeType: fileInfo.mimeType || "",
    sizeBytes: fileInfo.uncompressedSize || 0,
    createdAt: new Date().toISOString(),
    sourceId,
    caseId: caseId || null,
    conversationId: null,
    conversationIndex: null,
    messageCount: 0,
    charCount: preview ? preview.charCount || 0 : 0,
    preview: preview ? preview.preview || "" : "",
    checksum: checksum || "",
    storagePath: null,
    archivePosition: fileInfo.path || null,
    sourceFileName: sourceFileName || null,
    sourceStoragePath: sourceStoragePath || null,
    parentArtifactId: null,
    relationType: null,
    recovery: {
      status: "pending",
      sourceLabel: originalFileName || rawName,
      outputFileName: finalName,
      renamed: (originalFileName || rawName) !== finalName,
    },
    metadata: meta,
  };
  artifact.evidenceClass = classifyEvidenceClass(artifact).evidenceClass;
  return artifact;
}

function buildAssetArtifact({ assetInfo, conversationArtifactId, preview, checksum, sourceId, caseId, sourceFileName, sourceStoragePath, originalFileName }) {
  const base = buildFileArtifact({
    fileInfo: assetInfo,
    preview,
    checksum,
    sourceId,
    caseId,
    sourceFileName,
    sourceStoragePath,
    originalFileName,
  });

  const artifact = {
    ...base,
    id: assetInfo.id,
    parentArtifactId: conversationArtifactId,
    relationType: "attachment",
    conversationId: assetInfo.conversationId || null,
    conversationIndex: assetInfo.conversationIndex || null,
  };
  artifact.evidenceClass = classifyEvidenceClass(artifact).evidenceClass;
  return artifact;
}

module.exports = {
  writeMixedArtifacts,
  buildFileArtifact,
  buildAssetArtifact,
  externalizeArtifactPayloads,
  ARTIFACT_INLINE_TEXT_MAX_BYTES,
  MATERIALIZATION_CONCURRENCY,
  MATERIALIZATION_CHUNK_SIZE,
  mapWithConcurrency
};
