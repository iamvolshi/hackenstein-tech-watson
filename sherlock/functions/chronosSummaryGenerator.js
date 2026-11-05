const crypto = require("crypto");
const { logger } = require("firebase-functions");
const { onDocumentWritten } = require("firebase-functions/v2/firestore");
const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const {
  readProjectArtifacts,
  selectArtifactFirstRecords,
  recordCompatibilityUsage
} = require("./artifactReader");
const {
  CHRONOS_LEASE_MS,
  completeChronos,
  failChronos,
  classifyChronosError,
  recordLifecycleTelemetry
} = require("./chronosLifecycle");
const { writeBatchesBySize } = require("./firestoreBatch");

const CHRONOS_SUMMARY_VERSION = 1;
const SUMMARY_TIERS = ["day", "week", "month", "year"];
const STOPWORDS = new Set([
  "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
  "of", "with", "by", "from", "as", "is", "was", "were", "be", "been",
  "are", "has", "have", "had", "do", "does", "did", "will", "would",
  "could", "should", "may", "might", "can", "shall", "am", "its", "it",
  "this", "that", "these", "those", "we", "you", "they", "he", "she",
  "me", "him", "her", "us", "them", "my", "your", "his", "their", "our",
  "what", "which", "who", "whom", "whose", "when", "where", "why", "how",
  "all", "each", "every", "both", "few", "some", "any", "no", "not",
  "only", "just", "very", "too", "so", "much", "more", "most", "such",
  "about", "into", "over", "after", "before", "between", "under",
  "above", "below", "up", "down", "out", "off", "if", "then", "else",
  "that", "there", "here", "when", "where", "also", "than", "then",
  "chatgpt", "assistant", "user", "conversation", "untitled"
]);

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

function stableStringify(value) {
  if (value === null || value === undefined) return "null";
  if (typeof value === "string") return JSON.stringify(value);
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return `[${value.map(stableStringify).join(",")}]`;
  const keys = Object.keys(value).sort();
  return `{${keys.map((key) => `${JSON.stringify(key)}:${stableStringify(value[key])}`).join(",")}}`;
}

function stableHash(value) {
  return crypto.createHash("sha256").update(stableStringify(value)).digest("hex");
}

function cleanFirestoreValue(value) {
  if (Array.isArray(value)) {
    return value
      .filter((item) => item !== undefined)
      .map((item) => cleanFirestoreValue(item));
  }
  if (value && typeof value === "object" && !(value instanceof Date)) {
    const out = {};
    for (const [key, val] of Object.entries(value)) {
      if (val !== undefined) out[key] = cleanFirestoreValue(val);
    }
    return out;
  }
  return value;
}

function getISOWeek(date) {
  const d = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  return Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
}

function getISOWeekYear(date) {
  const d = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  return d.getUTCFullYear();
}

function getPeriodKeys(timestampMs) {
  const date = new Date(timestampMs);
  const y = date.getUTCFullYear();
  const m = pad(date.getUTCMonth() + 1);
  const d = pad(date.getUTCDate());
  return {
    day: `${y}-${m}-${d}`,
    week: `${getISOWeekYear(date)}-W${pad(getISOWeek(date))}`,
    month: `${y}-${m}`,
    year: String(y)
  };
}

function getWeekStart(dateKey) {
  const [yearPart, weekPart] = dateKey.split("-W");
  const year = Number(yearPart);
  const week = Number(weekPart);
  const jan4 = new Date(Date.UTC(year, 0, 4));
  const dayNum = jan4.getUTCDay() || 7;
  jan4.setUTCDate(jan4.getUTCDate() - dayNum + 1 + ((week - 1) * 7));
  return jan4;
}

function periodBounds(tier, dateKey) {
  if (tier === "day") {
    const start = new Date(`${dateKey}T00:00:00.000Z`);
    const end = new Date(start.getTime() + 86400000 - 1);
    return { start: start.toISOString(), end: end.toISOString() };
  }
  if (tier === "week") {
    const start = getWeekStart(dateKey);
    const end = new Date(start.getTime() + (7 * 86400000) - 1);
    return { start: start.toISOString(), end: end.toISOString() };
  }
  if (tier === "month") {
    const [y, m] = dateKey.split("-").map(Number);
    const start = new Date(Date.UTC(y, m - 1, 1));
    const end = new Date(Date.UTC(y, m, 1) - 1);
    return { start: start.toISOString(), end: end.toISOString() };
  }
  const start = new Date(Date.UTC(Number(dateKey), 0, 1));
  const end = new Date(Date.UTC(Number(dateKey) + 1, 0, 1) - 1);
  return { start: start.toISOString(), end: end.toISOString() };
}

