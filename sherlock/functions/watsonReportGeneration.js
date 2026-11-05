const { FieldValue } = require("firebase-admin/firestore");
const { watsonReportRef } = require("./watsonReportPayments");

const TYPE = "watson_report_generation";
const GENERATION_SCHEMA_VERSION = 1;

const STATUS_REQUESTED = "requested";
const STATUS_QUEUED = "queued";
const STATUS_GENERATING = "generating";
const STATUS_WRITING_EXPORT = "writing_export";
const STATUS_COMPLETE = "complete";
const STATUS_FAILED = "failed";
const ACTIVE_STATUSES = new Set([STATUS_REQUESTED, STATUS_QUEUED, STATUS_GENERATING, STATUS_WRITING_EXPORT]);
const TERMINAL_STATUSES = new Set([STATUS_COMPLETE, STATUS_FAILED]);

const REPORT_TYPE = "watson_premium_report";
const EXPORT_TYPE = "watson_report";
const REPORT_SCHEMA_VERSION = 1;
const EXPORT_SCHEMA_VERSION = 1;

const FAILURE_ENTITLEMENT_REQUIRED = "WATSON_ENTITLEMENT_REQUIRED";
const FAILURE_NO_EVIDENCE = "NO_INDEXED_EVIDENCE";
const FAILURE_MODEL_NOT_CONFIGURED = "WATSON_MODEL_NOT_CONFIGURED";
const FAILURE_MODEL_FAILED = "WATSON_MODEL_FAILED";
const FAILURE_WRITE_FAILED = "WATSON_REPORT_WRITE_FAILED";

const LEASE_MS = 120000;

// Per-run identity: every WATSON run has its own immutable generationId.
// generationId == reportId == exportId (one-to-one immutable run identity).
function generationRef(db, uid, generationId) {
  return db.collection("users").doc(uid).collection("watsonReportGenerations").doc(generationId);
}

function reportRef(db, uid, caseId, generationId) {
  return db.collection("users").doc(uid).collection("watsonReports").doc(caseId).collection("reports").doc(generationId);
}

function exportRef(db, uid, generationId) {
  return db.collection("users").doc(uid).collection("watsonExports").doc(generationId);
}

// Legacy singleton paths (pre-append-only era). Read-only for compatibility:
// the existing completed report/generation/export are never rewritten or deleted.
function legacyGenerationRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("watsonReportGenerations").doc(caseId);
}

function legacyReportRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("watsonReports").doc(caseId).collection("reports").doc("current");
}

function legacyExportRef(db, uid, caseId) {
  return db.collection("users").doc(uid).collection("watsonExports").doc(caseId);
}

function safeStatus(data) {
  return data?.status || "none";
}

function isActiveGeneration(data) {
  return ACTIVE_STATUSES.has(safeStatus(data));
}

async function generationStatus({ db, uid, caseId }) {
  // Backward-compatible legacy status read (callable, pre-append-only path).
  const snapshot = await legacyGenerationRef(db, uid, caseId).get();
  const data = snapshot.exists ? snapshot.data() : null;
  return {
    type: TYPE,
    caseId,
    status: safeStatus(data),
    generating: ACTIVE_STATUSES.has(safeStatus(data)),
    complete: safeStatus(data) === STATUS_COMPLETE,
    failed: safeStatus(data) === STATUS_FAILED,
    userId: data?.userId || null,
    projectId: data?.projectId || null,
    source: data?.source || null,
    requestedAt: data?.requestedAt || null
  };
}

