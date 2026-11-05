/**
 * Smith Worker — deterministic evidence-integrity assessment.
 * Smith reports observable artifact properties and never reconstructs a case.
 */

const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { claimTask, updateTaskStatus } = require("./taskManager");

const WORKER_ID = "smith";
const TELEMETRY_SOURCE = "smith";
const DEFAULT_CAPABILITY = "fast"; // retained for public compatibility

const SMITH_SYSTEM_PROMPT = [
  "You are Smith, an integrity verification worker in a forensic investigation system.",
  "Assess only observable integrity, provenance, extraction, duplication, and timestamp reliability.",
  "Never reconstruct chronology, infer intent or motive, assign blame or guilt, fill gaps, or resolve contradictions.",
  "Never claim a hash or other verification occurred unless an actual comparison was performed.",
  "You MUST return valid JSON only.",
  "Valid decisions: ACCEPT_EVIDENCE, FLAG_EVIDENCE, REJECT_EVIDENCE.",
  "Valid legacy flags: METADATA_MISMATCH, TIMESTAMP_ANOMALY, DUPLICATE_CONTENT, CORRUPTION_SUSPECTED, LOW_CONFIDENCE, SUSPICIOUS_PATTERN.",
  "Valid reason codes include METADATA_VALID and NO_CORRUPTION_DETECTED."
].join("\n");

const INTEGRITY_STATES = new Set(["verified", "intact", "partially_verified", "unverified", "degraded", "corrupt", "inconsistent", "unsupported"]);
const DERIVED_TYPES = new Set(["screenshot", "transcript", "transcription", "ocr", "forwarded_copy", "converted_copy", "summary", "derived_extraction"]);

function stableUnique(values) {
  return [...new Set(values.filter((v) => v !== null && v !== undefined && v !== ""))]
    .sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)));
}

function cleanFirestoreValue(value) {
  if (Array.isArray(value)) return value.filter((v) => v !== undefined).map(cleanFirestoreValue);
  if (value && typeof value === "object" && !(value instanceof Date) && Object.getPrototypeOf(value) === Object.prototype) {
    return Object.fromEntries(Object.entries(value)
      .filter(([, v]) => v !== undefined)
      .map(([k, v]) => [k, cleanFirestoreValue(v)]));
  }
  return value;
}

function bounded(value) {
  return Math.max(0, Math.min(1, Math.round(value * 100) / 100));
}

function explicitId(artifact, names) {
  for (const name of names) {
    if (artifact[name] !== undefined && artifact[name] !== null && String(artifact[name]).trim()) return String(artifact[name]);
  }
  return null;
}

function addFinding(list, assessment, type, severity, description, basis, confidence, certainty = "confirmed", relatedArtifactIds = []) {
  list.push(cleanFirestoreValue({
    sourceId: assessment.sourceId,
    artifactId: assessment.artifactId,
    type,
    severity,
    description,
    basis,
    confidence: bounded(confidence),
    certainty,
    relatedArtifactIds: stableUnique([assessment.artifactId, ...relatedArtifactIds])
  }));
}

function normalizeClassification(artifact) {
  const existing = String(artifact.evidenceClass || artifact.classification || "").toLowerCase();
  if (["primary", "secondary", "system"].includes(existing)) return existing[0].toUpperCase() + existing.slice(1);
  const provenance = String(artifact.provenance?.type || artifact.provenanceType || "").toLowerCase();
  if (artifact.provider === "system" || artifact.type === "system" || artifact.systemGenerated === true) return "System";
  if (DERIVED_TYPES.has(provenance) || artifact.relationType || artifact.parentArtifactId) return "Secondary";
  if (["original_export", "native_file"].includes(provenance) || artifact.provider === "file_upload") return "Primary";
  return "Unknown";
}

function assessHash(artifact) {
  const expected = artifact.checksum || artifact.hash || artifact.contentHash || artifact.metadata?.checksum || null;
  const computed = artifact.computedChecksum || artifact.computedHash || artifact.scanResults?.computedChecksum || artifact.scanResults?.computedHash || null;
  const algorithm = artifact.hashAlgorithm || artifact.metadata?.hashAlgorithm || null;
  if (!expected && !computed) return { present: false, algorithm, expected: null, computed: null, verified: false, status: "not_available" };
  if (!expected || !computed) return { present: true, algorithm, expected, computed, verified: false, status: "present_unverified" };
  const matched = String(expected).toLowerCase() === String(computed).toLowerCase();
  return { present: true, algorithm, expected: String(expected), computed: String(computed), verified: matched, status: matched ? "matched" : "mismatched" };
}

