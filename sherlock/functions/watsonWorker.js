/**
 * WATSON — Historical Reconstruction Specialist
 *
 * WATSON is a deterministic forensic worker responsible for:
 *   - Building chronological sequences from evidence metadata and content
 *   - Detecting temporal gaps between evidence items
 *   - Merging related evidence into coherent groups
 *   - Identifying milestone events (start, transitions, completions, decisions)
 *   - Cross-referencing Wiggins's structural findings with Lestrade's integrity findings
 *   - Assessing overall evidence quality and reconstruction confidence
 *
 * WATSON never:
 *   - Calls models directly
 *   - Produces narrative or final-answer prose
 *   - Identifies conversation structure (that is Wiggins's role)
 *   - Assesses integrity of individual artifacts (that is Lestrade's role)
 *   - Answers users directly
 *
 * Lifecycle:
 *   receiveTask -> claim -> load evidence -> load specialist findings ->
 *   assess reconstruction -> write finding -> write decision ->
 *   emit telemetry -> complete task
 */

const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { claimTask, updateTaskStatus, listPendingTasks } = require("./taskManager");
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID
} = require("./specialistIdentity");

/* ------------------------------------------------------------------ */
/*  Constants                                                           */
/* ------------------------------------------------------------------ */

const WORKER_ID = "watson";
const SUPPORTED_TASK_TYPES = [
  "conversation_reconstruction",
  "timeline_reconstruction",
  "project_reconstruction",
  "milestone_reconstruction",
  "reconstruction"
];

/* ------------------------------------------------------------------ */
/*  Helpers                                                             */
/* ------------------------------------------------------------------ */

function stableUnique(values) {
  return [...new Set(values.filter((v) => v !== null && v !== undefined && v !== ""))]
    .sort((a, b) => String(a).localeCompare(String(b)));
}