async function createGenerationRequest({ db, uid, projectId, caseId, now = FieldValue.serverTimestamp() }) {
  if (!uid || !projectId || !caseId) {
    throw Object.assign(new Error("A valid case is required."), { code: "INVALID_CASE" });
  }
  const entitlementRef = watsonReportRef(db, uid, caseId);
  return db.runTransaction(async (transaction) => {
    const entitlementSnapshot = await transaction.get(entitlementRef);
    const entitlement = entitlementSnapshot.exists ? entitlementSnapshot.data() : null;
    if (!entitlementSnapshot.exists || entitlement?.status !== "paid") {
      throw Object.assign(new Error("A paid WATSON entitlement is required to generate a report."), { code: "ENTITLEMENT_REQUIRED" });
    }

    // Active-run guard: if the latest run is still active, a duplicate submission
    // resolves to the SAME run (idempotent — no new charge, no duplicate worker).
    const latestGenerationId = entitlement.latestGenerationId || null;
    if (latestGenerationId) {
      const latestSnapshot = await transaction.get(generationRef(db, uid, latestGenerationId));
      const latest = latestSnapshot.exists ? latestSnapshot.data() : null;
      if (latest && ACTIVE_STATUSES.has(latest.status)) {
        return { existing: true, status: latest.status, generationId: latestGenerationId, record: latest };
      }
    }

    // Legacy fallback: a case whose only record predates per-run identity.
    // An active legacy run is still the same run; a completed/failed legacy run
    // must NOT block a deliberate new run.
    if (!latestGenerationId) {
      const legacySnapshot = await transaction.get(legacyGenerationRef(db, uid, caseId));
      const legacy = legacySnapshot.exists ? legacySnapshot.data() : null;
      if (legacy && ACTIVE_STATUSES.has(legacy.status)) {
        return { existing: true, status: legacy.status, generationId: caseId, record: legacy };
      }
    }

    // Intentional new run: fresh immutable generationId, never reused.
    const ref = db.collection("users").doc(uid).collection("watsonReportGenerations").doc();
    const generationId = ref.id;
    const record = {
      type: TYPE,
      generationId,
      status: STATUS_REQUESTED,
      userId: uid,
      projectId,
      caseId,
      entitlementPath: entitlementRef.path,
      source: "frontend",
      requestedAt: now,
      createdAt: now,
      updatedAt: now,
      schemaVersion: GENERATION_SCHEMA_VERSION
    };
    transaction.set(ref, record);
    // Mutable pointer to the newest run; report docs themselves are immutable.
    transaction.update(entitlementRef, {
      latestGenerationId: generationId,
      latestUpdatedAt: now
    });
    return { existing: false, status: STATUS_REQUESTED, generationId, record };
  });
}

function timestampMillis(value) {
  if (!value) return 0;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.getTime === "function") return value.getTime();
  return Number(value) || 0;
}

async function markQueued({ db, uid, generationId }) {
  const ref = generationRef(db, uid, generationId);
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const data = snapshot.exists ? snapshot.data() : null;
    if (!data || data.status !== STATUS_REQUESTED) {
      return { queued: false, reason: data?.status || "missing" };
    }
    transaction.update(ref, {
      status: STATUS_QUEUED,
      queuedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    });
    return { queued: true };
  });
}

async function markWritingExport({ db, uid, generationId }) {
  const ref = generationRef(db, uid, generationId);
  await ref.update({
    status: STATUS_WRITING_EXPORT,
    updatedAt: FieldValue.serverTimestamp()
  });
  return { writingExport: true };
}

async function claimGeneration({ db, uid, generationId, owner, leaseExpiresAt = FieldValue.serverTimestamp() }) {
  const ref = generationRef(db, uid, generationId);
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(ref);
    const data = snapshot.exists ? snapshot.data() : null;
    if (!snapshot.exists) return { claimed: false, reason: "missing" };
    if (data.status === STATUS_GENERATING) {
      const leaseExpired = timestampMillis(data.leaseExpiresAt) > 0
        ? !(timestampMillis(data.leaseExpiresAt) > Date.now())
        : true;
      if (!leaseExpired) return { claimed: false, reason: "in_progress" };
    }
    if (data.status !== STATUS_REQUESTED && data.status !== STATUS_QUEUED && data.status !== STATUS_GENERATING) {
      return { claimed: false, reason: data.status || "not_requested" };
    }
    const firstClaim = !data.startedAt;
    transaction.update(ref, {
      status: STATUS_GENERATING,
      leaseOwner: owner,
      leaseExpiresAt,
      attemptCount: (Number(data.attemptCount || 0) + 1),
      lastAttemptAt: FieldValue.serverTimestamp(),
      ...(firstClaim ? { startedAt: FieldValue.serverTimestamp() } : {}),
      updatedAt: FieldValue.serverTimestamp()
    });
    return { claimed: true };
  });
}

function projectBase(db, uid, projectId) {
  return db.collection("users").doc(uid).collection("projects").doc(projectId);
}