function timestampAssessment(artifact) {
  const sourceValues = [artifact.sourceCreatedAt, artifact.sourceModifiedAt, artifact.createdAt, artifact.modifiedAt]
    .filter((v) => v !== null && v !== undefined && v !== "");
  const ingestionValues = [artifact.processedAt, artifact.uploadedAt, artifact.importedAt].filter(Boolean);
  if (!sourceValues.length) {
    return ingestionValues.length
      ? { status: "ingestion_only", confidence: 0.45, issues: ["Only ingestion or processing timestamps are available."] }
      : { status: "missing", confidence: 0, issues: ["No timestamp is available."] };
  }
  const invalid = sourceValues.filter((v) => Number.isNaN(new Date(v).getTime()));
  if (invalid.length) return { status: "invalid", confidence: 0.1, issues: stableUnique(invalid.map((v) => `Invalid timestamp: ${String(v)}`)) };
  const created = artifact.sourceCreatedAt || artifact.createdAt;
  const modified = artifact.sourceModifiedAt || artifact.modifiedAt;
  if (created && modified && new Date(created).getTime() > new Date(modified).getTime()) {
    return { status: "conflicting", confidence: 0.25, issues: ["Created timestamp is later than modified timestamp; no ordering conclusion was made."] };
  }
  const ambiguous = sourceValues.some((v) => typeof v === "string" && !/(Z|[+-]\d{2}:?\d{2})$/i.test(v));
  return ambiguous
    ? { status: "ambiguous", confidence: 0.55, issues: ["At least one timestamp has no explicit timezone."] }
    : { status: "plausible", confidence: 0.75, issues: [] };
}

function extractionAssessment(artifact) {
  const parserStatus = String(artifact.parserStatus || artifact.scanResults?.parserStatus || artifact.metadata?.parserStatus || "").toLowerCase();
  const parserError = artifact.parserError || artifact.scanResults?.parserError || artifact.metadata?.parserError;
  const warnings = artifact.parserWarnings || artifact.scanResults?.warnings || artifact.metadata?.parserWarnings || [];
  const unsupported = parserStatus === "unsupported" || artifact.supported === false;
  if (unsupported) return { status: "failed", confidence: 0.9, issues: ["Format is unsupported by the available parser."] };
  if (parserError || parserStatus === "failed" || parserStatus === "error") return { status: "failed", confidence: 0.9, issues: stableUnique([`Parser failure: ${parserError || parserStatus}`]) };
  if (artifact.extractionComplete === false || parserStatus === "partial" || warnings.length) {
    return { status: "partial", confidence: 0.65, issues: stableUnique([...(Array.isArray(warnings) ? warnings : [warnings]), "Extraction is incomplete."]) };
  }
  const content = artifact.extractedContent ?? artifact.contentPreview ?? artifact.preview;
  const size = artifact.byteSize ?? artifact.sizeBytes ?? artifact.size ?? artifact.fileSize;
  if ((size || 0) > 0 && content === "") return { status: "degraded", confidence: 0.5, issues: ["A non-empty source produced empty extracted content."] };
  if (typeof content === "string") return { status: "usable", confidence: artifact.extractionConfidence == null ? 0.75 : bounded(Number(artifact.extractionConfidence)), issues: [] };
  return { status: "unknown", confidence: 0, issues: ["Extraction status is unavailable."] };
}

function provenanceAssessment(artifact, classification) {
  const explicit = artifact.provenance?.type || artifact.provenanceType || null;
  const type = explicit || (classification === "System" ? "system_generated" : classification === "Secondary" ? "derived_extraction" : "unknown");
  const signals = stableUnique([
    explicit ? `Explicit provenance type: ${explicit}` : null,
    artifact.provider ? `Provider: ${artifact.provider}` : null,
    artifact.parentArtifactId ? `Derived from artifact: ${artifact.parentArtifactId}` : null
  ]);
  return { type, confidence: explicit ? 0.8 : type === "unknown" ? 0.2 : 0.6, signals };
}

function sequenceGaps(artifact) {
  const sequence = artifact.sequenceNumbers || artifact.metadata?.sequenceNumbers || artifact.messageIds;
  if (!Array.isArray(sequence)) return [];
  const nums = stableUnique(sequence.map(Number).filter(Number.isFinite)).sort((a, b) => a - b);
  const gaps = [];
  for (let i = 1; i < nums.length; i++) {
    if (nums[i] > nums[i - 1] + 1) gaps.push(`Sequence identifiers jump from ${nums[i - 1]} to ${nums[i]}; records ${nums[i - 1] + 1}-${nums[i] - 1} were not present.`);
  }
  return gaps;
}

