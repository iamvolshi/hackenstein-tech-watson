const path = require("path");

const DEFAULT_MIME = "application/octet-stream";

function normalizeTimestamp(value) {
  if (value == null || value === "") return null;
  if (typeof value === "number" && Number.isFinite(value)) {
    const millis = value > 1e12 ? value : value * 1000;
    const date = new Date(millis);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  if (typeof value.toDate === "function") {
    const date = value.toDate();
    return date instanceof Date && !Number.isNaN(date.getTime()) ? date : null;
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function sanitizeFileStem(value, fallback = "recovered_file") {
  const cleaned = String(value || fallback)
    .normalize("NFKC")
    .replace(/[<>:"/\\|?*\u0000-\u001f]/g, " ")
    .replace(/[\s.]+$/g, "")
    .replace(/^\.+/g, "")
    .replace(/\s+/g, "_")
    .replace(/_+/g, "_")
    .trim();
  return (cleaned || fallback).slice(0, 120);
}

function sanitizeOutputFileName(value, fallback = "recovered_file.dat") {
  const raw = path.basename(String(value || fallback));
  const extension = path.extname(raw).replace(/^\./, "").toLowerCase();
  const stem = sanitizeFileStem(path.basename(raw, path.extname(raw)), "recovered_file");
  const safeExtension = /^[a-z0-9]{1,12}$/.test(extension) ? extension : "dat";
  return `${stem}.${safeExtension}`;
}

function allocateTranscriptFileName({ title, index = 0, usedNames = null }) {
  const fallback = `conversation_${String(index + 1).padStart(4, "0")}`;
  const stem = sanitizeFileStem(title, fallback);
  let candidate = `${stem}.txt`;
  if (!usedNames) return candidate;

  let suffix = 2;
  while (usedNames.has(candidate.toLowerCase())) {
    candidate = `${stem}_${suffix}.txt`;
    suffix += 1;
  }
  usedNames.add(candidate.toLowerCase());
  return candidate;
}

function getConversationSpan({ conversation = {}, messages = [] } = {}) {
  const messageDates = messages
    .map((message) => normalizeTimestamp(message?.timestamp))
    .filter(Boolean)
    .sort((a, b) => a.getTime() - b.getTime());

  const fallbackStart = normalizeTimestamp(conversation.create_time);
  const fallbackEnd = normalizeTimestamp(conversation.update_time);
  const started = messageDates[0] || fallbackStart || fallbackEnd || null;
  const ended = messageDates[messageDates.length - 1] || fallbackEnd || fallbackStart || started;

  return {
    startedAt: started ? started.toISOString() : null,
    endedAt: ended ? ended.toISOString() : null,
    durationMs: started && ended ? Math.max(0, ended.getTime() - started.getTime()) : 0,
  };
}

function formatTranscript({ title, messages = [], startedAt = null, endedAt = null } = {}) {
  const lines = [
    "SHERLOCK RECOVERED TRANSCRIPT",
    `Title: ${String(title || "Untitled")}`,
    `Started: ${startedAt || "Timestamp unavailable"}`,
    `Ended: ${endedAt || startedAt || "Timestamp unavailable"}`,
    `Messages: ${messages.length}`,
    "Source: conversations.json",
    "",
  ];

  for (const message of messages) {
    const date = normalizeTimestamp(message?.timestamp);
    const timestamp = date ? date.toISOString() : "timestamp unavailable";
    const role = String(message?.role || "unknown").trim().toUpperCase();
    lines.push(`[${timestamp}] ${role}`, String(message?.content || ""), "");
  }

  return `${lines.join("\n").trimEnd()}\n`;
}

function buildRecoveredStoragePath({ uid, projectId, sourceId, artifactId, fileName }) {
  const safeArtifactId = sanitizeFileStem(artifactId, "artifact");
  const safeFileName = sanitizeOutputFileName(fileName);
  return `users/${uid}/projects/${projectId}/sources/${sourceId}/recovered/${safeArtifactId}/${safeFileName}`;
}

function contentDisposition(fileName) {
  const safeAscii = String(fileName || "recovered_file.dat").replace(/["\\\r\n]/g, "_");
  return `inline; filename="${safeAscii}"; filename*=UTF-8''${encodeURIComponent(fileName)}`;
}

async function materializeRecoveredArtifact({ artifact, bucket, uid, projectId, artifactId }) {
  const next = { ...artifact };
  const rawContent = next._recoveredBuffer ?? next._recoveredText;
  delete next._recoveredBuffer;
  delete next._recoveredText;

  if (rawContent == null) return next;
  if (!bucket || typeof bucket.file !== "function") {
    throw new Error("Recovered artifact storage bucket is unavailable.");
  }

  const outputFileName = sanitizeOutputFileName(
    next.fileName || next.displayName || next.title,
    `${artifactId}.dat`
  );
  const storagePath = buildRecoveredStoragePath({ uid, projectId, sourceId: next.sourceId, artifactId, fileName: outputFileName });
  const buffer = Buffer.isBuffer(rawContent) ? rawContent : Buffer.from(String(rawContent), "utf8");
  const mimeType = next.mimeType || DEFAULT_MIME;

  await bucket.file(storagePath).save(buffer, {
    resumable: false,
    metadata: {
      contentType: mimeType,
      cacheControl: "private, max-age=0, no-transform",
      contentDisposition: contentDisposition(outputFileName),
      metadata: {
        artifactId: String(artifactId),
        sourceId: String(next.sourceId || ""),
        recovered: "true",
      },
    },
  });

  next.fileName = outputFileName;
  next.displayName = outputFileName;
  next.storagePath = storagePath;
  next.recovery = {
    status: "materialized",
    sourceLabel: next.recovery?.sourceLabel || next.originalFileName || next.archivePosition || null,
    outputFileName,
    storagePath,
    renamed: Boolean(next.originalFileName && next.originalFileName !== outputFileName),
  };
  return next;
}

function buildRecoveryActivityEvent(artifact) {
  if (!artifact?.recovery || artifact.recovery.status !== "materialized") return null;
  const sourceLabel = artifact.recovery.sourceLabel || artifact.originalFileName || artifact.archivePosition || "Recovered object";
  const outputFileName = artifact.recovery.outputFileName || artifact.fileName || artifact.title;
  return {
    stage: "STORE",
    message: artifact.type === "conversation" ? "Transcript recovered" : "File recovered",
    detail: outputFileName,
    fileName: outputFileName,
    metadata: {
      eventKind: "recovered_file",
      artifactId: artifact.id || null,
      sourceLabel,
      outputFileName,
      renamed: sourceLabel !== outputFileName,
      mimeType: artifact.mimeType || DEFAULT_MIME,
      storagePath: artifact.storagePath || null,
      artifactType: artifact.type || "unknown",
    },
  };
}

module.exports = {
  normalizeTimestamp,
  sanitizeFileStem,
  sanitizeOutputFileName,
  allocateTranscriptFileName,
  getConversationSpan,
  formatTranscript,
  buildRecoveredStoragePath,
  materializeRecoveredArtifact,
  buildRecoveryActivityEvent,
};