function getChronosTimestampInfo(data) {
  const rm = data.rawMetadata || {};
  const checks = [
    ["rawMetadata.createdAt", rm.createdAt, 1],
    ["rawMetadata.modifiedAt", rm.modifiedAt, 1],
    ["rawMetadata.lastModified", rm.lastModified, 1],
    ["rawMetadata.dateCreated", rm.dateCreated, 1],
    ["rawMetadata.dateModified", rm.dateModified, 1],
    ["rawMetadata.exifDateTimeOriginal", rm.exifDateTimeOriginal, 1],
    ["rawMetadata.messageTimestamp", rm.messageTimestamp, 1],
    ["rawMetadata.sentAt", rm.sentAt, 1],
    ["rawMetadata.capturedAt", rm.capturedAt, 1],
    ["occurredAt", data.occurredAt, 1],
    ["timestampMarker", data.timestampMarker, 1],
    ["createdAt", data.createdAt, 2],
    ["updatedAt", data.updatedAt, 2],
    ["rawMetadata.exportedAt", rm.exportedAt, 2],
    ["rawMetadata.sourceCreatedAt", rm.sourceCreatedAt, 2],
    ["rawMetadata.sourceModifiedAt", rm.sourceModifiedAt, 2],
    ["processedAt", data.processedAt, 3],
    ["ingestedAt", data.ingestedAt, 3],
    ["completedAt", data.completedAt, 3]
  ];
  for (const [field, value, level] of checks) {
    const ms = toMs(value);
    if (ms !== null) return { timestampMs: ms, field, level };
  }
  return null;
}

function titleForEvidence(id, data) {
  return String(
    data.title ||
    data.displayName ||
    data.fileName ||
    data.originalFileName ||
    data.rawMetadata?.fileName ||
    id
  ).trim();
}

function textForEvidence(data) {
  return String(
    data.searchableContent ||
    data.matchedContent ||
    data.extractedContent ||
    data.preview ||
    data.contentPreview ||
    data.rawMetadata?.summary ||
    data.title ||
    data.displayName ||
    ""
  );
}

function normalizeEvidenceRecord(record) {
  const data = record.data || {};
  const timestampInfo = getChronosTimestampInfo(data);
  if (!timestampInfo) return null;
  const title = titleForEvidence(record.id, data);
  const text = textForEvidence(data);
  const keys = getPeriodKeys(timestampInfo.timestampMs);
  return {
    evidenceId: record.id,
    sourceId: data.sourceId || record.id,
    artifactId: record.id,
    caseId: data.caseId || null,
    projectId: data.projectId || null,
    type: data.type || data.rawMetadata?.mimeType || "artifact",
    provider: data.provider || null,
    title,
    text,
    timestampMs: timestampInfo.timestampMs,
    timestamp: new Date(timestampInfo.timestampMs).toISOString(),
    timestampAuthority: timestampInfo.level,
    timestampField: timestampInfo.field,
    messageCount: Number(data.messageCount) || 0,
    charCount: Number(data.charCount) || text.length,
    checksum: data.checksum || data.contentHash || null,
    keys,
    sourceHash: stableHash({
      id: record.id,
      sourceId: data.sourceId || null,
      title,
      timestampMs: timestampInfo.timestampMs,
      timestampField: timestampInfo.field,
      checksum: data.checksum || data.contentHash || null,
      messageCount: data.messageCount || 0,
      charCount: data.charCount || text.length,
      textHash: stableHash(text.slice(0, 4000))
    })
  };
}

function tokenize(text) {
  return String(text || "")
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, " ")
    .split(/\s+/)
    .map((word) => word.replace(/^-+|-+$/g, ""))
    .filter((word) => word.length >= 4 && !STOPWORDS.has(word) && !/^\d+$/.test(word));
}

function topTerms(text, limit = 8) {
  const counts = {};
  for (const word of tokenize(text)) counts[word] = (counts[word] || 0) + 1;
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([term, count]) => ({ term, count }));
}