function assessArtifact(artifact = {}, allArtifacts = []) {
  const artifactId = explicitId(artifact, ["artifactId", "id"]);
  const sourceId = explicitId(artifact, ["sourceId", "evidenceId"]);
  const assessment = { artifactId, sourceId, caseId: explicitId(artifact, ["caseId"]), classification: normalizeClassification(artifact) };
  const findings = [];
  const positive = [];
  const negative = [];
  const unknown = [];
  const limitations = [];
  const warnings = [];
  const contradictions = [];
  const missingEvidence = [];

  if (!artifactId) { unknown.push("artifactId unavailable"); limitations.push("Artifact identifier is unavailable; no replacement was generated."); addFinding(findings, assessment, "IDENTIFIER_MISSING", "medium", "Artifact identifier is missing.", "No artifactId or ingestion id was supplied.", 1); }
  if (!sourceId) { unknown.push("sourceId unavailable"); limitations.push("Source identifier is unavailable; no replacement was generated."); addFinding(findings, assessment, "IDENTIFIER_MISSING", "medium", "Source identifier is missing.", "No sourceId or evidenceId was supplied.", 1); }

  const hash = assessHash(artifact);
  if (hash.status === "matched") { positive.push("Computed hash matches expected hash"); addFinding(findings, assessment, "HASH_MATCH", "info", "Computed and expected hashes match.", "An explicit value comparison was performed.", 1); }
  else if (hash.status === "mismatched") { negative.push("Computed hash differs from expected hash"); contradictions.push({ type: "HASH_MISMATCH", artifactIds: stableUnique([artifactId]), description: "Computed hash conflicts with the stored expected hash." }); addFinding(findings, assessment, "HASH_MISMATCH", "high", "Computed and expected hashes differ.", "An explicit value comparison was performed.", 1); }
  else if (hash.status === "present_unverified") { unknown.push("Hash verification not performed"); addFinding(findings, assessment, "HASH_NOT_VERIFIED", "low", "A hash is present but was not verified.", "Both expected and computed values were not available.", 1, "unverified"); }
  else unknown.push("No hash available");

  const declaredMime = artifact.mimeType || null;
  const detectedMime = artifact.detectedMimeType || artifact.signatureMimeType || artifact.scanResults?.detectedMimeType || null;
  if (declaredMime && detectedMime && declaredMime !== detectedMime) {
    negative.push("Declared MIME type conflicts with detected signature");
    contradictions.push({ type: "MIME_SIGNATURE_MISMATCH", artifactIds: stableUnique([artifactId]), description: `${declaredMime} conflicts with ${detectedMime}.` });
    addFinding(findings, assessment, "MIME_SIGNATURE_MISMATCH", "high", "Declared MIME type conflicts with detected file signature.", `${declaredMime} != ${detectedMime}`, 1);
  }

  const timestamps = timestampAssessment(artifact);
  timestamps.issues.forEach((issue) => timestamps.status === "plausible" ? positive.push(issue) : negative.push(issue));
  if (["conflicting", "invalid"].includes(timestamps.status)) addFinding(findings, assessment, "TIMESTAMP_CONFLICT", "medium", timestamps.issues[0], "Direct comparison of supplied timestamp fields.", timestamps.confidence);
  if (timestamps.status === "ambiguous") addFinding(findings, assessment, "TIMESTAMP_AMBIGUOUS", "low", timestamps.issues[0], "Timestamp lacks explicit timezone data.", timestamps.confidence);

  const extraction = extractionAssessment(artifact);
  if (["partial", "degraded", "failed"].includes(extraction.status)) negative.push(...extraction.issues);
  else if (extraction.status === "usable") positive.push("Extracted content is usable");
  else unknown.push(...extraction.issues);
  if (extraction.status === "partial") addFinding(findings, assessment, "PARTIAL_EXTRACTION", "medium", "Content extraction is partial.", extraction.issues.join("; "), extraction.confidence);
  if (extraction.status === "failed") addFinding(findings, assessment, artifact.supported === false || String(artifact.parserStatus).toLowerCase() === "unsupported" ? "UNSUPPORTED_FORMAT" : "PARSER_FAILURE", "medium", extraction.issues[0], "Parser status only; source corruption was not inferred.", extraction.confidence);

  const unsupported = artifact.supported === false || String(artifact.parserStatus || "").toLowerCase() === "unsupported";
  let integrityStatus = "unverified";
  if (unsupported) integrityStatus = "unsupported";
  else if (hash.status === "mismatched" || contradictions.length) integrityStatus = "inconsistent";
  else if (artifact.corrupt === true || artifact.corruptionDetected === true) integrityStatus = "corrupt";
  else if (["partial", "degraded", "failed"].includes(extraction.status)) integrityStatus = "degraded";
  else if (hash.status === "matched") integrityStatus = "verified";
  else if (extraction.status === "usable") integrityStatus = "intact";
  if (!INTEGRITY_STATES.has(integrityStatus)) integrityStatus = "unverified";

  const duplicates = [];
  for (const other of allArtifacts) {
    if (other === artifact) continue;
    const otherId = explicitId(other, ["artifactId", "id"]);
    if (!otherId || otherId === artifactId) continue;
    const otherHash = assessHash(other);
    if (hash.expected && otherHash.expected && String(hash.expected).toLowerCase() === String(otherHash.expected).toLowerCase()) {
      duplicates.push({ artifactId: otherId, relationship: "exact_duplicate", basis: "matching checksum" });
    } else {
      const size = artifact.byteSize ?? artifact.sizeBytes ?? artifact.size;
      const otherSize = other.byteSize ?? other.sizeBytes ?? other.size;
      const name = artifact.originalName || artifact.originalFileName || artifact.fileName;
      const otherName = other.originalName || other.originalFileName || other.fileName;
      if (size != null && size === otherSize && name && name === otherName) duplicates.push({ artifactId: otherId, relationship: "probable_duplicate", basis: "matching byte size and original name" });
    }
  }
  duplicates.sort((a, b) => `${a.relationship}:${a.artifactId}`.localeCompare(`${b.relationship}:${b.artifactId}`));
  for (const duplicate of duplicates) addFinding(findings, assessment, duplicate.relationship === "exact_duplicate" ? "EXACT_DUPLICATE" : "PROBABLE_DUPLICATE", "medium", `Artifact is an ${duplicate.relationship.replace("_", " ")} of ${duplicate.artifactId}.`, duplicate.basis, duplicate.relationship === "exact_duplicate" ? 1 : 0.7, duplicate.relationship === "exact_duplicate" ? "confirmed" : "probable", [duplicate.artifactId]);

  for (const gap of sequenceGaps(artifact)) { missingEvidence.push({ type: "SEQUENCE_GAP", description: gap }); addFinding(findings, assessment, "SEQUENCE_GAP", "medium", gap, "Numeric identifiers supplied with the artifact.", 1); }

  let score = 0.65 + positive.length * 0.08 - negative.length * 0.1 - unknown.length * 0.04;
  if (hash.status === "matched") score += 0.12;
  if (hash.status === "mismatched") score -= 0.25;
  const confidence = bounded(score);
  if (!positive.length) unknown.push("No positive verification signal was available");

  Object.assign(assessment, {
    integrityStatus,
    confidence,
    confidenceFactors: { positive: stableUnique(positive), negative: stableUnique(negative), unknown: stableUnique(unknown) },
    provenance: provenanceAssessment(artifact, assessment.classification),
    timestamps: { ...timestamps, issues: stableUnique(timestamps.issues) },
    extraction: { ...extraction, issues: stableUnique(extraction.issues) },
    hash,
    duplicates,
    contradictions: contradictions.sort((a, b) => a.type.localeCompare(b.type)),
    missingEvidence: missingEvidence.sort((a, b) => a.description.localeCompare(b.description)),
    warnings: stableUnique(warnings),
    limitations: stableUnique(limitations),
    recommendedChecks: stableUnique([
      hash.status === "present_unverified" ? "Compute the artifact hash and compare it with the stored value." : null,
      !sourceId ? "Locate the source record that supplied this artifact." : null,
      timestamps.status === "ambiguous" ? "Confirm the timestamp timezone from source-native metadata." : null
    ]),
    findings: findings.sort((a, b) => `${a.type}:${a.artifactId || ""}:${a.description}`.localeCompare(`${b.type}:${b.artifactId || ""}:${b.description}`))
  });
  return cleanFirestoreValue(assessment);
}

