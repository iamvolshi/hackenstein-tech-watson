const { resolveTextPayload } = require("./ingestion/artifactPayload");
const { parseConversationMessages } = require("./ingestion/recoveryModel");

const RECONSTRUCTION_VERSION = 1;

function timestampIso(value) {
  if (!value) return null;
  if (typeof value.toDate === "function") return value.toDate().toISOString();
  const seconds = value._seconds ?? value.seconds;
  if (Number.isFinite(seconds)) return new Date(seconds * 1000).toISOString();
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

function reconstructionWarnings(record, content) {
  const warnings = [...new Set(Array.isArray(record.warnings) ? record.warnings.map(String) : [])].slice(0, 20);
  if ((record.sourceMessageRange?.start || 0) > 0) warnings.push("FRAGMENT_RECONSTRUCTED");
  if (Number(record.confidence || 0) < 0.5) warnings.push("LOW_CONFIDENCE");
  if (record.exactDuplicateOf) warnings.push("POSSIBLE_DUPLICATE");
  if (!content.trim()) warnings.push("SOURCE_CONTENT_UNAVAILABLE");
  return [...new Set(warnings)].slice(0, 20);
}

function reconstructText(record, artifact, sourceText) {
  if (artifact.type !== "conversation") return String(sourceText || "").trim();
  const messages = parseConversationMessages(sourceText);
  const range = record.sourceMessageRange || { start: 0, end: 0 };
  return messages
    .filter((message) => message.index >= range.start && message.index <= range.end)
    .map((message) => message.content.trim())
    .filter(Boolean)
    .join("\n\n")
    .replace(/^(?:here(?:'s| is)\s+)?(?:the\s+)?(?:requested|updated)\s+(?:document|file):\s*/i, "")
    .trim();
}

function nativeSourceForArtifact(artifact) {
  if (artifact.type === "conversation") return null;
  const materialized = artifact.recovery?.status === "materialized" && Boolean(artifact.storagePath);
  const storagePath = materialized ? artifact.storagePath : (artifact.storagePath || artifact.sourceStoragePath);
  if (!storagePath) return null;
  return {
    storagePath,
    archivePosition: materialized ? null : (artifact.archivePosition || artifact.metadata?.archivePath || null),
    provenanceArchivePosition: artifact.archivePosition || artifact.metadata?.archivePath || null,
    provenanceStoragePath: artifact.sourceStoragePath || null,
    originalFileName: artifact.originalFileName || artifact.fileName || artifact.title || null,
    displayFileName: artifact.fileName || artifact.title || artifact.originalFileName || null,
    mimeType: artifact.mimeType || artifact.rawMetadata?.mimeType || "application/octet-stream",
    checksum: artifact.checksum || null,
    sizeBytes: Number(artifact.sizeBytes || 0),
    materialized
  };
}

async function reconstructRecoveryArtifact({ project, bucket, recoveryId, includeSource = false }) {
  const [recordSnapshot, overlaySnapshot] = await Promise.all([
    project.collection("recoveryArtifacts").doc(recoveryId).get(),
    project.collection("recoveryArtifactEdits").doc(recoveryId).get()
  ]);
  if (!recordSnapshot.exists) throw Object.assign(new Error("Recovery artifact not found."), { code: "NOT_FOUND" });
  const canonical = { recoveryId: recordSnapshot.id, ...recordSnapshot.data() };
  const overlay = overlaySnapshot.exists ? overlaySnapshot.data() : null;
  const sourceSnapshot = await project.collection("artifacts").doc(canonical.sourceArtifactId).get();
  if (!sourceSnapshot.exists) throw Object.assign(new Error("Canonical source artifact is unavailable."), { code: "SOURCE_NOT_FOUND" });
  const artifact = { id: sourceSnapshot.id, ...sourceSnapshot.data() };
  const hasExtracted = typeof artifact.extractedContent === "string" || artifact.payloads?.extractedContent || artifact.contentLocation?.fieldName === "extractedContent";
  const sourceText = await resolveTextPayload(artifact, { fieldName: hasExtracted ? "extractedContent" : "searchableContent", bucket });
  const content = reconstructText(canonical, artifact, sourceText);
  const reconstruction = {
    schemaVersion: RECONSTRUCTION_VERSION,
    recoveryId,
    title: overlay?.displayTitle || canonical.title,
    canonicalTitle: canonical.title,
    category: overlay?.chosenCategory || canonical.artifactType,
    canonicalCategory: canonical.artifactType,
    project: overlay?.projectLabel || canonical.projectLabel || canonical.projectId,
    estimatedDate: timestampIso(canonical.estimatedCreatedAt),
    origin: canonical.origin,
    confidence: Number(canonical.confidence || 0),
    content,
    warnings: reconstructionWarnings(canonical, content),
    duplicate: {
      exactDuplicateOf: canonical.exactDuplicateOf || null,
      duplicateGroupId: canonical.duplicateGroupId || null
    },
    revision: {
      revisionGroupId: canonical.revisionGroupId || null,
      revisionIndex: Number(canonical.revisionIndex || 1)
    },
    provenance: {
      canonicalArtifactId: canonical.sourceArtifactId,
      canonicalPath: canonical.canonicalPath,
      sourceId: canonical.sourceId || artifact.sourceId || null,
      conversationId: canonical.sourceConversationId || artifact.conversationId || null,
      conversationTitle: canonical.sourceConversationTitle || artifact.title || null,
      messageRange: canonical.sourceMessageRange || { start: 0, end: 0 }
    },
    nativeSource: nativeSourceForArtifact(artifact),
    canonical,
    overlay
  };
  if (includeSource) {
    const messages = artifact.type === "conversation" ? parseConversationMessages(sourceText) : [];
    const range = canonical.sourceMessageRange || { start: 0, end: 0 };
    reconstruction.source = {
      available: true,
      artifactId: artifact.id,
      sourceId: artifact.sourceId || null,
      conversationId: artifact.conversationId || null,
      title: artifact.title || null,
      createdAt: artifact.createdAt || null,
      updatedAt: artifact.updatedAt || null,
      archivePosition: artifact.archivePosition || null,
      messageRange: range,
      surroundingContext: messages.length
        ? messages.slice(Math.max(0, range.start - 1), Math.min(messages.length, range.end + 2)).map((message) => ({
          index: message.index, role: message.role, content: message.content.slice(0, 4000)
        }))
        : [{ index: 0, role: "source", content: content.slice(0, 4000) }]
    };
  }
  return reconstruction;
}

module.exports = {
  RECONSTRUCTION_VERSION,
  timestampIso,
  reconstructionWarnings,
  reconstructText,
  nativeSourceForArtifact,
  reconstructRecoveryArtifact
};