function uniqueStrings(values, limit = 10) {
  const seen = new Set();
  const out = [];
  for (const value of values) {
    const text = String(value || "").trim();
    if (!text || seen.has(text)) continue;
    seen.add(text);
    out.push(text);
    if (out.length >= limit) break;
  }
  return out;
}

function matchingLines(records, pattern, limit = 8) {
  const lines = [];
  for (const record of records) {
    const candidates = `${record.title}\n${record.text}`.split(/\n+/);
    for (const candidate of candidates) {
      const text = candidate.trim().replace(/\s+/g, " ");
      if (text.length < 8 || text.length > 220) continue;
      if (pattern.test(text)) lines.push(text);
      if (lines.length >= limit) return uniqueStrings(lines, limit);
    }
  }
  return uniqueStrings(lines, limit);
}

function confidenceForEvidence(records) {
  if (records.length === 0) return 0;
  const weighted = records.reduce((sum, record) => {
    if (record.timestampAuthority === 1) return sum + 1;
    if (record.timestampAuthority === 2) return sum + 0.75;
    if (record.timestampAuthority === 3) return sum + 0.45;
    return sum + 0.2;
  }, 0) / records.length;
  const contentCoverage = records.filter((record) => record.text && record.text.length > 20).length / records.length;
  return Math.round(Math.min(1, (weighted * 0.75) + (contentCoverage * 0.25)) * 100) / 100;
}

function summarizeDailySections(records) {
  const allText = records.map((record) => `${record.title}\n${record.text}`).join("\n");
  const terms = topTerms(allText, 10);
  const titles = uniqueStrings(records.map((record) => record.title), 8);
  const projectNames = uniqueStrings(records.flatMap((record) => [record.projectId, record.caseId]).filter(Boolean), 8);
  const conversations = uniqueStrings(records.filter((record) => record.type === "conversation").map((record) => record.title), 8);
  return {
    whatHappened: titles.length > 0 ? titles : ["Recovered evidence was indexed for this day."],
    projectsWorkedOn: projectNames,
    majorIdeas: terms.slice(0, 6).map((entry) => entry.term),
    decisionsMade: matchingLines(records, /\b(decided|decision|approved|rejected|chose|selected|agreed|resolved)\b/i),
    importantConversations: conversations,
    milestones: matchingLines(records, /\b(milestone|completed|complete|finished|launched|shipped|submitted|breakthrough|turning point)\b/i),
    openQuestions: matchingLines(records, /\?/),
    dominantThemes: terms.slice(0, 8).map((entry) => entry.term)
  };
}

function narrativeForDaily(dateKey, records, sections) {
  const themeText = sections.dominantThemes.length ? ` Dominant themes: ${sections.dominantThemes.join(", ")}.` : "";
  const projectText = sections.projectsWorkedOn.length ? ` Projects/signals: ${sections.projectsWorkedOn.join(", ")}.` : "";
  const decisionText = sections.decisionsMade.length ? ` Decisions were detected in ${sections.decisionsMade.length} record(s).` : "";
  return `${dateKey}: Chronos indexed ${records.length} evidence record${records.length === 1 ? "" : "s"} for this day.${projectText}${themeText}${decisionText}`.trim();
}

function buildDailySummary(dateKey, records) {
  const sorted = [...records].sort((a, b) => a.timestampMs - b.timestampMs || a.evidenceId.localeCompare(b.evidenceId));
  const sections = summarizeDailySections(sorted);
  const bounds = periodBounds("day", dateKey);
  const first = sorted[0];
  const last = sorted[sorted.length - 1];
  const evidenceIds = sorted.map((record) => record.evidenceId);
  const sourceHash = stableHash({
    tier: "day",
    version: CHRONOS_SUMMARY_VERSION,
    children: sorted.map((record) => ({ id: record.evidenceId, hash: record.sourceHash }))
  });
  return cleanFirestoreValue({
    summaryId: `day_${dateKey}`,
    chronosSummary: true,
    chronosVersion: CHRONOS_SUMMARY_VERSION,
    tier: "day",
    dateKey,
    periodStart: bounds.start,
    periodEnd: bounds.end,
    firstTimestamp: first.timestamp,
    lastTimestamp: last.timestamp,
    evidenceCount: sorted.length,
    conversationCount: sorted.filter((record) => record.type === "conversation").length,
    artifactCount: sorted.length,
    messageCount: sorted.reduce((sum, record) => sum + record.messageCount, 0),
    participatingProjects: uniqueStrings(sorted.flatMap((record) => [record.projectId, record.caseId]).filter(Boolean), 20),
    confidence: confidenceForEvidence(sorted),
    narrative: narrativeForDaily(dateKey, sorted, sections),
    sections,
    wordFrequency: topTerms(sorted.map((record) => `${record.title}\n${record.text}`).join("\n"), 25),
    evidenceIds,
    sourceIds: uniqueStrings(sorted.map((record) => record.sourceId), 100),
    derivedFrom: { tier: "evidence", evidenceIds },
    sourceHash,
    status: "complete"
  });
}