function assessArtifacts(artifacts) {
  const list = Array.isArray(artifacts) ? artifacts : [];
  return list.map((artifact) => assessArtifact(artifact, list))
    .sort((a, b) => `${a.sourceId || ""}:${a.artifactId || ""}`.localeCompare(`${b.sourceId || ""}:${b.artifactId || ""}`));
}

function parseSmithResponse(raw) {
  if (!raw || typeof raw !== "string") return { finding: null, decision: null };
  let cleaned = raw.trim();
  const fenced = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (fenced) cleaned = fenced[1].trim();
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start < 0 || end <= start) return { finding: null, decision: null };
  try {
    const parsed = JSON.parse(cleaned.slice(start, end + 1));
    return { finding: parsed.finding || null, decision: parsed.decision || null };
  } catch { return { finding: null, decision: null }; }
}

class TelemetryBuffer {
  constructor(investigationId, taskId) { this.investigationId = investigationId; this.taskId = taskId; this.entries = []; }
  emit(code, detail) { const entry = { code, detail: detail || null, ts: new Date().toISOString() }; this.entries.push(entry); logger.info(detail ? `[SMITH] ${code} ${detail}` : `[SMITH] ${code}`); }
  async flush() {
    if (!this.entries.length) return;
    const db = getFirestore(); const batch = db.batch();
    for (const entry of this.entries) {
      const ref = db.collection("investigations").doc(this.investigationId).collection("telemetry").doc();
      batch.set(ref, { agent: WORKER_ID, taskId: this.taskId, code: entry.code, detail: entry.detail, ts: Timestamp.fromDate(new Date(entry.ts)), createdAt: FieldValue.serverTimestamp() });
    }
    await batch.commit();
    const { mirrorTelemetry } = require("./telemetryMirror");
    await Promise.all(this.entries.map((entry) => mirrorTelemetry(this.investigationId, { agent: WORKER_ID, taskId: this.taskId, ...entry })));
  }
}

