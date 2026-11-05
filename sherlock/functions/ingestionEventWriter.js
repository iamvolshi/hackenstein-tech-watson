const admin = require("firebase-admin");
const { FieldValue: _FieldValue } = require("firebase-admin/firestore");
const logger = require("firebase-functions/logger");

let _db = null;
function lazyInit() {
  if (!_db) {
    _db = admin.firestore();
  }
}

const STAGE_COLORS = {
  SYSTEM: "system",
  RECEIVED: "received",
  STORAGE: "storage",
  VERIFY: "verify",
  INGEST: "ingest",
  EXTRACT: "extract",
  DETECT: "detect",
  PARSE: "parse",
  CANONICAL: "canonical",
  DEDUP: "dedup",
  INDEX: "index",
  TEMPORAL: "temporal",
  RELATE: "relate",
  GRAPH: "graph",
  AI: "ai",
  SYNTHESIS: "synthesis",
  STORE: "store",
  COMPLETE: "complete",
  SUMMARY: "summary",
  STATUS: "status",
  WARNING: "warning",
  ERROR: "error",
  RETRY: "retry"
};

function isValidStage(stage) {
  return !!STAGE_COLORS[stage];
}

function sanitizeMetadata(meta) {
  const blocked = /secret|key|token|password|auth|credential|private/i;
  const safe = {};
  for (const [k, v] of Object.entries(meta || {})) {
    if (blocked.test(k)) continue;
    if (typeof v === "string" && blocked.test(v)) continue;
    safe[k] = v;
  }
  return safe;
}

function buildEvent({ caseId, jobId, stage, message, detail, severity, progress, source, fileName, fileCount, byteCount, durationMs, errorCode, sequence, metadata }) {
  if (!jobId || !isValidStage(stage)) return null;
  const event = {
    timestamp: _FieldValue.serverTimestamp(),
    stage,
    message: String(message || "").slice(0, 500),
    severity: severity || "info",
    caseId: caseId || "",
    jobId
  };
  if (detail != null) event.detail = String(detail).slice(0, 500);
  if (progress != null) event.progress = Math.min(1, Math.max(0, progress));
  if (source) event.source = String(source).slice(0, 100);
  if (fileName) event.fileName = String(fileName).slice(0, 300);
  if (fileCount != null) event.fileCount = fileCount;
  if (byteCount != null) event.byteCount = byteCount;
  if (durationMs != null) event.durationMs = durationMs;
  if (errorCode) event.errorCode = String(errorCode).slice(0, 100);
  if (Number.isFinite(sequence)) event.sequence = Number(sequence);
  if (metadata && typeof metadata === "object") event.metadata = sanitizeMetadata(metadata);
  return event;
}

async function appendIngestionEvent(input) {
  if (!input?.jobId || !isValidStage(input.stage)) return;
  lazyInit();
  const event = buildEvent(input);
  if (!event) return;
  try {
    const ref = _db.collection("jobs").doc(input.jobId).collection("events").doc();
    await ref.set(event);
  } catch (err) {
    logger.warn("Failed to write ingestion event", err);
  }
}

async function appendIngestionEvents({ jobId, caseId = "", source = "worker", sequenceBase = 0, events = [] }) {
  if (!jobId || !Array.isArray(events) || events.length === 0) return { written: 0 };
  lazyInit();
  let written = 0;
  try {
    for (let i = 0; i < events.length; i += 500) {
      const batch = _db.batch();
      const slice = events.slice(i, i + 500);
      let queued = 0;
      for (let offset = 0; offset < slice.length; offset++) {
        const item = slice[offset];
        const sequence = Number.isFinite(item.sequence) ? item.sequence : sequenceBase + i + offset;
        const event = buildEvent({ ...item, sequence, jobId, caseId: item.caseId || caseId, source: item.source || source });
        if (!event) continue;
        const ref = _db.collection("jobs").doc(jobId).collection("events").doc();
        batch.set(ref, event);
        queued += 1;
      }
      if (queued === 0) continue;
      await batch.commit();
      written += queued;
    }
  } catch (err) {
    logger.warn("Failed to write ingestion event batch", err);
  }
  return { written };
}

module.exports = { appendIngestionEvent, appendIngestionEvents, STAGE_COLORS, sanitizeMetadata };