function summarizeParentSections(children) {
  const themes = topTerms(children.flatMap((child) => child.sections?.dominantThemes || []).join(" "), 8).map((entry) => entry.term);
  return {
    majorWork: uniqueStrings(children.map((child) => child.narrative), 8),
    recurringThemes: themes,
    projectMovement: uniqueStrings(children.flatMap((child) => child.sections?.projectsWorkedOn || []), 8),
    emergingIdeas: uniqueStrings(children.flatMap((child) => child.sections?.majorIdeas || child.sections?.emergingIdeas || []), 8),
    majorMilestones: uniqueStrings(children.flatMap((child) => child.sections?.milestones || child.sections?.majorMilestones || []), 8),
    unresolvedQuestions: uniqueStrings(children.flatMap((child) => child.sections?.openQuestions || child.sections?.unresolvedQuestions || []), 8),
    notableShifts: uniqueStrings(children.filter((child) => (child.sections?.dominantThemes || []).length > 0).map((child) => `${child.dateKey}: ${(child.sections.dominantThemes || []).slice(0, 3).join(", ")}`), 8),
    persistentThemes: themes,
    importantDecisions: uniqueStrings(children.flatMap((child) => child.sections?.decisionsMade || child.sections?.importantDecisions || []), 8),
    majorAccomplishments: uniqueStrings(children.flatMap((child) => child.sections?.milestones || child.sections?.majorAccomplishments || []), 8),
    turningPoints: uniqueStrings(children.flatMap((child) => child.sections?.milestones || child.sections?.turningPoints || []), 8),
    longTermEvolution: uniqueStrings(children.map((child) => child.narrative), 8),
    majorInitiatives: uniqueStrings(children.flatMap((child) => child.sections?.projectMovement || child.sections?.projectsWorkedOn || []), 8),
    historicalPhases: uniqueStrings(children.map((child) => child.dateKey), 12),
    strategicChanges: uniqueStrings(children.flatMap((child) => child.sections?.importantDecisions || child.sections?.decisionsMade || []), 8),
    enduringThemes: themes,
    largestMilestones: uniqueStrings(children.flatMap((child) => child.sections?.majorMilestones || child.sections?.milestones || []), 8)
  };
}

function parentNarrative(tier, dateKey, children, sections) {
  const label = tier[0].toUpperCase() + tier.slice(1);
  const childLabel = children.length === 1 ? "summary" : "summaries";
  const themeText = sections.recurringThemes.length ? ` Recurring themes: ${sections.recurringThemes.join(", ")}.` : "";
  return `${label} ${dateKey}: Chronos derived this summary from ${children.length} lower-level ${childLabel}, covering ${children.reduce((sum, child) => sum + (child.evidenceCount || 0), 0)} evidence record(s).${themeText}`.trim();
}