async function loadEvidence(investigationId, evidenceId) {
  const doc = await getFirestore().collection("investigations").doc(investigationId).collection("evidence").doc(evidenceId).get();
  return doc.exists ? { evidenceId: doc.id, ...doc.data() } : null;
}

async function writeFinding(investigationId, taskId, assessments, evidenceIds) {
  const ref = getFirestore().collection("investigations").doc(investigationId).collection("findings").doc(`smith_${taskId}`);
  const traceableFindings = assessments.flatMap((a) => a.findings);
  const doc = cleanFirestoreValue({ findingId: ref.id, agent: WORKER_ID, taskId, type: "integrity", confidence: assessments.length ? bounded(assessments.reduce((n, a) => n + a.confidence, 0) / assessments.length) : 0, evidenceIds: stableUnique(evidenceIds || []), sourceIds: stableUnique(assessments.map((a) => a.sourceId)), artifactIds: stableUnique(assessments.map((a) => a.artifactId)), summary: `${assessments.length} artifact integrity assessment${assessments.length === 1 ? "" : "s"} completed deterministically.`, flags: stableUnique(traceableFindings.map((f) => f.type)), assessments, findings: traceableFindings, createdAt: FieldValue.serverTimestamp() });
  await ref.set(doc, { merge: true }); return doc;
}

async function writeDecision(investigationId, taskId, assessments, evidenceIds) {
  const { recordAgentDecision } = require("./agentDecisions");
  const severe = assessments.some((a) => ["corrupt", "inconsistent"].includes(a.integrityStatus));
  const flagged = assessments.some((a) => !["verified", "intact"].includes(a.integrityStatus));
  const confidence = assessments.length ? bounded(assessments.reduce((n, a) => n + a.confidence, 0) / assessments.length) : 0;
  const decision = severe ? "REJECT_EVIDENCE" : flagged ? "FLAG_EVIDENCE" : "ACCEPT_EVIDENCE";
  const verifiedCount = assessments.filter((a) => a.integrityStatus === "verified" || a.integrityStatus === "intact").length;
  const flaggedCount = assessments.filter((a) => a.integrityStatus === "degraded" || a.integrityStatus === "inconsistent" || a.integrityStatus === "corrupt").length;
  const unsupportedCount = assessments.filter((a) => a.integrityStatus === "unsupported").length;

  return recordAgentDecision({
    db: getFirestore(),
    investigationId,
    docId: `smith_${taskId}`,
    input: {
      agent: WORKER_ID,
      taskId,
      decision,
      action: decision === "REJECT_EVIDENCE" ? "Rejected evidence" : decision === "FLAG_EVIDENCE" ? "Flagged evidence" : "Accepted evidence",
      status: decision === "REJECT_EVIDENCE" ? "rejected" : decision === "FLAG_EVIDENCE" ? "flagged" : "accepted",
      confidence,
      evidenceIds: stableUnique(evidenceIds || []),
      reasonCodes: stableUnique(assessments.flatMap((a) => a.findings.map((f) => f.type))),
      summary: `${assessments.length} artifact integrity assessment${assessments.length === 1 ? "" : "s"} completed; ${flaggedCount} flagged.`,
      metadata: {
        totalAssessed: assessments.length,
        verifiedCount,
        flaggedCount,
        unsupportedCount
      }
    }
  });
}