function bounded(value) {
  return Math.max(0, Math.min(1, Math.round(value * 100) / 100));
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

function explicitId(doc, names) {
  for (const name of names) {
    if (doc[name] !== undefined && doc[name] !== null && String(doc[name]).trim()) return String(doc[name]);
  }
  return null;
}

function addFinding(list, evidenceId, sourceId, type, description, confidence) {
  list.push(cleanFirestoreValue({
    evidenceId,
    sourceId: sourceId || null,
    type,
    description,
    confidence: bounded(confidence)
  }));
}

/* ------------------------------------------------------------------ */
/*  Chronological and gap detection (kept from original)               */
/* ------------------------------------------------------------------ */

function buildChronologicalChains(evidenceDocs) {
  const withTime = evidenceDocs
    .filter((e) => e.uploadedAt || e.lastModified)
    .map((e) => ({
      evidenceId: e.evidenceId,
      fileName: e.fileName || "unknown",
      refTime: new Date(e.uploadedAt || e.lastModified).getTime(),
      label: e.uploadedAt ? `uploaded ${e.uploadedAt}` : `modified ${e.lastModified}`
    }))
    .filter((e) => !Number.isNaN(e.refTime))
    .sort((a, b) => a.refTime - b.refTime);

  return withTime;
}

function detectGaps(chains) {
  if (chains.length < 2) return [];
  const gaps = [];
  const DAY_MS = 86400000;
  for (let i = 1; i < chains.length; i++) {
    const gap = chains[i].refTime - chains[i - 1].refTime;
    if (gap > DAY_MS) {
      gaps.push({
        from: chains[i - 1].evidenceId,
        to: chains[i].evidenceId,
        hours: Math.round(gap / 3600000)
      });
    }
  }
  return gaps;
}

function mergeRelatedEvidence(evidenceDocs) {
  const groups = [];
  const assigned = new Set();

  for (let i = 0; i < evidenceDocs.length; i++) {
    if (assigned.has(i)) continue;
    const group = [evidenceDocs[i]];
    assigned.add(i);
    for (let j = i + 1; j < evidenceDocs.length; j++) {
      if (assigned.has(j)) continue;
      const a = evidenceDocs[i];
      const b = evidenceDocs[j];
      const sameType = a.mimeType && b.mimeType && a.mimeType.split("/")[0] === b.mimeType.split("/")[0];
      const nameMatch = a.fileName && b.fileName && a.fileName.replace(/[_-]\d+/g, "") === b.fileName.replace(/[_-]\d+/g, "");
      if (sameType || nameMatch) {
        group.push(evidenceDocs[j]);
        assigned.add(j);
      }
    }
    if (group.length > 1) groups.push(group.map((e) => e.evidenceId));
  }

  return groups;
}

function normalizeMergedGroups(groups) {
  return (groups || [])
    .map((group, index) => ({
      groupId: `merged_group_${index + 1}`,
      evidenceIds: stableUnique(Array.isArray(group) ? group : [group])
    }))
    .filter((group) => group.evidenceIds.length > 0);
}

/* ------------------------------------------------------------------ */
/*  Reconstrution analysis (kept from original)                        */
/* ------------------------------------------------------------------ */

function analyzeForReconstruction(evidenceDocs, findingDocs) {
  const chains = buildChronologicalChains(evidenceDocs);
  const gaps = detectGaps(chains);
  const merged = mergeRelatedEvidence(evidenceDocs);
  const findingAgents = [...new Set((findingDocs || []).map((f) => f.agent).filter(Boolean))];

  return {
    chronologicalOrder: chains.map((c) => ({ evidenceId: c.evidenceId, fileName: c.fileName, label: c.label })),
    temporalGaps: gaps,
    mergedGroups: merged,
    totalEvidence: evidenceDocs.length,
    totalFindings: (findingDocs || []).length,
    findingAgents
  };
}

/* ------------------------------------------------------------------ */
/*  Milestone detection                                                */
/* ------------------------------------------------------------------ */

const MILESTONE_PATTERNS = [
  { type: "COMPLETION_SIGNAL", patterns: /\b(?:complete|completed|completion|done|finished|shipped|launched|submitted|finalized)\b/i },
  { type: "DECISION_POINT", patterns: /\b(?:decided|decision|chose|selected|approved|rejected|resolution|consensus|agreed)\b/i },
  { type: "PHASE_TRANSITION", patterns: /\b(?:phase\s*\d+|stage\s*\d+|migration|transition|moving\s*to|next\s*phase)\b/i }
];

function buildMilestones(evidenceDocs, structureFindings) {
  const milestones = [];

  // Project start from earliest evidence metadata
  const dated = evidenceDocs
    .filter((e) => e.uploadedAt || e.lastModified)
    .map((e) => ({ evidenceId: e.evidenceId, refTime: new Date(e.uploadedAt || e.lastModified).getTime() }))
    .filter((e) => !Number.isNaN(e.refTime))
    .sort((a, b) => a.refTime - b.refTime);

  if (dated.length > 0) {
    milestones.push({
      type: "PROJECT_START",
      evidenceIds: [dated[0].evidenceId],
      description: `Earliest evidence timestamp: ${new Date(dated[0].refTime).toISOString()}`
    });
  }

  // Content-based milestone detection
  for (const doc of evidenceDocs) {
    const content = doc.extractedContent || doc.contentPreview || "";
    if (!content) continue;
    const evidenceId = explicitId(doc, ["evidenceId", "id"]) || "unknown";

    for (const mt of MILESTONE_PATTERNS) {
      const matches = content.match(mt.patterns);
      if (matches) {
        milestones.push({
          type: mt.type,
          evidenceIds: [evidenceId],
          description: `${mt.type.replace(/_/g, " ")}: "${matches[0]}" found in ${evidenceId}`
        });
      }
    }
  }

  // Deduplicate and sort by type
  const seen = new Set();
  return stableUnique(milestones.filter((m) => {
    const key = `${m.type}:${m.evidenceIds.join(",")}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  }));
}

/* ------------------------------------------------------------------ */
/*  Cross-agent contradiction detection                                 */
/* ------------------------------------------------------------------ */

function detectCrossAgentContradictions(structureFindings, integrityFindings) {
  const contradictions = [];

  const stFindings = Array.isArray(structureFindings) ? structureFindings : [];
  const intFindings = Array.isArray(integrityFindings) ? integrityFindings : [];

  // Check if Wiggins identified structural contradictions while Lestrade found no integrity issues
  const hasStructuralIssues = stFindings.some((f) => f.hasContradictions || (f.contradictions && f.contradictions.length > 0));
  const allIntegrityClean = intFindings.every((f) => f.decision === "ACCEPT_EVIDENCE" || (f.findings && f.findings.every((x) => x.type !== "HASH_MISMATCH")));

  if (hasStructuralIssues && allIntegrityClean && stFindings.length > 0 && intFindings.length > 0) {
    contradictions.push({
      type: "STRUCTURAL_ISSUE_WITH_CLEAN_INTEGRITY",
      agents: stableUnique([EVIDENCE_ASSOCIATION_SPECIALIST_ID, "smith"]),
      description: "Wiggins detected structural contradictions but Lestrade found no integrity problems with the same evidence"
    });
  }

  // Check if Lestrade found integrity issues where Wiggins found no structural problems
  const hasIntegrityIssues = intFindings.some((f) => f.decision === "REJECT_EVIDENCE" || f.decision === "FLAG_EVIDENCE");
  const allStructureClean = stFindings.every((f) => !f.hasContradictions && (!f.contradictions || f.contradictions.length === 0));

  if (hasIntegrityIssues && allStructureClean && stFindings.length > 0 && intFindings.length > 0) {
    contradictions.push({
      type: "INTEGRITY_ISSUE_WITH_CLEAN_STRUCTURE",
      agents: stableUnique([EVIDENCE_ASSOCIATION_SPECIALIST_ID, "smith"]),
      description: "Lestrade found integrity problems but Wiggins detected no structural issues with the same evidence"
    });
  }

  // Check grouped evidence for cross-agent consistency
  const stGroups = stFindings.flatMap((f) => f.groups || []);
  const intDecisions = intFindings.map((f) => f.decision);
  if (stGroups.length > 0 && intDecisions.includes("REJECT_EVIDENCE")) {
    contradictions.push({
      type: "GROUPED_EVIDENCE_HAS_REJECTED_ITEMS",
      agents: stableUnique([EVIDENCE_ASSOCIATION_SPECIALIST_ID, "smith"]),
      description: "Wiggins formed evidence groups but Lestrade rejected some evidence in the same investigation"
    });
  }

  return contradictions;
}

/* ------------------------------------------------------------------ */
/*  Evidence quality assessment                                        */
/* ------------------------------------------------------------------ */

function assessEvidenceQuality(evidenceDocs) {
  if (!evidenceDocs || evidenceDocs.length === 0) return "Inconclusive";

  const hasContent = evidenceDocs.filter((e) => (e.extractedContent || e.contentPreview || "").length > 0);
  const hasTimestamps = evidenceDocs.filter((e) => e.uploadedAt || e.lastModified);
  const ratio = hasContent.length / evidenceDocs.length;

  if (ratio >= 0.8 && hasTimestamps.length >= evidenceDocs.length * 0.5) return "Strong";
  if (ratio >= 0.5) return "Moderate";
  if (ratio > 0) return "Weak";
  return "Inconclusive";
}

/* ------------------------------------------------------------------ */
/*  Reconstruction confidence calculation                               */
/* ------------------------------------------------------------------ */

function computeReconstructionConfidence(evidenceDocs, analysis) {
  if (!evidenceDocs || evidenceDocs.length === 0) return 0;

  let score = 0.2;
  const hasContent = evidenceDocs.filter((e) => (e.extractedContent || e.contentPreview || "").length > 0);
  const hasTimestamps = evidenceDocs.filter((e) => e.uploadedAt || e.lastModified);

  score += Math.min(hasContent.length * 0.1, 0.3);
  score += Math.min(hasTimestamps.length * 0.08, 0.2);

  if (analysis.chronologicalOrder.length >= 2) score += 0.1;
  if (analysis.mergedGroups.length > 0) score += 0.05;

  const gapPenalty = Math.min(analysis.temporalGaps.length * 0.05, 0.2);
  score -= gapPenalty;

  if (analysis.milestones.length > 0) score += Math.min(analysis.milestones.length * 0.03, 0.1);

  const hasCrossAgentIssues = analysis.crossAgentContradictions.length > 0;
  if (hasCrossAgentIssues) score -= 0.1;

  return bounded(score);
}

/* ------------------------------------------------------------------ */
/*  Main deterministic entry point                                     */
/* ------------------------------------------------------------------ */

function assessReconstruction(evidenceDocs, structureFindings, integrityFindings) {
  const evDocs = Array.isArray(evidenceDocs) ? evidenceDocs : [];
  const stFindings = Array.isArray(structureFindings) ? structureFindings : [];
  const intFindings = Array.isArray(integrityFindings) ? integrityFindings : [];

  const baseAnalysis = analyzeForReconstruction(evDocs, [...stFindings, ...intFindings]);
  const milestones = buildMilestones(evDocs, stFindings);
  const crossAgentContradictions = detectCrossAgentContradictions(stFindings, intFindings);
  const evidenceQuality = assessEvidenceQuality(evDocs);

  const assessment = {
    chronologicalOrder: baseAnalysis.chronologicalOrder,
    temporalGaps: baseAnalysis.temporalGaps,
    mergedGroups: baseAnalysis.mergedGroups,
    milestones,
    crossAgentContradictions,
    evidenceQuality,
    totalEvidence: baseAnalysis.totalEvidence,
    totalFindings: baseAnalysis.totalFindings,
    findingAgents: baseAnalysis.findingAgents
  };

  assessment.confidence = computeReconstructionConfidence(evDocs, assessment);
  assessment.milestoneCount = milestones.length;
  assessment.contradictionCount = crossAgentContradictions.length;
  assessment.gapCount = baseAnalysis.temporalGaps.length;
  assessment.groupCount = baseAnalysis.mergedGroups.length;

  const findings = [];

  if (assessment.chronologicalOrder.length > 0) {
    addFinding(findings, null, null, "CHRONOLOGICAL_ORDER_BUILT",
      `${assessment.chronologicalOrder.length} evidence item(s) ordered chronologically`,
      Math.min(0.4 + assessment.chronologicalOrder.length * 0.05, 0.9));
  }
  if (assessment.temporalGaps.length > 0) {
    addFinding(findings, null, null, "TEMPORAL_GAPS_DETECTED",
      `${assessment.temporalGaps.length} temporal gap(s) detected between evidence items`,
      Math.max(0.3, 0.7 - assessment.temporalGaps.length * 0.05));
  }
  if (assessment.mergedGroups.length > 0) {
    addFinding(findings, null, null, "EVIDENCE_GROUPS_MERGED",
      `${assessment.mergedGroups.length} related evidence group(s) formed`,
      0.7);
  }
  if (assessment.milestones.length > 0) {
    addFinding(findings, null, null, "MILESTONES_IDENTIFIED",
      `${assessment.milestones.length} milestone(s) identified: ${assessment.milestones.map((m) => m.type).join(", ")}`,
      Math.min(0.4 + assessment.milestones.length * 0.05, 0.9));
  }
  if (assessment.crossAgentContradictions.length > 0) {
    addFinding(findings, null, null, "CROSS_AGENT_CONTRADICTIONS_DETECTED",
      `${assessment.crossAgentContradictions.length} cross-agent contradiction(s) found`,
      0.5);
  }
  addFinding(findings, null, null, "EVIDENCE_QUALITY_ASSESSED",
    `Evidence quality: ${assessment.evidenceQuality}`,
    assessment.evidenceQuality === "Strong" ? 0.9 : assessment.evidenceQuality === "Moderate" ? 0.6 : 0.3);

  assessment.findings = findings;

  return cleanFirestoreValue(assessment);
}

/* ------------------------------------------------------------------ */
/*  Format for debug logging (kept from original)                      */
/* ------------------------------------------------------------------ */

function formatReconstructionAnalysis(analysis) {
  if (!analysis) return "";
  const blocks = ["=== DETERMINISTIC RECONSTRUCTION ANALYSIS ==="];

  blocks.push(`\nTotal evidence items: ${analysis.totalEvidence}`);
  blocks.push(`Total prior findings: ${analysis.totalFindings}`);
  if (analysis.findingAgents && analysis.findingAgents.length > 0) {
    blocks.push(`Finding sources: ${analysis.findingAgents.join(", ")}`);
  }
  if (analysis.evidenceQuality) {
    blocks.push(`Evidence quality: ${analysis.evidenceQuality}`);
  }
  if (analysis.confidence != null) {
    blocks.push(`Reconstruction confidence: ${analysis.confidence}`);
  }

  if (analysis.chronologicalOrder && analysis.chronologicalOrder.length > 0) {
    blocks.push("\nChronological order:");
    for (const c of analysis.chronologicalOrder) {
      blocks.push(`  ${c.evidenceId} (${c.fileName}) — ${c.label}`);
    }
  }

  if (analysis.temporalGaps && analysis.temporalGaps.length > 0) {
    blocks.push(`\nTemporal gaps (${analysis.temporalGaps.length}):`);
    for (const g of analysis.temporalGaps) {
      blocks.push(`  ${g.from} → ${g.to}: ${g.hours} hours`);
    }
  }

  if (analysis.mergedGroups && analysis.mergedGroups.length > 0) {
    blocks.push(`\nRelated evidence groups (${analysis.mergedGroups.length}):`);
    for (const g of analysis.mergedGroups) {
      blocks.push(`  ${g.join(", ")}`);
    }
  }

  if (analysis.milestones && analysis.milestones.length > 0) {
    blocks.push(`\nMilestones (${analysis.milestones.length}):`);
    for (const m of analysis.milestones) {
      blocks.push(`  ${m.type} — ${m.description}`);
    }
  }

  if (analysis.crossAgentContradictions && analysis.crossAgentContradictions.length > 0) {
    blocks.push(`\nCross-agent contradictions (${analysis.crossAgentContradictions.length}):`);
    for (const c of analysis.crossAgentContradictions) {
      blocks.push(`  ${c.type}: ${c.description}`);
    }
  }

  return blocks.join("\n");
}

/* ------------------------------------------------------------------ */
/*  Firestore writers                                                  */
/* ------------------------------------------------------------------ */

async function writeFinding(investigationId, taskId, analysis, evidenceIds) {
  const ref = getFirestore()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .doc(`watson_${taskId}`);

  const traceableFindings = analysis.findings || [];

  const doc = cleanFirestoreValue({
    findingId: ref.id,
    agent: WORKER_ID,
    taskId,
    type: "reconstruction",
    confidence: analysis.confidence || 0,
    evidenceIds: stableUnique(evidenceIds || []),
    evidenceCount: analysis.totalEvidence || 0,
    totalFindings: analysis.totalFindings || 0,
    findingAgents: analysis.findingAgents || [],
    chronologicalOrder: analysis.chronologicalOrder || [],
    temporalGaps: analysis.temporalGaps || [],
    mergedGroups: normalizeMergedGroups(analysis.mergedGroups || []),
    milestones: analysis.milestones || [],
    crossAgentContradictions: analysis.crossAgentContradictions || [],
    evidenceQuality: analysis.evidenceQuality || "Inconclusive",
    milestoneCount: analysis.milestoneCount || 0,
    contradictionCount: analysis.contradictionCount || 0,
    gapCount: analysis.gapCount || 0,
    groupCount: analysis.groupCount || 0,
    findings: traceableFindings,
    createdAt: FieldValue.serverTimestamp()
  });

  await ref.set(doc, { merge: true });
  return doc;
}

async function writeDecision(investigationId, taskId, analysis, evidenceIds) {
  const { recordAgentDecision } = require("./agentDecisions");

  const hasChronology = (analysis.chronologicalOrder || []).length > 0;
  const hasMilestones = (analysis.milestones || []).length > 0;
  const hasGroups = (analysis.mergedGroups || []).length > 0;

  const decision = (hasChronology || hasMilestones || hasGroups)
    ? "RECONSTRUCTION_COMPLETE"
    : (analysis.totalEvidence > 0 ? "PARTIAL_RECONSTRUCTION" : "INSUFFICIENT_DATA");

  const reasonCodes = buildDecisionReasonCodes(analysis, decision);
  const chronologyEvents = (analysis.chronologicalOrder || []).length;
  const milestoneCount = (analysis.milestones || []).length;
  const mergedGroupCount = (analysis.mergedGroups || []).length;

  return recordAgentDecision({
    db: getFirestore(),
    investigationId,
    docId: `watson_${taskId}`,
    input: {
      agent: WORKER_ID,
      taskId,
      decision,
      action: decision === "RECONSTRUCTION_COMPLETE"
        ? "Reconstruction complete"
        : decision === "PARTIAL_RECONSTRUCTION"
          ? "Partial reconstruction"
          : "Insufficient data",
      status: decision === "RECONSTRUCTION_COMPLETE"
        ? "complete"
        : decision === "PARTIAL_RECONSTRUCTION"
          ? "complete_with_warnings"
          : "insufficient",
      confidence: analysis.confidence || 0,
      evidenceIds: stableUnique(evidenceIds || []),
      reasonCodes,
      summary: `${chronologyEvents} chronology events, ${milestoneCount} milestones, ${mergedGroupCount} merged groups.`,
      metadata: {
        totalEvidence: analysis.totalEvidence || 0,
        chronologyEvents,
        milestoneCount,
        mergedGroupCount
      }
    }
  });
}

function buildDecisionReasonCodes(analysis, decision) {
  const hasChronology = (analysis.chronologicalOrder || []).length > 0;
  const hasMilestones = (analysis.milestones || []).length > 0;
  const hasGroups = (analysis.mergedGroups || []).length > 0;

  return stableUnique([
    ...(analysis.findings || []).map((f) => f.type),
    ...((analysis.crossAgentContradictions || []).length > 0 ? ["CROSS_AGENT_CONTRADICTION"] : []),
    ...(hasChronology ? ["CHRONOLOGICAL_ORDER"] : []),
    ...(hasMilestones ? ["MILESTONE_DETECTED"] : []),
    ...(hasGroups ? ["EVIDENCE_MERGED"] : []),
    ...(decision === "INSUFFICIENT_DATA" ? ["INSUFFICIENT_EVIDENCE"] : [])
  ]);
}

/* ------------------------------------------------------------------ */
/*  Telemetry helper                                                   */
/* ------------------------------------------------------------------ */

class TelemetryBuffer {
  constructor(investigationId, taskId) {
    this.investigationId = investigationId;
    this.taskId = taskId;
    this.entries = [];
  }

  emit(code, detail) {
    const entry = { code, detail: detail || null, ts: new Date().toISOString() };
    this.entries.push(entry);
    logger.info(detail ? `[WATSON] ${code} ${detail}` : `[WATSON] ${code}`);
  }

  async flush() {
    if (this.entries.length === 0) return;
    const db = getFirestore();
    const batch = db.batch();
    for (const entry of this.entries) {
      const ref = db
        .collection("investigations")
        .doc(this.investigationId)
        .collection("telemetry")
        .doc();
      const doc = {
        agent: WORKER_ID,
        taskId: this.taskId,
        code: entry.code,
        detail: entry.detail,
        ts: Timestamp.fromDate(new Date(entry.ts)),
        createdAt: FieldValue.serverTimestamp()
      };
      batch.set(ref, doc);
    }
    await batch.commit();
    const { mirrorTelemetry } = require("./telemetryMirror");
    await Promise.all(this.entries.map((entry) =>
      mirrorTelemetry(this.investigationId, {
        agent: WORKER_ID,
        taskId: this.taskId,
        code: entry.code,
        detail: entry.detail,
        ts: entry.ts
      })
    ));
  }
}

/* ------------------------------------------------------------------ */
/*  Evidence loading helpers                                           */
/* ------------------------------------------------------------------ */

async function loadEvidence(investigationId, evidenceId) {
  const db = getFirestore();
  const doc = await db
    .collection("investigations")
    .doc(investigationId)
    .collection("evidence")
    .doc(evidenceId)
    .get();
  if (!doc.exists) return null;
  return { evidenceId: doc.id, ...doc.data() };
}

async function loadFindings(investigationId, agents) {
  const db = getFirestore();
  const snapshot = await db
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .where("agent", "in", agents)
    .orderBy("createdAt", "desc")
    .limit(50)
    .get();
  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/* ------------------------------------------------------------------ */
/*  Main task processor                                                */
/* ------------------------------------------------------------------ */

async function processTask(investigationId, taskId) {
  const tel = new TelemetryBuffer(investigationId, taskId);

  tel.emit("ASSIGNMENT_RECEIVED");

  let task;
  try {
    task = await claimTask(investigationId, taskId, WORKER_ID);
  } catch (err) {
    tel.emit("TASK_FAILED", err.message);
    await tel.flush();
    return { status: "failed", telemetry: tel.entries, error: err.message };
  }

  await updateTaskStatus(investigationId, taskId, "running");
  tel.emit("TASK_STARTED", `type=${task.type} evidenceCount=${(task.evidenceIds || []).length}`);

  const evidenceDocs = [];
  for (const evidenceId of task.evidenceIds || []) {
    tel.emit("LOADING_EVIDENCE", evidenceId);
    const doc = await loadEvidence(investigationId, evidenceId);
    if (doc) {
      evidenceDocs.push(doc);
    } else {
      tel.emit("INVALID_EVIDENCE", evidenceId);
    }
  }

  tel.emit("READING_STRUCTURAL_FINDINGS");
  const structureFindings = await loadFindings(
    investigationId,
    [EVIDENCE_ASSOCIATION_SPECIALIST_ID, EVIDENCE_ASSOCIATION_LEGACY_ID]
  );

  tel.emit("READING_INTEGRITY_FINDINGS");
  const integrityFindings = await loadFindings(investigationId, ["smith"]);

  if (evidenceDocs.length === 0 && structureFindings.length === 0 && integrityFindings.length === 0) {
    tel.emit("TASK_FAILED", "no evidence or findings available");
    await updateTaskStatus(investigationId, taskId, "failed", { errorLog: "No evidence or findings available." });
    await tel.flush();
    return { status: "failed", telemetry: tel.entries, error: "No evidence or findings available" };
  }

  tel.emit("DETERMINISTIC_RECONSTRUCTION_STARTED", `evidence=${evidenceDocs.length} findings=${structureFindings.length + integrityFindings.length}`);
  const analysis = assessReconstruction(evidenceDocs, structureFindings, integrityFindings);

  if (analysis.chronologicalOrder.length > 0) {
    tel.emit("CHRONOLOGY_BUILT", `${analysis.chronologicalOrder.length} items ordered${analysis.gapCount > 0 ? `, ${analysis.gapCount} gap(s)` : ""}`);
  }
  if (analysis.milestones.length > 0) {
    tel.emit("MILESTONES_FOUND", `${analysis.milestones.length} milestone(s): ${analysis.milestones.map((m) => m.type).join(", ")}`);
  }
  if (analysis.crossAgentContradictions.length > 0) {
    tel.emit("CROSS_AGENT_ISSUE", `${analysis.crossAgentContradictions.length} issue(s): ${analysis.crossAgentContradictions.map((c) => c.type).join(", ")}`);
  }
  tel.emit("EVIDENCE_QUALITY_RESULT", `${analysis.evidenceQuality}`);

  tel.emit("DETERMINISTIC_RECONSTRUCTION_COMPLETE",
    `chains=${analysis.chronologicalOrder.length} gaps=${analysis.temporalGaps.length} groups=${analysis.mergedGroups.length} milestones=${analysis.milestones.length} contradictions=${analysis.crossAgentContradictions.length}`);

  tel.emit("WRITING_FINDINGS", `confidence=${analysis.confidence}`);
  const findingDoc = await writeFinding(investigationId, taskId, analysis, task.evidenceIds);

  tel.emit("WRITING_DECISIONS", `${analysis.chronologicalOrder.length > 0 ? "RECONSTRUCTION_COMPLETE" : "PARTIAL_RECONSTRUCTION"} confidence=${analysis.confidence}`);
  const decisionDoc = await writeDecision(investigationId, taskId, analysis, task.evidenceIds);

  await tel.flush();

  tel.emit("ASSIGNMENT_COMPLETE", `finding=${findingDoc.findingId} decision=${decisionDoc.decisionId}`);
  await updateTaskStatus(investigationId, taskId, "complete", {
    findingId: findingDoc?.findingId || null,
    decisionId: decisionDoc?.decisionId || null
  });

  return {
    status: "complete",
    findingId: findingDoc.findingId,
    decisionId: decisionDoc.decisionId,
    analysis,
    telemetry: tel.entries
  };
}

async function processNextPendingTask(investigationId) {
  for (const type of SUPPORTED_TASK_TYPES) {
    const tasks = await listPendingTasks(investigationId, WORKER_ID, type);
    if (tasks.length > 0) {
      return processTask(investigationId, tasks[0].taskId);
    }
  }
  return null;
}

module.exports = {
  processTask,
  processNextPendingTask,
  assessReconstruction,
  buildChronologicalChains,
  detectGaps,
  mergeRelatedEvidence,
  analyzeForReconstruction,
  buildMilestones,
  detectCrossAgentContradictions,
  assessEvidenceQuality,
  computeReconstructionConfidence,
  formatReconstructionAnalysis,
  normalizeMergedGroups,
  buildDecisionReasonCodes,
  writeFinding,
  writeDecision,
  stableUnique,
  bounded,
  cleanFirestoreValue,
  WORKER_ID,
  SUPPORTED_TASK_TYPES,
  TelemetryBuffer
};