function buildParentSummary(tier, dateKey, childTier, children) {
  const sorted = [...children].sort((a, b) => a.periodStart.localeCompare(b.periodStart) || a.summaryId.localeCompare(b.summaryId));
  const bounds = periodBounds(tier, dateKey);
  const sections = summarizeParentSections(sorted);
  const childSummaryIds = sorted.map((child) => child.summaryId);
  const sourceHash = stableHash({
    tier,
    version: CHRONOS_SUMMARY_VERSION,
    children: sorted.map((child) => ({ id: child.summaryId, hash: child.sourceHash }))
  });
  return cleanFirestoreValue({
    summaryId: `${tier}_${dateKey}`,
    chronosSummary: true,
    chronosVersion: CHRONOS_SUMMARY_VERSION,
    tier,
    dateKey,
    periodStart: bounds.start,
    periodEnd: bounds.end,
    firstTimestamp: sorted[0].firstTimestamp,
    lastTimestamp: sorted[sorted.length - 1].lastTimestamp,
    evidenceCount: sorted.reduce((sum, child) => sum + (child.evidenceCount || 0), 0),
    conversationCount: sorted.reduce((sum, child) => sum + (child.conversationCount || 0), 0),
    artifactCount: sorted.reduce((sum, child) => sum + (child.artifactCount || 0), 0),
    messageCount: sorted.reduce((sum, child) => sum + (child.messageCount || 0), 0),
    participatingProjects: uniqueStrings(sorted.flatMap((child) => child.participatingProjects || []), 20),
    confidence: sorted.length ? Math.round((sorted.reduce((sum, child) => sum + (child.confidence || 0), 0) / sorted.length) * 100) / 100 : 0,
    narrative: parentNarrative(tier, dateKey, sorted, sections),
    sections,
    childSummaryIds,
    derivedFrom: { tier: childTier, summaryIds: childSummaryIds },
    sourceHash,
    status: "complete"
  });
}

function groupBy(items, keyFn) {
  const groups = new Map();
  for (const item of items) {
    const key = keyFn(item);
    if (!key) continue;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(item);
  }
  return groups;
}

function buildChronosHierarchy(records) {
  const evidence = records
    .map(normalizeEvidenceRecord)
    .filter(Boolean)
    .sort((a, b) => a.timestampMs - b.timestampMs || a.evidenceId.localeCompare(b.evidenceId));

  const dayGroups = groupBy(evidence, (record) => record.keys.day);
  const daily = [...dayGroups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([dateKey, group]) => buildDailySummary(dateKey, group));

  const weekGroups = groupBy(daily, (summary) => getPeriodKeys(toMs(summary.firstTimestamp)).week);
  const weekly = [...weekGroups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([dateKey, group]) => buildParentSummary("week", dateKey, "day", group));

  const monthGroups = groupBy(weekly, (summary) => getPeriodKeys(toMs(summary.firstTimestamp)).month);
  const monthly = [...monthGroups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([dateKey, group]) => buildParentSummary("month", dateKey, "week", group));

  const yearGroups = groupBy(monthly, (summary) => getPeriodKeys(toMs(summary.firstTimestamp)).year);
  const yearly = [...yearGroups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([dateKey, group]) => buildParentSummary("year", dateKey, "month", group));

  return {
    evidence,
    levels: { day: daily, week: weekly, month: monthly, year: yearly },
    summaries: [...daily, ...weekly, ...monthly, ...yearly],
    counts: {
      evidence: evidence.length,
      day: daily.length,
      week: weekly.length,
      month: monthly.length,
      year: yearly.length
    }
  };
}

async function readEvidenceRecords(projectBase) {
  const artifactRecords = await readProjectArtifacts(projectBase);
  const scanSnap = await projectBase.collection("scanResults").get();
  const selection = selectArtifactFirstRecords(
    artifactRecords,
    scanSnap.docs.map((doc) => ({ id: doc.id, data: doc.data() }))
  );
  await recordCompatibilityUsage(projectBase, "chronos_summary", selection);
  return selection;
}

async function commitBatches(db, operations) {
  return writeBatchesBySize(db, operations);
}

async function writeChronosSummaries(projectBase, hierarchy, options = {}) {
  const force = options.force === true;
  const db = getFirestore();
  const col = projectBase.collection("temporalSummaries");
  const existingSnap = await col.get();
  const existing = new Map(existingSnap.docs.map((doc) => [doc.id, { ref: doc.ref, data: doc.data() }]));
  const generatedIds = new Set(hierarchy.summaries.map((summary) => summary.summaryId));
  const operations = [];
  let written = 0;
  let skipped = 0;
  let deleted = 0;

  for (const summary of hierarchy.summaries) {
    const found = existing.get(summary.summaryId);
    if (!force && found?.data?.chronosSummary === true && found.data.sourceHash === summary.sourceHash) {
      skipped++;
      continue;
    }
    const ref = col.doc(summary.summaryId);
    operations.push({
      type: "set",
      ref,
      data: {
        ...summary,
        generatedAt: found?.data?.generatedAt || FieldValue.serverTimestamp(),
        updatedAt: FieldValue.serverTimestamp()
      },
      options: { merge: false }
    });
    written++;
  }

  for (const [id, found] of existing.entries()) {
    if (
      found.data?.chronosSummary === true &&
      SUMMARY_TIERS.includes(found.data.tier) &&
      !generatedIds.has(id)
    ) {
      operations.push({ type: "delete", ref: found.ref });
      deleted++;
    }
  }

  if (operations.length > 0) await commitBatches(db, operations);
  return { written, skipped, deleted };
}