async function processTask(investigationId, taskId) {
  const tel = new TelemetryBuffer(investigationId, taskId); tel.emit("TASK_RECEIVED");
  let task;
  try { task = await claimTask(investigationId, taskId, WORKER_ID); }
  catch (err) { tel.emit("TASK_FAILED", err.message); await tel.flush(); return { status: "failed", telemetry: tel.entries, error: err.message }; }
  await updateTaskStatus(investigationId, taskId, "running"); tel.emit("TASK_STARTED", `type=${task.type} evidenceCount=${(task.evidenceIds || []).length}`);
  const evidenceDocs = [];
  for (const evidenceId of task.evidenceIds || []) { tel.emit("LOADING_EVIDENCE", evidenceId); const doc = await loadEvidence(investigationId, evidenceId); if (doc) evidenceDocs.push(doc); else tel.emit("INVALID_EVIDENCE", evidenceId); }
  if (!evidenceDocs.length) { tel.emit("TASK_FAILED", "no valid evidence found"); await updateTaskStatus(investigationId, taskId, "failed", { errorLog: "No valid evidence found." }); await tel.flush(); return { status: "failed", telemetry: tel.entries, error: "No valid evidence found" }; }
  tel.emit("DETERMINISTIC_ASSESSMENT_STARTED", `${evidenceDocs.length} artifacts`);
  const assessments = assessArtifacts(evidenceDocs);

  for (const a of assessments) {
    const id = a.artifactId || a.evidenceId || "unknown";
    const pCount = (a.confidenceFactors?.positive || []).length;
    const nCount = (a.confidenceFactors?.negative || []).length;
    tel.emit("ARTIFACT_ASSESSED", `${id}: ${a.integrityStatus} confidence=${a.confidence} +${pCount}/-${nCount}`);
  }

  const verifiedCount = assessments.filter((a) => a.integrityStatus === "verified" || a.integrityStatus === "intact").length;
  const flaggedCount = assessments.filter((a) => a.integrityStatus === "degraded" || a.integrityStatus === "inconsistent" || a.integrityStatus === "corrupt").length;
  const unsupportedCount = assessments.filter((a) => a.integrityStatus === "unsupported").length;
  tel.emit("AGGREGATE_SUMMARY", `${assessments.length} total, ${verifiedCount} verified, ${flaggedCount} flagged, ${unsupportedCount} unsupported`);

  tel.emit("DETERMINISTIC_ASSESSMENT_COMPLETE", `${assessments.length} artifacts`);
  const findingDoc = await writeFinding(investigationId, taskId, assessments, task.evidenceIds);
  tel.emit("WRITING_FINDING", `confidence=${findingDoc.confidence} findings=${findingDoc.findings.length}`);
  const decisionDoc = await writeDecision(investigationId, taskId, assessments, task.evidenceIds);
  tel.emit("WRITING_DECISION", `${decisionDoc.decision} confidence=${decisionDoc.confidence}`);
  await tel.flush();
  tel.emit("TASK_COMPLETE", `finding=${findingDoc.findingId} decision=${decisionDoc.decisionId}`);
  await updateTaskStatus(investigationId, taskId, "complete", {
    findingId: findingDoc?.findingId || null,
    decisionId: decisionDoc?.decisionId || null
  });
  return { status: "complete", findingId: findingDoc.findingId, decisionId: decisionDoc.decisionId, assessments, telemetry: tel.entries };
}

async function processNextPendingTask(investigationId) {
  const { getNextPendingTask } = require("./taskManager");
  const task = await getNextPendingTask(investigationId, WORKER_ID, "integrity_scan");
  return task ? processTask(investigationId, task.taskId) : null;
}

module.exports = { processTask, processNextPendingTask, parseSmithResponse, assessArtifact, assessArtifacts, cleanFirestoreValue, writeFinding, writeDecision, WORKER_ID, SMITH_SYSTEM_PROMPT, TelemetryBuffer, TELEMETRY_SOURCE, DEFAULT_CAPABILITY };