async function assembleEvidence({ db, uid, projectId, caseId }) {
  const project = projectBase(db, uid, projectId);

  const [artifactSnap, sourceSnap, timelineSnap, recoverySnap] = await Promise.all([
    project.collection("artifacts").limit(50).get(),
    project.collection("sources").limit(20).get(),
    project.collection("timelineEvents").limit(100).get(),
    project.collection("recoveryArtifacts").limit(50).get()
  ]);

  const artifactDocs = artifactSnap.docs || [];
  const sourceDocs = sourceSnap.docs || [];
  const timelineDocs = timelineSnap.docs || [];
  const recoveryDocs = recoverySnap.docs || [];

  const sourceIds = sourceDocs.map((doc) => doc.id).filter(Boolean);
  const artifactIds = artifactDocs.map((doc) => doc.id).filter(Boolean);
  const timelineEventIds = timelineDocs.map((doc) => doc.id).filter(Boolean);
  const recoveryIds = recoveryDocs.map((doc) => doc.id).filter(Boolean);

  const artifactSummaries = artifactDocs.map((doc) => {
    const a = doc.data() || {};
    return {
      artifactId: doc.id,
      fileName: a.fileName || a.name || a.sourceFileName || null,
      sourceId: a.sourceId || null,
      evidenceClass: a.evidenceClass || a.classification || null,
      provider: a.provider || null,
      byteSize: a.byteSize ?? a.sizeBytes ?? a.size ?? null,
      contentPreview: typeof a.extractedContent === "string" ? a.extractedContent.slice(0, 500) : (a.contentPreview || a.preview || null)
    };
  }).slice(0, 20);

  const sourceSummaries = sourceDocs.map((doc) => {
    const s = doc.data() || {};
    return {
      sourceId: doc.id,
      fileName: s.fileName || s.name || null,
      conversationId: s.conversationId || null,
      messageCount: s.messageCount ?? null,
      sourcePath: s.sourcePath || s.path || null
    };
  }).slice(0, 10);

  const timelineSummaries = timelineDocs.map((doc) => {
    const t = doc.data() || {};
    return {
      timelineEventId: doc.id,
      timestamp: t.timestamp || t.time || t.eventTime || null,
      label: t.label || t.title || t.event || null,
      sourceId: t.sourceId || null
    };
  }).slice(0, 60);

  const recoveryCount = recoveryIds.length;

  return {
    caseId,
    projectId,
    evidenceCounts: {
      artifacts: artifactDocs.length,
      sources: sourceDocs.length,
      timelineEvents: timelineDocs.length,
      recoveryArtifacts: recoveryDocs.length
    },
    sourceIds,
    artifactIds,
    timelineEventIds,
    recoveryIds,
    artifactSummaries,
    sourceSummaries,
    timelineSummaries,
    recoveryCount
  };
}

function hasIndexedEvidence(evidence) {
  if (!evidence || !evidence.evidenceCounts) return false;
  return (
    (evidence.evidenceCounts.artifacts || 0) > 0 ||
    (evidence.evidenceCounts.timelineEvents || 0) > 0 ||
    (evidence.evidenceCounts.sources || 0) > 0 ||
    (evidence.evidenceCounts.recoveryArtifacts || 0) > 0
  );
}

function buildWatsonPrompt({ caseId, projectId, evidence }) {
  const counts = evidence.evidenceCounts;
  const artifactLines = evidence.artifactSummaries.map((a) =>
    `- artifact ${a.artifactId}: file=${a.fileName || "unknown"} class=${a.evidenceClass || "unclassified"} provider=${a.provider || "unknown"} preview="${a.contentPreview || ""}"`
  ).join("\n");
  const sourceLines = evidence.sourceSummaries.map((s) =>
    `- source ${s.sourceId}: file=${s.fileName || "unknown"} conversation=${s.conversationId || "n/a"} messages=${s.messageCount ?? "n/a"}`
  ).join("\n");
  const timelineLines = evidence.timelineSummaries.map((t) =>
    `- event ${t.timelineEventId}: at=${t.timestamp || "unknown"} label=${t.label || "unknown"} source=${t.sourceId || "n/a"}`
  ).join("\n");

  return [
    `You are assembling the WATSON Premium Report for SHERLOCK.`,
    `You must stay grounded in the indexed evidence below. Do not invent facts, findings, or conclusions that the evidence does not support.`,
    `Case: ${caseId}`,
    `Project: ${projectId}`,
    `Evidence counts: artifacts=${counts.artifacts}, sources=${counts.sources}, timelineEvents=${counts.timelineEvents}, recoveryArtifacts=${counts.recoveryArtifacts}.`,
    ``,
    `Artifacts:`,
    artifactLines || "- none",
    ``,
    `Sources:`,
    sourceLines || "- none",
    ``,
    `Timeline:`,
    timelineLines || "- none",
    ``,
    `Produce a structured markdown report with these sections:`,
    `## WATSON Premium Report`,
    `## Case`,
    `## Generation status`,
    `## Evidence reviewed`,
    `## Recovery summary`,
    `## Timeline summary`,
    `## Key observations`,
    `## Evidence-supported findings`,
    `## Limitations`,
    `## Next review steps`,
    ``,
    `Rules:`,
    `- Use phrasing like "The indexed evidence shows...", "The recovered artifacts include...", "The available timeline indicates...".`,
    `- If evidence does not support a claim, do not make the claim.`,
    `- Do not claim WATSON "determined" or "proved" anything.`,
    `- Do not fabricate conclusions or user actions.`,
    `- If evidence is insufficient for a section, state that no supported conclusion can be made from the indexed evidence alone.`
  ].join("\n");
}