async function generateChronosSummaries({ userId, projectId, force = false, reason = "manual" }) {
  const projectBase = getFirestore()
    .collection("users").doc(userId)
    .collection("projects").doc(projectId);
  const stateRef = projectBase.collection("state").doc("chronosSummaryGeneration");
  // Authoritative lifecycle: BUILDING is observable while the hierarchy is
  // being (re)generated, so the UI never mistakes an in-flight build for a
  // completed case.
  await stateRef.set({
    status: "building",
    reason,
    updatedAt: FieldValue.serverTimestamp()
  }, { merge: true });
  try {
    const { records, readPath } = await readEvidenceRecords(projectBase);
    const hierarchy = buildChronosHierarchy(records);
    const writeResult = await writeChronosSummaries(projectBase, hierarchy, { force });

    await stateRef.set({
      status: "complete",
      chronosVersion: CHRONOS_SUMMARY_VERSION,
      readPath,
      reason,
      counts: hierarchy.counts,
      writeResult,
      completedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });

    return {
      readPath,
      counts: hierarchy.counts,
      writeResult
    };
  } catch (error) {
    await stateRef.set({
      status: "failed",
      failureMessage: String(error?.message || error).slice(0, 300),
      failedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true }).catch(() => {});
    throw error;
  }
}

async function enqueueChronosSummaryJob(projectBase, { sourceId = "project", attempt = 1, reason = "source_text_extracted", validationFailure = null } = {}) {
  const jobId = `summary_${String(sourceId || "project").replace(/[\/#[\]?]/g, "_")}_a${Number(attempt)}`;
  await projectBase.collection("chronosJobs").doc(jobId).create({
    jobId,
    jobType: "chronos_summary_generation",
    sourceId,
    attempt,
    reason,
    validationFailure: validationFailure || null,
    status: "queued",
    queuedAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    schemaVersion: 1
  }).catch((error) => {
    if (error.code !== 6 && error.code !== "already-exists") throw error;
  });
  return jobId;
}

async function claimChronosJob(jobRef) {
  const db = getFirestore();
  return db.runTransaction(async (transaction) => {
    const snapshot = await transaction.get(jobRef);
    if (!snapshot.exists || snapshot.data()?.status !== "queued") return null;
    const data = snapshot.data();
    transaction.set(jobRef, {
      status: "running",
      startedAt: FieldValue.serverTimestamp(),
      leaseExpiresAt: new Date(Date.now() + CHRONOS_LEASE_MS),
      updatedAt: FieldValue.serverTimestamp()
    }, { merge: true });
    return data;
  });
}

