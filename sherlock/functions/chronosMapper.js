const { logger } = require("firebase-functions");
const { onDocumentWritten } = require("firebase-functions/v2/firestore");
const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const {
  readProjectArtifacts,
  selectArtifactFirstRecords,
  recordCompatibilityUsage
} = require("./artifactReader");
const { enqueueChronosSummaryJob } = require("./chronosSummaryGenerator");
const { resolveTextPayload } = require("./ingestion/artifactPayload");
const {
  buildNarrativeReconstruction,
  persistNarrativeReconstruction
} = require("./narrativeReconstruction");
const {
  CHRONOS_STATUSES,
  initializeChronos,
  transitionChronos,
  failChronos,
  classifyChronosError,
  recordLifecycleTelemetry
} = require("./chronosLifecycle");

const CANDIDATE_SESSION_GAP_MS = 45 * 60 * 1000;

function toMs(value) {
  if (!value) return null;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.seconds === "number") return (value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6);
  if (value instanceof Date) return value.getTime();
  if (typeof value === "number") return value;
  if (typeof value === "string") {
    const parsed = Date.parse(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

function pad(n) {
  return String(n).padStart(2, "0");
}

function getISOWeek(date) {
  const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
}

function getChronosTimestampInfo(data) {
  if (!data) return null;
  const rm = data.rawMetadata || {};

  const checks = (list) => {
    for (const { field, val } of list) {
      const ms = toMs(val);
      if (ms !== null) return { field, ms };
    }
    return null;
  };

  const l1 = checks([
    { field: "rawMetadata.createdAt", val: rm.createdAt },
    { field: "rawMetadata.modifiedAt", val: rm.modifiedAt },
    { field: "rawMetadata.lastModified", val: rm.lastModified },
    { field: "rawMetadata.dateCreated", val: rm.dateCreated },
    { field: "rawMetadata.dateModified", val: rm.dateModified },
    { field: "rawMetadata.exifDateTimeOriginal", val: rm.exifDateTimeOriginal },
    { field: "rawMetadata.messageTimestamp", val: rm.messageTimestamp },
    { field: "rawMetadata.sentAt", val: rm.sentAt },
    { field: "rawMetadata.capturedAt", val: rm.capturedAt },
    { field: "occurredAt", val: data.occurredAt },
    { field: "timestampMarker", val: data.timestampMarker },
  ]);
  if (l1) return { timestampMs: l1.ms, field: l1.field, level: 1 };

  const l2 = checks([
    { field: "rawMetadata.exportedAt", val: rm.exportedAt },
    { field: "rawMetadata.sourceCreatedAt", val: rm.sourceCreatedAt },
    { field: "rawMetadata.sourceModifiedAt", val: rm.sourceModifiedAt },
    { field: "createdAt", val: data.createdAt },
    { field: "updatedAt", val: data.updatedAt },
  ]);
  if (l2) return { timestampMs: l2.ms, field: l2.field, level: 2 };

  const l3 = checks([
    { field: "processedAt", val: data.processedAt },
    { field: "ingestedAt", val: data.ingestedAt },
    { field: "completedAt", val: data.completedAt },
  ]);
  if (l3) return { timestampMs: l3.ms, field: l3.field, level: 3 };

  return null;
}

function computeBucketId(date) {
  const y = date.getFullYear();
  const m = pad(date.getMonth() + 1);
  const isoWeek = getISOWeek(date);
  const weekLabel = `W${pad(isoWeek)}`;
  const day = pad(date.getDate());
  const hour = pad(date.getHours());
  return `${y}_${m}_${weekLabel}_${day}_${hour}`;
}

function getAuthorityMix(artifacts) {
  const mix = { l1: 0, l2: 0, l3: 0, missing: 0 };
  for (const a of artifacts) {
    const data = a.data || a;
    const info = getChronosTimestampInfo(data);
    if (info && info.level === 1) mix.l1++;
    else if (info && info.level === 2) mix.l2++;
    else if (info && info.level === 3) mix.l3++;
    else mix.missing++;
  }
  return mix;
}

function getTypeMix(artifacts) {
  const mix = { image: 0, pdf: 0, text: 0, json: 0, other: 0 };
  for (const a of artifacts) {
    const data = a.data || a;
    const mt = data.rawMetadata?.mimeType || data.mimeType || "";
    if (/image/i.test(mt)) mix.image++;
    else if (/pdf/i.test(mt)) mix.pdf++;
    else if (/text|markdown/i.test(mt)) mix.text++;
    else if (/json/i.test(mt)) mix.json++;
    else mix.other++;
  }
  return mix;
}

function computeQualityLabel(authorityMix) {
  const total = authorityMix.l1 + authorityMix.l2 + authorityMix.l3 + authorityMix.missing;
  if (total === 0) return "Weak chronology";
  const l1Pct = authorityMix.l1 / total;
  const l3Pct = authorityMix.l3 / total;
  const l1l2Pct = (authorityMix.l1 + authorityMix.l2) / total;
  if (l1Pct >= 0.6) return "Strong chronology";
  if (l3Pct >= 0.5) return "Ingestion-based";
  if (l1l2Pct >= 0.5) return "Mixed chronology";
  return "Weak chronology";
}

function getArtifactTimestamp(data) {
  const info = getChronosTimestampInfo(data);
  return info ? info.timestampMs : null;
}

function normalizeChronosArtifacts(records) {
  return records
    .map((record) => {
      const data = record.data || {};
      const ts = getArtifactTimestamp(data);
      return { id: record.id, data, ts };
    })
    .sort((a, b) => {
      if (a.ts === null) return 1;
      if (b.ts === null) return -1;
      return a.ts - b.ts;
    });
}

function selectChronosRecords(artifactRecords, legacyScanRecords) {
  return selectArtifactFirstRecords(artifactRecords, legacyScanRecords);
}

function buildCandidateClusters(artifacts) {
  const timestampedArtifacts = artifacts.filter((artifact) => artifact.ts !== null && artifact.ts > 0);
  const candidates = [];
  let current = [];
  for (const artifact of timestampedArtifacts) {
    if (current.length === 0) {
      current.push(artifact);
      continue;
    }
    const prev = current[current.length - 1];
    if (artifact.ts - prev.ts <= CANDIDATE_SESSION_GAP_MS) {
      current.push(artifact);
    } else {
      candidates.push(current);
      current = [artifact];
    }
  }
  if (current.length > 0) candidates.push(current);
  return candidates;
}

function artifactProvenance(artifact) {
  const data = artifact.data;
  return {
    artifactId: artifact.id,
    sourceId: data.sourceId || null,
    caseId: data.caseId || null,
    conversationIndex: data.conversationIndex ?? null,
    checksum: data.checksum || null,
    sourceMetadata: {
      sourceFileName: data.sourceFileName || null,
      sourceStoragePath: data.sourceStoragePath || null,
      provider: data.provider || null,
      conversationId: data.conversationId || null,
      title: data.title || null
    },
    startTime: new Date(artifact.ts).toISOString(),
    endTime: new Date(artifact.ts).toISOString()
  };
}

function aggregateArtifactTotals(artifacts, candidates) {
  const conversations = artifacts.filter((a) => a.data.type === "conversation").length;
  const totalMessages = artifacts.reduce((sum, a) => sum + (Number(a.data.messageCount) || 0), 0);
  const timestampedArtifacts = artifacts.filter((a) => a.ts !== null && a.ts > 0);
  return {
    totalArtifacts: artifacts.length,
    totalConversations: conversations,
    totalMessages,
    totalSessions: candidates.length,
    timeRange: timestampedArtifacts.length > 0 ? {
      earliest: new Date(timestampedArtifacts[0].ts).toISOString(),
      latest: new Date(timestampedArtifacts[timestampedArtifacts.length - 1].ts).toISOString()
    } : null
  };
}

async function runChronosBuild({ db = getFirestore(), userId, projectId, sourceId, sourceData, attempt = 1, jobId = null, validationFailure = null }) {
  const afterData = sourceData || {};
  const projectBase = db
    .collection("users").doc(userId)
    .collection("projects").doc(projectId);
  const sourceArtifacts = await readProjectArtifacts(projectBase, { sourceId });
  if (afterData.caseId !== projectId) {
    throw Object.assign(new Error("Source relationship validation failed."), { chronosCategory: "RELATIONSHIP_VALIDATION_FAILED" });
  }
  if (!sourceArtifacts.length) {
    throw Object.assign(new Error("No canonical artifacts are ready for Chronos."), { chronosCategory: "NO_CANONICAL_ARTIFACTS" });
  }
  const building = await transitionChronos({
    db,
    userId,
    projectId,
    sourceId,
    attempt,
    toStatus: CHRONOS_STATUSES.BUILDING,
    details: { chronosJobId: jobId }
  });
  if (!building.applied) return building;
  await recordLifecycleTelemetry(projectBase, "started");
  if (validationFailure === "TEMPORAL_WRITE_FAILED") {
    throw Object.assign(new Error("Controlled temporal write failure."), { chronosCategory: "TEMPORAL_WRITE_FAILED" });
  }

  const tsInfo = getChronosTimestampInfo(afterData);
  const level = tsInfo ? tsInfo.level : null;
  const timestampMs = tsInfo ? tsInfo.timestampMs : null;
  const sourceDate = timestampMs ? new Date(timestampMs) : new Date();
  const bucketId = computeBucketId(sourceDate);

  const bucketRef = projectBase.collection("chronology_buckets").doc(bucketId);
  await db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(bucketRef);
    const artifactIds = [...new Set([...(snapshot.data()?.artifactIds || []), sourceId])];
    transaction.set(bucketRef, {
      artifactIds,
      sourceCount: artifactIds.length,
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  });

  await projectBase
    .collection("sourceSignals").doc(sourceId)
    .set({
      sourceId,
      userId,
      projectId,
      caseId: projectId,
      level,
      timestampMs,
      bucketId,
      chronosInfo: tsInfo ? { field: tsInfo.field, level: tsInfo.level } : null,
      status: "building",
      chronosStatus: "building",
      chronosAttempt: attempt,
      chronosJobId: jobId,
      mappedAt: FieldValue.serverTimestamp()
    }, { merge: true });

  const scanSnap = await projectBase.collection("scanResults").get();
  const artifactRecords = await readProjectArtifacts(projectBase);
  const legacyRecords = scanSnap.docs.map((doc) => ({ id: doc.id, data: doc.data() }));
  const selectedRecords = selectChronosRecords(artifactRecords, legacyRecords);
  await recordCompatibilityUsage(projectBase, "chronos_mapper", selectedRecords);
  const artifacts = normalizeChronosArtifacts(selectedRecords.records);
  const candidates = buildCandidateClusters(artifacts);
  const artifactTotals = aggregateArtifactTotals(artifacts, candidates);
  const narrativeReconstruction = buildNarrativeReconstruction(selectedRecords.records);
  logger.info("CHRONOS_RECONSTRUCTION_STATS", {
    sourceId,
    artifactCount: artifacts.length,
    transcripts: narrativeReconstruction.transcripts.length,
    projects: narrativeReconstruction.projects.length,
    events: narrativeReconstruction.events.length,
    arcs: narrativeReconstruction.arcs.length,
    serializedBytes: Buffer.byteLength(JSON.stringify(narrativeReconstruction))
  });
  await persistNarrativeReconstruction({
    db,
    projectBase,
    reconstruction: narrativeReconstruction
  });

  const candidateCol = projectBase.collection("candidateSessions");

  for (const cluster of candidates) {
    const startTime = cluster[0].ts;
    const endTime = cluster[cluster.length - 1].ts;
    const duration = endTime - startTime;
    const artifactIds = cluster.map((a) => a.id);
    const authorityMix = getAuthorityMix(cluster);
    const typeMix = getTypeMix(cluster);
    const qualityLabel = computeQualityLabel(authorityMix);
    const sourceIds = Array.from(new Set(cluster.map((a) => a.data.sourceId).filter(Boolean)));
    const caseIds = Array.from(new Set(cluster.map((a) => a.data.caseId).filter(Boolean)));
    const provenance = cluster.map(artifactProvenance);
    const messageCount = cluster.reduce((sum, a) => sum + (Number(a.data.messageCount) || 0), 0);
    const conversationCount = cluster.filter((a) => a.data.type === "conversation").length;

    const sessionId = `cs_${startTime}`;
    await candidateCol.doc(sessionId).set({
      sessionId,
      startTime: new Date(startTime).toISOString(),
      endTime: new Date(endTime).toISOString(),
      duration,
      artifactIds,
      sourceIds,
      caseIds,
      artifactProvenance: provenance,
      authorityMix,
      typeMix,
      qualityLabel,
      artifactCount: cluster.length,
      conversationCount,
      messageCount,
      sourceCount: sourceIds.length,
      readPath: selectedRecords.readPath,
      status: "identified",
      createdAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  }

  await db.runTransaction(async (transaction) => {
    const allSessionsSnap = await transaction.get(
      projectBase.collection("candidateSessions")
    );
    const timelineSnap = await transaction.get(
      projectBase.collection("timelineEvents")
    );
    const bucketsSnap = await transaction.get(
      projectBase.collection("chronology_buckets")
    );

    let highSignalCount = 0;
    const authTotals = { l1: 0, l2: 0, l3: 0, missing: 0 };
    const allSessionArtifactIds = new Set();
    const allSessionSourceIds = new Set();

    for (const doc of allSessionsSnap.docs) {
      const d = doc.data();
      if (d.authorityMix) {
        authTotals.l1 += (d.authorityMix.l1 || 0);
        authTotals.l2 += (d.authorityMix.l2 || 0);
        authTotals.l3 += (d.authorityMix.l3 || 0);
        authTotals.missing += (d.authorityMix.missing || 0);
      }
      if (d.qualityLabel === "Strong chronology") highSignalCount++;
      for (const id of (d.artifactIds || [])) allSessionArtifactIds.add(id);
      for (const sid of (d.sourceIds || [])) allSessionSourceIds.add(sid);
    }

    const timelineCount = timelineSnap.size;
    const unresolvedCount = artifacts.length - allSessionArtifactIds.size;

    const dayBuckets = {};
    for (const doc of bucketsSnap.docs) {
      const parts = doc.id.split("_");
      if (parts.length >= 4) {
        const dayKey = `${parts[0]}-${parts[1]}-${parts[3]}`;
        dayBuckets[dayKey] = (dayBuckets[dayKey] || 0) + 1;
      }
    }

    const activeWorkPeriods = Object.entries(dayBuckets)
      .filter(([, c]) => c >= 3)
      .sort(([, a], [, b]) => b - a)
      .slice(0, 10)
      .map(([day]) => day);

    const artifactTotal = artifacts.length;
    const confidence = artifactTotal > 0
      ? Math.min(100, Math.round(((authTotals.l1 + authTotals.l2) / artifactTotal) * 100))
      : 0;

    const briefRef = projectBase.collection("state").doc("recoveryBrief");

    transaction.set(briefRef, {
      totalSessions: artifactTotals.totalSessions,
      totalTimelineEvents: timelineCount,
      totalArtifacts: artifactTotals.totalArtifacts,
      totalConversations: artifactTotals.totalConversations,
      totalMessages: artifactTotals.totalMessages,
      totalTranscripts: narrativeReconstruction.transcripts.length,
      totalIdentifiedProjects: narrativeReconstruction.projects.length,
      totalNarrativeEvents: narrativeReconstruction.events.length,
      totalProjectArcs: narrativeReconstruction.arcs.length,
      timeRange: artifactTotals.timeRange,
      totalSourceCount: allSessionSourceIds.size,
      highSignalSessions: highSignalCount,
      unresolvedFragments: unresolvedCount,
      confidenceScore: confidence,
      authorityTotals: authTotals,
      activeWorkPeriods,
      latestSourceId: sourceId,
      readPath: selectedRecords.readPath,
      latestMappedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
  });

  logger.info("Chronos reconstruction complete", {
    sourceId,
    userId,
    projectId,
    level,
    bucketId,
    totalSessions: candidates.length,
    totalArtifacts: artifacts.length,
    totalConversations: artifactTotals.totalConversations,
    totalMessages: artifactTotals.totalMessages,
    totalIdentifiedProjects: narrativeReconstruction.projects.length,
    totalNarrativeEvents: narrativeReconstruction.events.length,
    readPath: selectedRecords.readPath
  });

  // Chronos decision: timeline reconstruction completed (project scope).
  try {
    const { recordAgentDecision } = require("./agentDecisions");
    await recordAgentDecision({
      db,
      userId,
      projectId,
      input: {
        agent: "chronos",
        taskId: null,
        decision: "TIMELINE_RECONSTRUCTION_COMPLETED",
        action: "Timeline reconstruction completed",
        status: "complete",
        confidence: null,
        evidenceIds: [],
        reasonCodes: [
          artifacts.length > 0 ? "ARTIFACTS_NORMALIZED" : "NO_ARTIFACTS",
          narrativeReconstruction.transcripts.length > 0 ? "TRANSCRIPTS_RECONSTRUCTED" : "NO_TRANSCRIPTS",
          narrativeReconstruction.events.length > 0 ? "NARRATIVE_EVENTS_RECONSTRUCTED" : "NO_NARRATIVE_EVENTS"
        ],
        summary: `${candidates.length} sessions and ${artifacts.length} artifacts reconstructed into ${narrativeReconstruction.events.length} narrative events.`,
        metadata: {
          sourceId,
          level,
          bucketId,
          totalSessions: candidates.length,
          totalArtifacts: artifacts.length,
          totalConversations: artifactTotals.totalConversations,
          totalMessages: artifactTotals.totalMessages,
          totalTranscripts: narrativeReconstruction.transcripts.length,
          totalIdentifiedProjects: narrativeReconstruction.projects.length,
          totalNarrativeEvents: narrativeReconstruction.events.length,
          totalProjectArcs: narrativeReconstruction.arcs.length,
          readPath: selectedRecords.readPath
        }
      }
    });
  } catch (err) {
    logger.warn("CHRONOS_DECISION_RECORD_FAILED", { sourceId, error: err.message });
  }

  if (validationFailure === "JOB_CREATION_FAILED") {
    throw Object.assign(new Error("Controlled Chronos job creation failure."), { chronosCategory: "JOB_CREATION_FAILED" });
  }
  const summaryJobId = await enqueueChronosSummaryJob(projectBase, {
    sourceId,
    attempt,
    reason: attempt > 1 ? "chronos_retry" : "source_text_extracted",
    validationFailure
  });
  await projectBase.collection("sourceSignals").doc(sourceId).set({
    chronosJobId: summaryJobId,
    chronosCounts: {
      artifacts: sourceArtifacts.length,
      temporalBuckets: 1,
      unresolvedFragments: Math.max(0, sourceArtifacts.length - sourceArtifacts.filter((record) => getChronosTimestampInfo(record.data)).length)
    },
    chronosUpdatedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });

  // Dispatch internal specialist workers for the new source
  try {
    const { dispatchInvestigationAgents } = require("./dispatchAgents");
    const sourceArtifacts = artifactRecords.filter((record) => record.data?.sourceId === sourceId);
    const currentScan = sourceArtifacts.length
      ? null
      : scanSnap.docs.find((d) => (d.data().sourceId || d.id) === sourceId);
    const scanData = currentScan ? currentScan.data() : null;
    const extractedContent = sourceArtifacts.length
      ? sourceArtifacts
        .map((record) => record.data?.extractedContent || record.data?.searchableContent || record.data?.preview || "")
        .filter(Boolean)
        .join("\n\n")
      : (scanData ? await resolveTextPayload(scanData, { fieldName: "extractedContent" }) : "");
    await recordCompatibilityUsage(projectBase, "investigation_dispatch", {
      artifactRecordCount: sourceArtifacts.length,
      compatibilitySourceIds: currentScan ? [sourceId] : []
    }, {
      failedFallbacks: sourceArtifacts.length || currentScan ? 0 : 1
    });
    dispatchInvestigationAgents({
      userId,
      caseId: afterData.caseId || null,
      projectId,
      sourceId,
      fileName: afterData.fileName,
      mimeType: afterData.mimeType,
      scanData: scanData ? {
        extractedContent,
        fileName: scanData.rawMetadata?.fileName || afterData.fileName,
        mimeType: scanData.rawMetadata?.mimeType || afterData.mimeType || null,
        fileSize: scanData.rawMetadata?.fileSize || null,
        uploadedAt: scanData.rawMetadata?.uploadedAt || null,
        lastModified: scanData.rawMetadata?.lastModified || null
      } : null
    }).catch((err) => {
      logger.error("INVESTIGATION_DISPATCH_FAILED", { sourceId, error: err.message });
    });
  } catch (err) {
    logger.error("INVESTIGATION_DISPATCH_LOAD_FAILED", { sourceId, error: err.message });
  }
  return { applied: true, sourceId, attempt, summaryJobId };
}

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
    const existingArtifacts = await readProjectArtifacts(projectBase, { sourceId });
    if (existingArtifacts.length > 0) {
      logger.warn("SOURCE_ALREADY_HAS_ARTIFACTS", { sourceId, artifactCount: existingArtifacts.length });
      await projectBase.collection("sourceSignals").doc(sourceId).set({
        sourceId,
        userId,
        projectId,
        caseId: projectId,
        chronosStatus: "complete_with_warnings",
        status: "complete_with_warnings",
        chronosAttempt: 0,
        chronosUpdatedAt: FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp(),
        chronosWarningCategories: ["EXISTING_OUTPUTS_RECONCILED"],
        chronosCounts: { artifacts: existingArtifacts.length },
        chronosRetryable: false
      }, { merge: true });
      await recordLifecycleTelemetry(projectBase, "completed_with_warnings");
      try {
        const { recordAgentDecision } = require("./agentDecisions");
        await recordAgentDecision({
          db,
          userId,
          projectId,
          input: {
            agent: "chronos",
            taskId: null,
            decision: "CHRONOS_REINGESTION_PREVENTED",
            action: "Re-ingestion prevented",
            status: "complete_with_warnings",
            confidence: null,
            evidenceIds: [],
            reasonCodes: ["EXISTING_OUTPUTS_RECONCILED"],
            summary: `Source ${sourceId} already ingested; existing outputs reconciled.`,
            metadata: { sourceId, artifactCount: existingArtifacts.length }
          }
        });
      } catch (err) {
        logger.warn("CHRONOS_REINGESTION_DECISION_FAILED", { sourceId, error: err.message });
      }
      logger.info("CHRONOS_REINGESTION_PREVENTED", { sourceId, artifactCount: existingArtifacts.length });
      return { applied: false, reason: "already_ingested", artifactCount: existingArtifacts.length };
    }

    const initialized = await initializeChronos({
      db,
      userId,
      caseId: afterData.caseId,
      projectId,
      sourceId,
      attempt
    });
    if (!initialized.applied) return initialized;
    await recordLifecycleTelemetry(projectBase, "queued");
    return await runChronosBuild({ db, userId, projectId, sourceId, sourceData: afterData, attempt });
  } catch (error) {
    const category = classifyChronosError(error, "TRIGGER_FAILED");
    await failChronos({
      db,
      userId,
      projectId,
      sourceId,
      attempt,
      category,
      diagnosticCode: error.code || category
    }).catch(() => null);
    await recordLifecycleTelemetry(projectBase, "failed", { failureCategory: category }).catch(() => null);
    logger.error("CHRONOS_BUILD_FAILED", { category, attempt });
    return { applied: false, category };
  }
}

exports.onSourceTextExtracted = onDocumentWritten("users/{userId}/projects/{projectId}/sources/{sourceId}", handleSourceTextExtracted);
exports.normalizeChronosArtifacts = normalizeChronosArtifacts;
exports.selectChronosRecords = selectChronosRecords;
exports.buildCandidateClusters = buildCandidateClusters;
exports.artifactProvenance = artifactProvenance;
exports.aggregateArtifactTotals = aggregateArtifactTotals;
exports.runChronosBuild = runChronosBuild;
exports.handleSourceTextExtracted = handleSourceTextExtracted;