function buildReportSections(modelText) {
  const sectionHeadings = [
    "WATSON Premium Report",
    "Case",
    "Generation status",
    "Evidence reviewed",
    "Recovery summary",
    "Timeline summary",
    "Key observations",
    "Evidence-supported findings",
    "Limitations",
    "Next review steps"
  ];
  const sections = [];
  let current = null;
  for (const line of String(modelText || "").split("\n")) {
    const trimmed = line.trim().replace(/^#{1,6}\s+/, "");
    const heading = sectionHeadings.find((h) => trimmed.toLowerCase().startsWith(h.toLowerCase()));
    if (heading) {
      current = { heading, content: [] };
      sections.push(current);
    } else if (current) {
      current.content.push(line);
    }
  }
  return sections.map((s) => ({
    heading: s.heading,
    body: s.content.join("\n").trim()
  }));
}

async function failGeneration({ db, uid, generationId, code, message }) {
  const ref = generationRef(db, uid, generationId);
  await ref.update({
    status: STATUS_FAILED,
    failureCode: code,
    failureMessage: String(message || "").slice(0, 500),
    failedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  });
  return { failed: true, code };
}

async function completeGeneration({ db, uid, projectId, caseId, generationId, evidence, report, generationRecord }) {
  const reportDocRef = reportRef(db, uid, caseId, generationId);
  const exportDocRef = exportRef(db, uid, generationId);
  const generationDocRef = generationRef(db, uid, generationId);
  const entitlementRef = watsonReportRef(db, uid, caseId);
  const reportPath = reportDocRef.path;
  const completedAt = FieldValue.serverTimestamp();

  await db.runTransaction(async (transaction) => {
    const reportSnapshot = await transaction.get(reportDocRef);
    transaction.set(reportDocRef, {
      type: REPORT_TYPE,
      status: STATUS_COMPLETE,
      userId: uid,
      projectId,
      caseId,
      generationId,
      generationPath: generationDocRef.path,
      title: "WATSON Premium Report",
      summary: report.summary || null,
      sections: report.sections || [],
      evidenceCounts: evidence.evidenceCounts,
      citations: evidence.artifactSummaries.map((a) => ({ artifactId: a.artifactId, fileName: a.fileName })),
      sourceIds: evidence.sourceIds,
      artifactIds: evidence.artifactIds,
      timelineEventIds: evidence.timelineEventIds,
      generationInputSummary: {
        artifactSummaries: evidence.artifactSummaries,
        sourceSummaries: evidence.sourceSummaries,
        timelineSummaries: evidence.timelineSummaries
      },
      createdAt: reportSnapshot.exists ? reportSnapshot.data().createdAt : completedAt,
      updatedAt: completedAt,
      completedAt,
      schemaVersion: REPORT_SCHEMA_VERSION
    }, { merge: true });

    transaction.set(exportDocRef, {
      type: EXPORT_TYPE,
      status: "ready",
      label: "WATSON Premium Report",
      caseId,
      projectId,
      generationId,
      reportPath,
      reportStatus: STATUS_COMPLETE,
      downloadPackaging: "pending",
      createdAt: completedAt,
      updatedAt: completedAt,
      schemaVersion: EXPORT_SCHEMA_VERSION
    }, { merge: true });

    transaction.update(generationDocRef, {
      status: STATUS_COMPLETE,
      completedAt,
      reportPath,
      updatedAt: completedAt
    });

    // Latest pointer (index only) — never rewrites the immutable report doc.
    transaction.update(entitlementRef, {
      latestReportId: generationId,
      latestCompletedAt: completedAt
    });
  });

  return { reportPath, generationId };
}

async function processGenerationRequest({ db, uid, projectId, caseId, generationId }) {
  const now = Date.now();
  const leaseExpiresAt = new Date(now + LEASE_MS);
  // Stage 1: requested -> queued (worker accepted the request).
  await markQueued({ db, uid, generationId }).catch(() => {});
  const claim = await claimGeneration({ db, uid, generationId, owner: "watson-worker", leaseExpiresAt });
  if (!claim.claimed) return { skipped: true, reason: claim.reason };

  const entitlementRef = watsonReportRef(db, uid, caseId);
  const entitlementSnapshot = await entitlementRef.get();
  const entitlement = entitlementSnapshot.exists ? entitlementSnapshot.data() : null;
  if (!entitlementSnapshot.exists || entitlement?.status !== "paid") {
    await failGeneration({ db, uid, generationId, code: FAILURE_ENTITLEMENT_REQUIRED, message: "A paid WATSON entitlement is required." });
    return { failed: true, code: FAILURE_ENTITLEMENT_REQUIRED };
  }

  let evidence;
  try {
    evidence = await assembleEvidence({ db, uid, projectId, caseId });
  } catch (error) {
    await failGeneration({ db, uid, generationId, code: "EVIDENCE_READ_FAILED", message: error.message });
    return { failed: true, code: "EVIDENCE_READ_FAILED" };
  }

  if (!hasIndexedEvidence(evidence)) {
    await failGeneration({ db, uid, generationId, code: FAILURE_NO_EVIDENCE, message: "No indexed evidence was found for this case." });
    return { failed: true, code: FAILURE_NO_EVIDENCE };
  }

  const generationRecord = { caseId, projectId, uid, generationId };
  let reportText;
  try {
    const modelRouter = require("./modelRouter");
    const modelExecutor = require("./modelExecutor");
    const plan = modelRouter.resolve({
      capability: "balanced",
      purpose: "watson_report_generation",
      agent: "watson"
    });
    const prompt = buildWatsonPrompt({ caseId, projectId, evidence });
    reportText = await modelExecutor.generate(plan, prompt, {
      systemInstruction: "You are WATSON, the deep-reconstruction specialist in SHERLOCK. Produce the WATSON Premium Report grounded only in the provided indexed evidence."
    });
  } catch (error) {
    const code = error?.code || FAILURE_MODEL_FAILED;
    await failGeneration({ db, uid, generationId, code, message: error.message });
    return { failed: true, code };
  }

  if (!reportText || !String(reportText).trim()) {
    await failGeneration({ db, uid, generationId, code: FAILURE_MODEL_FAILED, message: "The model returned no report content." });
    return { failed: true, code: FAILURE_MODEL_FAILED };
  }

  const sections = buildReportSections(reportText);
  const summary = sections.find((s) => s.heading === "Recovery summary")?.body
    || sections.find((s) => s.heading === "Key observations")?.body
    || reportText.slice(0, 300);

  try {
    // Stage 3: generating -> writing_export before the export/report write.
    await markWritingExport({ db, uid, generationId }).catch(() => {});
    const result = await completeGeneration({
      db, uid, projectId, caseId, generationId, evidence, generationRecord,
      report: { summary, sections }
    });
    return { complete: true, reportPath: result.reportPath, generationId: result.generationId };
  } catch (error) {
    await failGeneration({ db, uid, generationId, code: FAILURE_WRITE_FAILED, message: error.message });
    return { failed: true, code: FAILURE_WRITE_FAILED };
  }
}

module.exports = {
  TYPE,
  GENERATION_SCHEMA_VERSION,
  STATUS_REQUESTED,
  STATUS_QUEUED,
  STATUS_GENERATING,
  STATUS_WRITING_EXPORT,
  STATUS_COMPLETE,
  STATUS_FAILED,
  ACTIVE_STATUSES,
  TERMINAL_STATUSES,
  REPORT_TYPE,
  EXPORT_TYPE,
  REPORT_SCHEMA_VERSION,
  EXPORT_SCHEMA_VERSION,
  FAILURE_ENTITLEMENT_REQUIRED,
  FAILURE_NO_EVIDENCE,
  FAILURE_MODEL_NOT_CONFIGURED,
  FAILURE_MODEL_FAILED,
  FAILURE_WRITE_FAILED,
  LEASE_MS,
  generationRef,
  reportRef,
  exportRef,
  legacyGenerationRef,
  legacyReportRef,
  legacyExportRef,
  safeStatus,
  isActiveGeneration,
  generationStatus,
  createGenerationRequest,
  markQueued,
  markWritingExport,
  claimGeneration,
  assembleEvidence,
  hasIndexedEvidence,
  buildWatsonPrompt,
  buildReportSections,
  failGeneration,
  completeGeneration,
  processGenerationRequest
};