async function handleChronosSummaryJob(event) {
  const after = event.data?.after;
  const data = after?.data();
  if (!data || !["chronos_summary_generation", "chronos_rebuild"].includes(data.jobType)) return;
  if (data.status !== "queued") return;

  const jobRef = after.ref;
  const { userId, projectId } = event.params;
  const claimed = await claimChronosJob(jobRef);
  if (!claimed) return;
  const attempt = Number(claimed.attempt || 1);
  const sourceId = claimed.sourceId;
  const projectBase = getFirestore().collection("users").doc(userId).collection("projects").doc(projectId);

    let terminalWritten = false;
    let terminalStatus = null;
    try {
        if (claimed.jobType === "chronos_rebuild") {
            const sourceSnapshot = await projectBase.collection("sources").doc(sourceId).get();
            if (!sourceSnapshot.exists) {
                throw Object.assign(new Error("Chronos source is missing."), { chronosCategory: "SOURCE_NOT_READY" });
            }
            const result = await require("./chronosMapper").runChronosBuild({
                userId,
                projectId,
                sourceId,
                sourceData: sourceSnapshot.data(),
                attempt,
                jobId: claimed.jobId,
                validationFailure: claimed.validationFailure
            });
            await jobRef.set({
                status: "complete",
                result: { sourceId, attempt, summaryJobId: result.summaryJobId },
                completedAt: FieldValue.serverTimestamp(),
                leaseExpiresAt: FieldValue.delete(),
                updatedAt: FieldValue.serverTimestamp()
            }, { merge: true });
            terminalWritten = true;
            terminalStatus = "complete";
            return;
        }
        if (claimed.validationFailure === "SUMMARY_WRITE_FAILED") {
            throw Object.assign(new Error("Controlled summary write failure."), { chronosCategory: "SUMMARY_WRITE_FAILED" });
        }
        const result = await generateChronosSummaries({
            userId,
            projectId,
            reason: claimed.reason || "chronos_job"
        });
        // After ingestion and temporal summaries complete, generate the
        // case-level agent decisions (Lestrade / Wiggins / Mycroft). Guarded:
        // a decision failure must never fail the summary job.
        try {
            await require("./caseLevelDecisions").generateCaseLevelDecisions({ userId, projectId });
        } catch (decisionError) {
            logger.warn("CASE_LEVEL_DECISIONS_FAILED", {
                userId,
                projectId,
                error: decisionError.message
            });
        }
        const signalSnapshot = await projectBase.collection("sourceSignals").doc(sourceId).get();
        const signal = signalSnapshot.data() || {};
        const unresolved = Number(signal.chronosCounts?.unresolvedFragments || 0);
        const millis = (value) => typeof value?.toMillis === "function"
            ? value.toMillis()
            : Number(value?.seconds || 0) * 1000;
        const queuedAtMs = millis(signal.chronosQueuedAt);
        const startedAtMs = millis(signal.chronosStartedAt);
        const telemetryDurations = {
            queuedDurationMs: queuedAtMs && startedAtMs ? startedAtMs - queuedAtMs : undefined,
            processingDurationMs: startedAtMs ? Date.now() - startedAtMs : undefined
        };
        const warningCategories = [];
        if (unresolved > 0) warningCategories.push("MISSING_TIMESTAMPS");
        if (result.counts.evidence > 0 && result.counts.day === 0) warningCategories.push("PARTIAL_SUMMARY_COVERAGE");
        await jobRef.set({
            status: "complete",
            result,
            warningCategories,
            completedAt: FieldValue.serverTimestamp(),
            leaseExpiresAt: FieldValue.delete(),
            updatedAt: FieldValue.serverTimestamp()
        }, { merge: true });
        terminalWritten = true;
        terminalStatus = "complete";
        const completed = await completeChronos({
            userId,
            projectId,
            sourceId,
            attempt,
            warnings: warningCategories,
            counts: result.counts,
            jobId: claimed.jobId
        });
        if (!completed.applied && completed.reason === "attempt_mismatch") {
            const signalReload = await projectBase.collection("sourceSignals").doc(sourceId).get();
            const currentAttempt = Number(signalReload.data()?.chronosAttempt || 0);
            if (currentAttempt > 0) {
                const retryComplete = await completeChronos({
                    userId,
                    projectId,
                    sourceId,
                    attempt: currentAttempt,
                    warnings: warningCategories,
                    counts: result.counts,
                    jobId: claimed.jobId
                });
                if (retryComplete.applied) {
                    terminalStatus = "complete_with_current_attempt";
                    await recordLifecycleTelemetry(
                        projectBase,
                        warningCategories.length ? "completed_with_warnings" : "completed",
                        telemetryDurations
                    );
                }
            }
            logger.warn("CHRONOS_COMPLETE_ATTEMPT_MISMATCH", { claimedAttempt: attempt, currentAttempt, reason: completed.reason });
        } else if (completed.applied) {
            await recordLifecycleTelemetry(
                projectBase,
                warningCategories.length ? "completed_with_warnings" : "completed",
                telemetryDurations
            );
            if (attempt > 1) await recordLifecycleTelemetry(projectBase, "retry_successes");
        }
        logger.info("CHRONOS_SUMMARY_JOB_COMPLETE", { jobId: claimed.jobId, attempt, counts: result.counts, warningCount: warningCategories.length, terminalApplied: completed.applied, terminalReason: completed.reason });
        try {
            const { recordAgentDecision } = require("./agentDecisions");
            await recordAgentDecision({
                db: getFirestore(),
                userId,
                projectId,
                input: {
                    agent: "chronos",
                    taskId: null,
                    decision: "CHRONOS_SUMMARY_COMPLETED",
                    action: "Chronos summary completed",
                    status: warningCategories.length ? "complete_with_warnings" : "complete",
                    confidence: null,
                    evidenceIds: [],
                    reasonCodes: warningCategories.length ? warningCategories : ["SUMMARY_GENERATED"],
                    summary: `Temporal summary generated for ${sourceId}: ${result.counts.evidence || 0} evidence items across ${result.counts.day || 0} days.`,
                    metadata: {
                        sourceId,
                        attempt,
                        jobId: claimed.jobId,
                        counts: result.counts,
                        warningCategories,
                        terminalApplied: completed.applied,
                        terminalReason: completed.reason
                    }
                }
            });
        } catch (err) {
            logger.warn("CHRONOS_SUMMARY_DECISION_FAILED", { jobId: claimed.jobId, error: err.message });
        }
    } catch (error) {
        terminalWritten = false;
        terminalStatus = null;
        const category = classifyChronosError(error, data.jobType === "chronos_rebuild" ? "TRIGGER_FAILED" : "SUMMARY_WRITE_FAILED");
        await jobRef.set({
            status: "failed",
            errorCategory: category,
            failedAt: FieldValue.serverTimestamp(),
            leaseExpiresAt: FieldValue.delete(),
            updatedAt: FieldValue.serverTimestamp()
        }, { merge: true });
        await failChronos({
            userId,
            projectId,
            sourceId,
            attempt,
            category,
            diagnosticCode: error.code || category
        }).catch(() => null);
        await recordLifecycleTelemetry(projectBase, "failed", { failureCategory: category }).catch(() => null);
        if (attempt > 1) await recordLifecycleTelemetry(projectBase, "retry_failures").catch(() => null);
        logger.error("CHRONOS_SUMMARY_JOB_FAILED", { jobId: claimed.jobId, attempt, category });
    } finally {
        if (!terminalWritten) {
            try {
                const signalSnap = await projectBase.collection("sourceSignals").doc(sourceId).get();
                const sig = signalSnap.data() || {};
                const currentChronosStatus = String(sig.chronosStatus || sig.status || "").toLowerCase();
                if (currentChronosStatus === "building" || currentChronosStatus === "queued") {
                    const artifactsExist = sig.chronosCounts?.artifacts > 0;
                    if (artifactsExist) {
                        await completeChronos({
                            userId, projectId, sourceId,
                            attempt: Number(sig.chronosAttempt || attempt),
                            warnings: ["PARTIAL_SUMMARY_COVERAGE"],
                            counts: sig.chronosCounts || {},
                            jobId: claimed.jobId
                        }).catch(async () => {
                            await projectBase.collection("sourceSignals").doc(sourceId).set({
                                chronosStatus: "complete_with_warnings",
                                status: "complete_with_warnings",
                                chronosUpdatedAt: FieldValue.serverTimestamp(),
                                updatedAt: FieldValue.serverTimestamp()
                            }, { merge: true }).catch(() => null);
                        });
                    } else {
                        await failChronos({
                            userId, projectId, sourceId,
                            attempt: Number(sig.chronosAttempt || attempt),
                            category: "UNKNOWN_INTERNAL_FAILURE",
                            diagnosticCode: "finally_guard_fallback"
                        }).catch(() => null);
                    }
                }
            } catch (guardError) {
                logger.error("CHRONOS_TERMINAL_GUARD_FAILED", { sourceId, error: String(guardError) });
            }
        }
    }
}

exports.onChronosSummaryJobWritten = onDocumentWritten("users/{userId}/projects/{projectId}/chronosJobs/{jobId}", handleChronosSummaryJob);

module.exports = {
  CHRONOS_SUMMARY_VERSION,
  SUMMARY_TIERS,
  toMs,
  stableHash,
  getPeriodKeys,
  periodBounds,
  getChronosTimestampInfo,
  normalizeEvidenceRecord,
  readEvidenceRecords,
  buildDailySummary,
  buildParentSummary,
  buildChronosHierarchy,
  writeChronosSummaries,
  generateChronosSummaries,
  enqueueChronosSummaryJob,
  claimChronosJob,
  handleChronosSummaryJob,
  onChronosSummaryJobWritten: exports.onChronosSummaryJobWritten
};
