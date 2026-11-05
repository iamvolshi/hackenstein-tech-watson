/**
 * WIGGINS — Evidence Association Specialist
 *
 * Wiggins is a deterministic evidence-association worker responsible for:
 *   - Identifying speakers, threads, and reply patterns in evidence content
 *   - Extracting temporal anchors (dates, timestamps, section headings)
 *   - Finding cross-references (file paths, URLs)
 *   - Grouping related evidence by structural similarity
 *   - Detecting structural contradictions across evidence items
 *   - Identifying missing sequences in conversation flow
 *   - Investigating ERIE-driven epistemic gaps (known unknowns) by searching
 *     existing canonical evidence through the bounded retrieval path. The
 *     investigation never writes into ERIE: it references canonical evidence
 *     and records its operational decision; ERIE evaluates what evidence
 *     establishes.
 *
 * Wiggins never:
 *   - Calls models directly
 *   - Produces narrative or final-answer prose
 *   - Assesses evidence integrity (that is Lestrade's role)
 *   - Reconstructs timelines (that is WATSON's role)
 *   - Answers users directly
 *   - Mutates ERIE projections or declares canonical truth
 *
 * Lifecycle:
 *   receiveTask -> claim -> load evidence -> assess structures ->
 *   write finding -> write decision -> emit telemetry -> complete task
 *   (ERIE-driven tasks: claim -> bounded search -> classify -> decision)
 */

const { getFirestore, FieldValue, Timestamp } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { claimTask, updateTaskStatus, listPendingTasks } = require("./taskManager");
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID
} = require("./specialistIdentity");

/* ------------------------------------------------------------------ */
/*  Constants                                                          */
/* ------------------------------------------------------------------ */

const WORKER_ID = EVIDENCE_ASSOCIATION_SPECIALIST_ID;

// Relationship phrases the agent uses to search for evidence of a
// relationship whose object ERIE has left unresolved (known unknown).
const RELATION_SEARCH_PHRASES = Object.freeze({
  works_for: [
    "works for", "works at", "works with", "works as", "is employed by",
    "employed at", "employed by", "employer is", "hired by", "joined",
    "started at", "is at", "on the team at", "on the staff of", "took a job at"
  ],
  selected: [
    "selected", "chose", "chosen", "picked", "chose to go with",
    "decided on", "went with", "opted for"
  ],
  rejected: [
    "rejected", "turned down", "declined", "passed on", "said no to",
    "did not choose", "did not select"
  ]
});

const RELATION_DEFAULT_PHRASES = ["works for", "works at", "selected", "chose", "rejected"];

// Candidate tokens that cannot be a value object.
const CANDIDATE_STOPWORDS = new Set([
  "the", "a", "an", "i", "you", "he", "she", "we", "they", "it",
  "to", "of", "for", "at", "and", "or", "but", "as", "this", "that",
  "if", "then", "so", "with", "on", "in", "by", "my", "his", "her",
  "their", "our", "your", "is", "was", "were", "are", "not", "no",
  "who", "what", "when", "where", "which"
]);

const SUPPORTED_TASK_TYPES = [
  "conversation_structure_search",
  "timeline_anchor_search",
  "project_relationship_scan",
  "session_relationship_scan",
  "structure_scan",
  "relationship_discovery"
];

/* ------------------------------------------------------------------ */
/*  ERIE-driven investigation (relationship_discovery)                  */
/* ------------------------------------------------------------------ */

function escapeRegExp(text) {
  return String(text || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * PURE: extract candidate value tokens from a window of text by locating
 * relationship phrases after the subject. Never infers: only a token that
 * follows a phrase in the window text is a candidate.
 */
function extractRelationCandidates(windowText, subject, phrases) {
  const text = String(windowText || "");
  const subjectToken = String(subject || "").trim().toLowerCase();
  if (!text || !subjectToken) return [];
  const candidates = [];
  for (const phrase of phrases || []) {
    const pattern = new RegExp(`\\b${escapeRegExp(phrase)}\\s+([A-Za-z][A-Za-z0-9._&'-]{1,40})`, "gi");
    let match;
    while ((match = pattern.exec(text)) !== null) {
      const raw = match[1].replace(/[.,;:!?'")]+$/g, "");
      const normalized = raw.toLowerCase();
      if (!raw || normalized === subjectToken) continue;
      if (CANDIDATE_STOPWORDS.has(normalized)) continue;
      if (!candidates.includes(normalized)) candidates.push(normalized);
      if (candidates.length >= 8) break;
    }
    if (candidates.length >= 8) break;
  }
  return candidates;
}

/**
 * PURE: classify a bounded evidence search against a known unknown.
 * Result states follow the investigative contract:
 *   no_evidence_found  - no windows matched; UNKNOWN remains UNKNOWN
 *   ambiguous          - windows matched but no clear candidate value
 *   evidence_found     - exactly one candidate value in matched evidence
 *   conflicting        - multiple distinct candidates in matched evidence
 * Never forces resolution; never decides which candidate is true.
 */
function classifyUnknownSearch({ subject, relation, windows = [] }) {
  const phrases = RELATION_SEARCH_PHRASES[relation] || RELATION_DEFAULT_PHRASES;
  const artifactIds = [];
  const candidates = [];
  for (const window of windows || []) {
    if (window?.artifactId && !artifactIds.includes(window.artifactId)) {
      artifactIds.push(window.artifactId);
    }
    for (const candidate of extractRelationCandidates(window?.excerpt, subject, phrases)) {
      if (!candidates.includes(candidate)) candidates.push(candidate);
    }
  }

  if (artifactIds.length === 0) {
    return { state: "no_evidence_found", candidates: [], artifactIds: [] };
  }
  if (candidates.length === 0) {
    return { state: "ambiguous", candidates: [], artifactIds };
  }
  if (candidates.length === 1) {
    return { state: "evidence_found", candidates, artifactIds };
  }
  return { state: "conflicting", candidates, artifactIds };
}

/**
 * PURE: narrow a candidate artifact surface through the Chronos temporal
 * hierarchy. The temporal context (artifact ids + day keys) is evidence-
 * derived; the day summaries' evidence membership is deterministic. Only
 * artifacts that belong to the relevant days survive narrowing.
 *
 * @param {Object} args { artifactIds, daySummaries }
 * @returns {{narrowedArtifactIds: string[], summariesMatched: number}}
 */
function narrowArtifactsByDaySummaries({ artifactIds = [], daySummaries = [] } = {}) {
  const candidateSet = new Set(artifactIds.filter(Boolean));
  const narrowed = [];
  let summariesMatched = 0;
  for (const summary of daySummaries) {
    if (!summary?.dateKey || summary.status !== "complete") continue;
    const dayEvidence = summary.evidenceIds || [];
    if (!dayEvidence.length) continue;
    summariesMatched++;
    for (const evidenceId of dayEvidence) {
      if (candidateSet.has(evidenceId) && !narrowed.includes(evidenceId)) narrowed.push(evidenceId);
    }
  }
  return { narrowedArtifactIds: narrowed, summariesMatched };
}

/**
 * BOUNDED by-id evidence read: fetch only the narrowed canonical artifacts
 * (never the full corpus list) and extract evidence windows from them.
 * Canonical artifact ids are preserved; no model calls; no ERIE writes.
 */
async function searchEvidenceForUnknownByIds({ uid, projectId, artifactIds, subject, relation }) {
  const { getFirestore } = require("firebase-admin/firestore");
  const { extractEvidenceWindows, expandQueryTerms, artifactEvidenceContent } =
    require("./ingestion/artifactSearch");
  const db = getFirestore();

  const base = expandQueryTerms(subject);
  const phrases = RELATION_SEARCH_PHRASES[relation] || RELATION_DEFAULT_PHRASES;
  const expansion = {
    ...base,
    terms: base.terms || [subject],
    expandedTerms: [...new Set([...(base.expandedTerms || []), subject])],
    phrases: [...new Set([...(base.phrases || []), ...phrases])],
    decisionTerms: [...new Set([...(base.decisionTerms || []), subject])],
    decisionPhrases: [...new Set([...(base.decisionPhrases || []), ...phrases])],
    entityTerms: [...new Set([...(base.entityTerms || []), subject])]
  };

  const windows = [];
  const inspectedArtifactIds = [];
  for (const artifactId of (artifactIds || []).slice(0, 12)) {
    try {
      const snap = await db
        .collection("users").doc(uid).collection("projects").doc(projectId)
        .collection("artifacts").doc(artifactId).get();
      if (!snap.exists) continue;
      const record = { id: snap.id, artifactId: snap.id, ...snap.data() };
      inspectedArtifactIds.push(snap.id);
      const content = artifactEvidenceContent(record);
      if (!content || content.length < 50) continue;
      const found = extractEvidenceWindows(content, expansion.expandedTerms, {
        decisionTerms: expansion.decisionTerms,
        decisionPhrases: expansion.decisionPhrases,
        contextChars: 400,
        maxWindows: 6,
        phrases: expansion.phrases
      });
      for (const w of found || []) {
        windows.push({ artifactId: snap.id, excerpt: w.excerpt, matchedTerms: w.matchedTerms, score: w.score });
      }
    } catch (_) {
      // A missing artifact must not fail the investigation.
    }
  }

  const classification = classifyUnknownSearch({ subject, relation, windows });
  return { ...classification, searchedCount: 0, inspectedArtifactIds };
}

/**
 * Search existing canonical evidence through the bounded retrieval path and
 * classify the result. No model calls; no ERIE writes; no truth declaration.
 */
async function searchEvidenceForUnknown({ uid, projectId, subject, relation }) {
  const { searchArtifacts, extractEvidenceWindows, expandQueryTerms, artifactEvidenceContent } =
    require("./ingestion/artifactSearch");

  const base = expandQueryTerms(subject);
  const phrases = RELATION_SEARCH_PHRASES[relation] || RELATION_DEFAULT_PHRASES;
  const expansion = {
    ...base,
    terms: base.terms || [subject],
    expandedTerms: [...new Set([...(base.expandedTerms || []), subject])],
    phrases: [...new Set([...(base.phrases || []), ...phrases])],
    decisionTerms: [...new Set([...(base.decisionTerms || []), subject])],
    decisionPhrases: [...new Set([...(base.decisionPhrases || []), ...phrases])],
    entityTerms: [...new Set([...(base.entityTerms || []), subject])]
  };

  const { artifacts = [], searchedCount = 0 } = await searchArtifacts({
    uid,
    projectId,
    query: subject,
    expandedQuery: expansion,
    maxResults: 6,
    maxContentPerArtifact: 4000
  });

  const windows = [];
  const inspectedArtifactIds = [];
  for (const artifact of artifacts) {
    if (!artifact?.id) continue;
    inspectedArtifactIds.push(artifact.id);
    const content = artifactEvidenceContent(artifact);
    if (!content || content.length < 50) continue;
    const found = extractEvidenceWindows(content, expansion.expandedTerms, {
      decisionTerms: expansion.decisionTerms,
      decisionPhrases: expansion.decisionPhrases,
      contextChars: 400,
      maxWindows: 6,
      phrases: expansion.phrases
    });
    for (const w of found || []) {
      windows.push({ artifactId: artifact.id, excerpt: w.excerpt, matchedTerms: w.matchedTerms, score: w.score });
    }
  }

  const classification = classifyUnknownSearch({ subject, relation, windows });
  return { ...classification, searchedCount, inspectedArtifactIds };
}

/**
 * ERIE-driven investigation task handler: observe an unresolved relationship
 * (known unknown), search existing canonical evidence, classify the result,
 * and record the operational decision. NEVER writes into ERIE.
 */
async function runErieUnknownInvestigation(investigationId, task, tel) {
  const metadata = task.metadata || {};
  const subject = metadata.subjectNoun;
  const relation = metadata.relation;
  const opportunityId = metadata.opportunityId;
  const uid = metadata.uid;
  const projectId = metadata.projectId;

  if (!subject || !relation || !uid || !projectId || !opportunityId) {
    tel.emit("TASK_FAILED", "incomplete erie opportunity metadata");
    await updateTaskStatus(investigationId, task.taskId, "failed", {
      errorLog: "Incomplete ERIE opportunity metadata."
    });
    return { status: "failed", error: "incomplete erie opportunity metadata" };
  }

  const startedAt = Date.now();
  tel.emit("ERIE_OPPORTUNITY_RECEIVED", `${subject} ${relation} ______ (${opportunityId})`);

  // Temporal narrowing: when the opportunity carries defensible, evidence-
  // derived temporal context (artifact timestamps -> Chronos day keys), the
  // relevant DAY summaries narrow the candidate evidence surface BEFORE any
  // broad artifact search. No summary match safely falls back to the
  // existing bounded retrieval path. Temporal context is never invented.
  const temporalContext = metadata.temporalContext || null;
  const temporalNarrowing = {
    used: false,
    dayKeys: [],
    summariesRead: 0,
    summariesMatched: 0,
    narrowedArtifactIds: []
  };

  let result;
  try {
    if (temporalContext?.artifactIds?.length && temporalContext.dayKeys?.length) {
      const { getFirestore } = require("firebase-admin/firestore");
      const db = getFirestore();
      const daySummaries = [];
      for (const dayKey of temporalContext.dayKeys.slice(0, 7)) {
        try {
          const snap = await db
            .collection("users").doc(uid).collection("projects").doc(projectId)
            .collection("temporalSummaries").doc(`day_${dayKey}`).get();
          if (snap.exists) daySummaries.push(snap.data());
        } catch (_) {}
      }
      temporalNarrowing.dayKeys = temporalContext.dayKeys;
      temporalNarrowing.summariesRead = daySummaries.length;
      const narrowed = narrowArtifactsByDaySummaries({
        artifactIds: temporalContext.artifactIds,
        daySummaries
      });
      temporalNarrowing.summariesMatched = narrowed.summariesMatched;
      temporalNarrowing.narrowedArtifactIds = narrowed.narrowedArtifactIds;
      if (narrowed.narrowedArtifactIds.length) {
        temporalNarrowing.used = true;
        tel.emit("TEMPORAL_NARROWING",
          `days=${temporalContext.dayKeys.length} summaries=${daySummaries.length} narrowed=${narrowed.narrowedArtifactIds.length}`);
        result = await searchEvidenceForUnknownByIds({
          uid,
          projectId,
          artifactIds: narrowed.narrowedArtifactIds,
          subject,
          relation
        });
      }
    }
    if (!result) {
      tel.emit("TEMPORAL_NARROWING_UNAVAILABLE", temporalContext ? "no day summary match" : "no temporal context");
      result = await searchEvidenceForUnknown({ uid, projectId, subject, relation });
    }
  } catch (err) {
    tel.emit("TASK_FAILED", err.message);
    await updateTaskStatus(investigationId, task.taskId, "failed", {
      errorLog: `Evidence search failed: ${err.message}`
    });
    return { status: "failed", error: err.message };
  }

  tel.emit("EVIDENCE_SEARCH_COMPLETE",
    `searched=${result.searchedCount} inspected=${result.inspectedArtifactIds.length} windows=${result.artifactIds.length}`);
  tel.emit("RESULT_CLASSIFIED", `${result.state}${result.candidates.length ? ` candidates=${result.candidates.join(", ")}` : ""}`);

  const durationMs = Date.now() - startedAt;
  const summaryByState = {
    no_evidence_found: `Investigated unresolved ${relation} for ${subject}; no resolving evidence found.`,
    ambiguous: `Investigated unresolved ${relation} for ${subject}; matched evidence is ambiguous.`,
    evidence_found: `Investigated unresolved ${relation} for ${subject}; supporting evidence found: ${result.candidates[0]}.`,
    conflicting: `Investigated unresolved ${relation} for ${subject}; evidence supports multiple candidates: ${result.candidates.join(", ")}.`
  };

  let decisionRef = null;
  try {
    const { recordAgentDecision } = require("./agentDecisions");
    const stored = await recordAgentDecision({
      db: getFirestore(),
      investigationId,
      docId: `47_${task.taskId}`,
      input: {
        agent: WORKER_ID,
        taskId: task.taskId,
        decision: "ERIE_UNKNOWN_INVESTIGATED",
        action: `Investigated unresolved ${relation} for ${subject} across existing canonical evidence`,
        status: "complete",
        confidence: result.state === "evidence_found" ? 0.6 : result.state === "conflicting" ? 0.4 : 0.2,
        evidenceIds: result.artifactIds,
        artifactIds: result.artifactIds,
        reasonCodes: stableUnique([
          "ERIE_KNOWN_UNKNOWN",
          `ERIE_SEARCH_${result.state.toUpperCase()}`,
          ...result.candidates.map((c) => `CANDIDATE_${c.replace(/[^A-Za-z0-9]/g, "_").toUpperCase()}`)
        ]),
        summary: summaryByState[result.state],
        rationale: `Searched ${result.searchedCount} canonical artifacts; inspected ${result.inspectedArtifactIds.length}; evidence windows matched in ${result.artifactIds.length}. Result is honest: ${result.state === "no_evidence_found" ? "the unknown remains unknown" : `${result.state}`}. No truth is declared by the agent.`,
        metadata: {
          opportunityId,
          erieProjectionId: metadata.erieProjectionId,
          source: "erie",
          resultState: result.state,
          candidateCount: result.candidates.length,
          artifactsInspected: result.inspectedArtifactIds.length,
          searchedCount: result.searchedCount,
          temporalNarrowing,
          durationMs
        }
      }
    });
    decisionRef = stored;
  } catch (err) {
    tel.emit("DECISION_WRITE_FAILED", err.message);
  }

  tel.emit("TASK_COMPLETE", `decision=${decisionRef?.id || "none"} result=${result.state}`);

  try {
    await updateTaskStatus(investigationId, task.taskId, "complete", {
      decisionId: decisionRef?.id || null,
      result: {
        state: result.state,
        opportunityId,
        erieProjectionId: metadata.erieProjectionId,
        candidates: result.candidates,
        artifactIds: result.artifactIds,
        searchedCount: result.searchedCount,
        inspectedArtifactIds: result.inspectedArtifactIds,
        temporalNarrowing
      }
    });
  } catch (err) {
    tel.emit("TASK_STATUS_UPDATE_FAILED", err.message);
  }

  return {
    status: "complete",
    decisionId: decisionRef?.id || null,
    result: {
      state: result.state,
      candidates: result.candidates,
      artifactIds: result.artifactIds,
      searchedCount: result.searchedCount,
      temporalNarrowing
    }
  };
}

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
/*  Content pattern extraction                                          */
/* ------------------------------------------------------------------ */

const DATE_PATTERN = /\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b/g;
const TIME_PATTERN = /\b\d{1,2}:\d{2}(?::\d{2})?(?=\s*(?:AM|PM|am|pm)?\b)/g;
const SPEAKER_PATTERN = /^(?:\*\*)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s*(?:\*\*)?:\s*(?:\*\*)?\s/gm;
const THREAD_PATTERN = /^(>|[||])\s*.+/gm;
const REPLY_PATTERN = /\b(?:in reply to|re:|fw:|forwarded|originally posted)\b/i;
const FILE_REF_PATTERN = /(?:[A-Z]:\\(?:[^\s\\]+\\)*[^\s\\]+|file:\/\/\/\S+|\b\w+\.\w{2,4})\b/g;
const SECTION_PATTERN = /^#{1,4}\s+.+$/gm;
const CODE_BLOCK_PATTERN = /```[\s\S]*?```/g;
const URL_PATTERN = /https?:\/\/[^\s]+/g;

function analyzeConversationStructure(content) {
  if (!content) return { threadCount: 0, speakerCount: 0, replyMarkers: false, hasCodeBlocks: false };
  const replies = content.match(REPLY_PATTERN);
  const threads = content.match(THREAD_PATTERN);
  const speakers = new Set();
  let match;
  while ((match = SPEAKER_PATTERN.exec(content)) !== null) speakers.add(match[1].trim());
  const codeBlocks = content.match(CODE_BLOCK_PATTERN);
  return {
    threadCount: threads ? threads.length : 0,
    speakerCount: speakers.size,
    speakers: [...speakers].slice(0, 10),
    replyMarkers: replies ? replies.length > 0 : false,
    replyCount: replies ? replies.length : 0,
    hasCodeBlocks: codeBlocks ? codeBlocks.length > 0 : false,
    codeBlockCount: codeBlocks ? codeBlocks.length : 0
  };
}

function extractTimelineAnchors(content) {
  if (!content) return { dates: [], timestamps: [], sections: [] };
  const dates = [...new Set(content.match(DATE_PATTERN) || [])].sort();
  const timestamps = [...new Set(content.match(TIME_PATTERN) || [])].sort();
  const sections = [...new Set(content.match(SECTION_PATTERN) || [])].slice(0, 20).map((s) => s.replace(/^#+\s*/, ""));
  return { dates, timestamps, sections };
}

function findCrossReferences(content) {
  if (!content) return { fileRefs: [], urls: [] };
  const fileRefs = [...new Set(content.match(FILE_REF_PATTERN) || [])].filter((r) => r.length > 10).slice(0, 20);
  const urls = [...new Set(content.match(URL_PATTERN) || [])].slice(0, 10);
  return { fileRefs, urls };
}

/* ------------------------------------------------------------------ */
/*  Per-evidence structure analysis                                    */
/* ------------------------------------------------------------------ */

function analyzeSingleEvidence(evidenceDoc) {
  const evidenceId = explicitId(evidenceDoc, ["evidenceId", "id"]);
  const sourceId = explicitId(evidenceDoc, ["sourceId"]);
  const content = evidenceDoc.extractedContent || evidenceDoc.contentPreview || "";
  const fileName = evidenceDoc.fileName || null;
  const charCount = content.length;

  const conversation = analyzeConversationStructure(content);
  const timeline = extractTimelineAnchors(content);
  const crossReferences = findCrossReferences(content);

  const findings = [];

  if (conversation.speakerCount > 0) {
    addFinding(findings, evidenceId, sourceId, "SPEAKERS_IDENTIFIED",
      `${conversation.speakerCount} speaker(s) detected: ${conversation.speakers.join(", ")}`,
      Math.min(0.5 + conversation.speakerCount * 0.1, 1));
  }
  if (conversation.threadCount > 0) {
    addFinding(findings, evidenceId, sourceId, "THREAD_DETECTED",
      `${conversation.threadCount} thread marker(s) found`,
      Math.min(0.4 + conversation.threadCount * 0.1, 1));
  }
  if (conversation.replyCount > 0) {
    addFinding(findings, evidenceId, sourceId, "REPLY_CHAIN_FOUND",
      `${conversation.replyCount} reply marker(s) detected`,
      0.7);
  }
  if (conversation.hasCodeBlocks) {
    addFinding(findings, evidenceId, sourceId, "CODE_BLOCKS_PRESENT",
      `${conversation.codeBlockCount} code block(s) found`,
      0.6);
  }
  if (timeline.dates.length > 0) {
    addFinding(findings, evidenceId, sourceId, "DATES_EXTRACTED",
      `${timeline.dates.length} date(s) found: ${timeline.dates.join(", ")}`,
      Math.min(0.4 + timeline.dates.length * 0.05, 1));
  }
  if (timeline.timestamps.length > 0) {
    addFinding(findings, evidenceId, sourceId, "TIMESTAMPS_EXTRACTED",
      `${timeline.timestamps.length} timestamp(s) found`,
      0.6);
  }
  if (timeline.sections.length > 0) {
    addFinding(findings, evidenceId, sourceId, "SECTIONS_EXTRACTED",
      `${timeline.sections.length} section heading(s) found`,
      0.6);
  }
  if (crossReferences.fileRefs.length > 0) {
    addFinding(findings, evidenceId, sourceId, "FILE_REFERENCES_FOUND",
      `${crossReferences.fileRefs.length} file reference(s) detected`,
      0.7);
  }
  if (crossReferences.urls.length > 0) {
    addFinding(findings, evidenceId, sourceId, "URLS_FOUND",
      `${crossReferences.urls.length} URL(s) detected`,
      0.7);
  }

  let confidence = 0.2;
  confidence += conversation.speakerCount * 0.08;
  confidence += conversation.threadCount * 0.05;
  confidence += timeline.dates.length * 0.04;
  confidence += timeline.sections.length * 0.02;
  confidence += crossReferences.fileRefs.length * 0.03;
  if (conversation.hasCodeBlocks) confidence += 0.05;
  if (charCount > 100) confidence += 0.1;
  if (charCount > 1000) confidence += 0.1;
  if (charCount === 0) confidence = 0.05;
  confidence = bounded(confidence);

  return cleanFirestoreValue({
    evidenceId,
    sourceId: sourceId || null,
    fileName,
    charCount,
    conversation,
    timeline,
    crossReferences,
    confidence,
    findings
  });
}

/* ------------------------------------------------------------------ */
/*  Cross-evidence analysis                                             */
/* ------------------------------------------------------------------ */

function detectContradictionsAcrossEvidence(assessments) {
  const contradictions = [];

  for (let i = 0; i < assessments.length; i++) {
    for (let j = i + 1; j < assessments.length; j++) {
      const a = assessments[i];
      const b = assessments[j];

      if (!a.evidenceId || !b.evidenceId) continue;

      // Same speakers appearing in disconnected contexts
      const aSpeakers = a.conversation?.speakers || [];
      const bSpeakers = b.conversation?.speakers || [];
      const shared = aSpeakers.filter((s) => bSpeakers.includes(s));
      if (shared.length > 0) {
        // Check if thread continuity is broken between these evidence items
        const aHasThreads = a.conversation?.threadCount > 0;
        const bHasThreads = b.conversation?.threadCount > 0;
        if (aHasThreads !== bHasThreads) {
          contradictions.push({
            type: "SPEAKER_THREAD_MISMATCH",
            evidenceIds: stableUnique([a.evidenceId, b.evidenceId]),
            description: `Speaker(s) ${shared.join(", ")} appear in both evidence items but thread marker presence differs (${a.evidenceId}: ${aHasThreads ? "has" : "no"} threads, ${b.evidenceId}: ${bHasThreads ? "has" : "no"} threads)`
          });
        }
      }

      // Temporal anchor mismatch - different dates referenced in related evidence
      const aDates = a.timeline?.dates || [];
      const bDates = b.timeline?.dates || [];
      if (aDates.length > 0 && bDates.length > 0) {
        const allDates = stableUnique([...aDates, ...bDates]);
        const sharedDates = aDates.filter((d) => bDates.includes(d));
        if (sharedDates.length === 0 && (a.conversation?.speakers || []).length > 0 && (b.conversation?.speakers || []).length > 0) {
          contradictions.push({
            type: "DATE_RANGE_DISJOINT",
            evidenceIds: stableUnique([a.evidenceId, b.evidenceId]),
            description: `Evidence items share no common dates (${a.evidenceId}: ${aDates.join(", ")}) (${b.evidenceId}: ${bDates.join(", ")}) despite both having speaker activity`
          });
        }
      }
    }
  }

  return contradictions;
}

function detectSequenceGapsAcrossEvidence(assessments) {
  const gaps = [];

  for (let i = 0; i < assessments.length; i++) {
    for (let j = 0; j < assessments.length; j++) {
      if (i === j) continue;
      const a = assessments[i];
      const b = assessments[j];
      if (!a.evidenceId || !b.evidenceId) continue;

      // Thread continuity break: evidence A has reply markers pointing to or continuing in B, but threads don't align
      const aReplies = a.conversation?.replyCount || 0;
      const bThreads = b.conversation?.threadCount || 0;
      if (aReplies > 0 && bThreads > 0) {
        const aSpeakers = a.conversation?.speakers || [];
        const bSpeakers = b.conversation?.speakers || [];
        const sharedSpeakers = aSpeakers.filter((s) => bSpeakers.includes(s));
        if (sharedSpeakers.length === 0) {
          gaps.push({
            type: "THREAD_CONTINUITY_BREAK",
            evidenceIds: stableUnique([a.evidenceId, b.evidenceId]),
            description: `Evidence ${a.evidenceId} has ${aReplies} reply marker(s) and evidence ${b.evidenceId} has ${bThreads} thread marker(s) but no shared speakers`
          });
        }
      }
    }
  }

  // Detect if evidence with dates suggests temporal sequences but evidence between them is missing
  const datedAssessments = assessments
    .filter((a) => a.timeline?.dates && a.timeline.dates.length > 0)
    .sort((a, b) => {
      const aMin = Math.min(...a.timeline.dates.map((d) => new Date(d).getTime()).filter(Number.isFinite));
      const bMin = Math.min(...b.timeline.dates.map((d) => new Date(d).getTime()).filter(Number.isFinite));
      return aMin - bMin;
    });

  if (datedAssessments.length >= 2) {
    for (let i = 1; i < datedAssessments.length; i++) {
      const prev = datedAssessments[i - 1];
      const curr = datedAssessments[i];
      const prevDates = prev.timeline.dates.map((d) => new Date(d)).filter((d) => Number.isFinite(d.getTime()));
      const currDates = curr.timeline.dates.map((d) => new Date(d)).filter((d) => Number.isFinite(d.getTime()));
      if (prevDates.length === 0 || currDates.length === 0) continue;

      const prevMax = Math.max(...prevDates.map((d) => d.getTime()));
      const currMin = Math.min(...currDates.map((d) => d.getTime()));
      const gapDays = (currMin - prevMax) / (1000 * 60 * 60 * 24);

      if (gapDays > 1 && gapDays < 365) {
        gaps.push({
          type: "TEMPORAL_GAP",
          evidenceIds: stableUnique([prev.evidenceId, curr.evidenceId]),
          description: `~${Math.round(gapDays)} day(s) between latest date in ${prev.evidenceId} and earliest date in ${curr.evidenceId}`
        });
      }
    }
  }

  return stableUnique(gaps);
}

function groupRelatedEvidence(assessments) {
  const groups = [];
  const assigned = new Set();

  for (let i = 0; i < assessments.length; i++) {
    if (assigned.has(i)) continue;
    const group = { evidenceIds: [assessments[i].evidenceId], basis: [], sharedSpeakers: [], sharedDates: [] };

    for (let j = i + 1; j < assessments.length; j++) {
      if (assigned.has(j)) continue;
      const a = assessments[i];
      const b = assessments[j];
      if (!a.evidenceId || !b.evidenceId) continue;

      const aSpeakers = a.conversation?.speakers || [];
      const bSpeakers = b.conversation?.speakers || [];
      const shared = aSpeakers.filter((s) => bSpeakers.includes(s));
      const aDates = a.conversation?.replyCount > 0 && b.conversation?.threadCount > 0;

      if (shared.length > 0) {
        group.evidenceIds.push(b.evidenceId);
        assigned.add(j);
        if (!group.basis.includes("shared_speakers")) group.basis.push("shared_speakers");
        shared.forEach((s) => { if (!group.sharedSpeakers.includes(s)) group.sharedSpeakers.push(s); });
      }
    }

    if (group.evidenceIds.length > 1) {
      group.evidenceIds = stableUnique(group.evidenceIds);
      group.sharedSpeakers = stableUnique(group.sharedSpeakers);
      groups.push(cleanFirestoreValue({
        groupId: `group_${groups.length + 1}`,
        evidenceIds: group.evidenceIds,
        basis: group.basis,
        sharedSpeakers: group.sharedSpeakers
      }));
      assigned.add(i);
    }
  }

  return groups;
}

function computeStructureConfidence(assessments) {
  if (!assessments || assessments.length === 0) return 0;
  const avg = assessments.reduce((n, a) => n + (a.confidence || 0), 0) / assessments.length;
  return bounded(avg);
}

/* ------------------------------------------------------------------ */
/*  Format for debug logging (kept for backward compatibility)         */
/* ------------------------------------------------------------------ */

function formatStructureAnalysis(analysis) {
  if (!analysis || analysis.length === 0) return "";
  const blocks = ["=== DETERMINISTIC STRUCTURE ANALYSIS ==="];
  for (const a of analysis) {
    blocks.push(`\n--- ${a.evidenceId} (${a.fileName || "unknown"}) ---`);
    blocks.push(`Content length: ${a.charCount} chars`);
    if (a.conversation?.speakerCount > 0) {
      blocks.push(`Speakers detected: ${a.conversation.speakers.join(", ")}`);
    }
    blocks.push(`Thread markers: ${a.conversation?.threadCount || 0}`);
    blocks.push(`Reply markers: ${a.conversation?.replyCount || 0}`);
    blocks.push(`Code blocks: ${a.conversation?.codeBlockCount || 0}`);
    if (a.timeline?.dates?.length > 0) blocks.push(`Dates found: ${a.timeline.dates.join(", ")}`);
    if (a.timeline?.sections?.length > 0) blocks.push(`Sections: ${a.timeline.sections.join(" | ")}`);
    if (a.crossReferences?.fileRefs?.length > 0) blocks.push(`File references: ${a.crossReferences.fileRefs.join(", ")}`);
    if (a.crossReferences?.urls?.length > 0) blocks.push(`URLs: ${a.crossReferences.urls.join(", ")}`);
  }
  return blocks.join("\n");
}

/* ------------------------------------------------------------------ */
/*  Main deterministic entry point                                      */
/* ------------------------------------------------------------------ */

function analyzeEvidenceStructures(evidenceDocs) {
  const list = Array.isArray(evidenceDocs) ? evidenceDocs : [];
  const assessments = list.map((doc) => analyzeSingleEvidence(doc))
    .filter((a) => a.evidenceId)
    .sort((a, b) => String(a.evidenceId || "").localeCompare(String(b.evidenceId || "")));

  return analysisFromAssessments(assessments);
}

function analyzeEvidenceStructuresWithAssessments(assessments) {
  return analysisFromAssessments(assessments || []);
}

function analysisFromAssessments(assessments) {
  const contradictions = detectContradictionsAcrossEvidence(assessments);
  const missingSequences = detectSequenceGapsAcrossEvidence(assessments);
  const groups = groupRelatedEvidence(assessments);
  const confidence = computeStructureConfidence(assessments);

  const allFindings = assessments.flatMap((a) => a.findings || []);
  const allSpeakers = stableUnique(assessments.flatMap((a) => a.conversation?.speakers || []));
  const totalThreads = assessments.reduce((n, a) => n + (a.conversation?.threadCount || 0), 0);
  const totalDates = stableUnique(assessments.flatMap((a) => a.timeline?.dates || []));
  const evidenceCount = assessments.length;

  return cleanFirestoreValue({
    assessments,
    contradictions,
    missingSequences,
    groups,
    confidence,
    evidenceCount,
    totalSpeakers: allSpeakers.length,
    allSpeakers,
    totalThreads,
    totalDates,
    totalFindingCount: allFindings.length
  });
}

/* ------------------------------------------------------------------ */
/*  Firestore writers                                                   */
/* ------------------------------------------------------------------ */

async function writeFinding(investigationId, taskId, analysis, evidenceIds) {
  const ref = getFirestore()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .doc(`47_${taskId}`);

  const traceableFindings = (analysis.assessments || []).flatMap((a) => a.findings || []);

  const doc = cleanFirestoreValue({
    findingId: ref.id,
    agent: WORKER_ID,
    taskId,
    type: "structure",
    confidence: analysis.confidence || 0,
    evidenceIds: stableUnique(evidenceIds || []),
    sourceIds: stableUnique((analysis.assessments || []).map((a) => a.sourceId)),
    evidenceCount: analysis.evidenceCount || 0,
    totalSpeakers: analysis.totalSpeakers || 0,
    allSpeakers: analysis.allSpeakers || [],
    totalThreads: analysis.totalThreads || 0,
    totalDates: analysis.totalDates || [],
    hasContradictions: (analysis.contradictions || []).length > 0,
    contradictionCount: (analysis.contradictions || []).length,
    hasMissingSequences: (analysis.missingSequences || []).length > 0,
    missingSequenceCount: (analysis.missingSequences || []).length,
    groupCount: (analysis.groups || []).length,
    assessments: analysis.assessments || [],
    contradictions: analysis.contradictions || [],
    missingSequences: analysis.missingSequences || [],
    groups: analysis.groups || [],
    findings: traceableFindings,
    createdAt: FieldValue.serverTimestamp()
  });

  await ref.set(doc, { merge: true });
  return doc;
}

async function writeDecision(investigationId, taskId, analysis, evidenceIds) {
  const { recordAgentDecision } = require("./agentDecisions");

  const hasStructure = (analysis.assessments || []).some(
    (a) => (a.conversation?.speakerCount || 0) > 0 || (a.timeline?.dates || []).length > 0
  );
  const hasPartial = (analysis.assessments || []).some(
    (a) => (a.conversation?.threadCount || 0) > 0 || (a.crossReferences?.fileRefs || []).length > 0
  );
  const hasContradictionsOrGaps = (analysis.contradictions || []).length > 0 || (analysis.missingSequences || []).length > 0;

  const decision = hasStructure
    ? (hasContradictionsOrGaps ? "STRUCTURE_SUSPECTED" : "STRUCTURE_IDENTIFIED")
    : hasPartial
      ? "STRUCTURE_SUSPECTED"
      : "NO_STRUCTURE_FOUND";

  const reasonCodes = buildDecisionReasonCodes(analysis, decision);
  const contradictionCount = (analysis.contradictions || []).length;
  const gapCount = (analysis.missingSequences || []).length;
  const groupCount = (analysis.groups || []).length;
  const speakerCount = (analysis.assessments || []).reduce((n, a) => n + (a.conversation?.speakerCount || 0), 0);
  const threadCount = (analysis.assessments || []).reduce((n, a) => n + (a.conversation?.threadCount || 0), 0);

  return recordAgentDecision({
    db: getFirestore(),
    investigationId,
    docId: `47_${taskId}`,
    input: {
      agent: WORKER_ID,
      taskId,
      decision,
      action: decision === "STRUCTURE_IDENTIFIED"
        ? "Structure identified"
        : decision === "STRUCTURE_SUSPECTED"
          ? "Structure suspected"
          : "No structure found",
      status: decision === "STRUCTURE_SUSPECTED" ? "flagged" : "complete",
      confidence: analysis.confidence || 0,
      evidenceIds: stableUnique(evidenceIds || []),
      reasonCodes,
      summary: `${analysis.evidenceCount || 0} items, ${contradictionCount} contradictions, ${gapCount} gaps, ${groupCount} groups.`,
      metadata: {
        evidenceCount: analysis.evidenceCount || 0,
        contradictionCount,
        gapCount,
        groupCount,
        speakerCount,
        threadCount
      }
    }
  });
}

function buildDecisionReasonCodes(analysis, decision) {
  return stableUnique([
    ...(analysis.assessments || []).flatMap((a) => (a.findings || []).map((f) => f.type)),
    ...(analysis.contradictions || []).map(() => "CROSS_EVIDENCE_CONTRADICTION"),
    ...(analysis.missingSequences || []).map(() => "SEQUENCE_GAP_DETECTED"),
    ...((analysis.groups || []).length > 0 ? ["EVIDENCE_GROUPS_FORMED"] : []),
    ...(decision === "NO_STRUCTURE_FOUND" ? ["INSUFFICIENT_STRUCTURE"] : [])
  ]);
}

/* ------------------------------------------------------------------ */
/*  Telemetry helper                                                    */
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
    logger.info(detail ? `[Wiggins] ${code} ${detail}` : `[Wiggins] ${code}`);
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
/*  Evidence loading helper                                            */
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

/* ------------------------------------------------------------------ */
/*  Main task processor                                                 */
/* ------------------------------------------------------------------ */

async function processTask(investigationId, taskId) {
  const tel = new TelemetryBuffer(investigationId, taskId);

  tel.emit("TASK_RECEIVED");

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

  // ERIE-driven investigation tasks search existing canonical evidence
  // rather than analyzing pre-attached evidence docs.
  if (task.type === "relationship_discovery") {
    const outcome = await runErieUnknownInvestigation(investigationId, task, tel);
    await tel.flush();
    return outcome;
  }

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

  if (evidenceDocs.length === 0) {
    tel.emit("TASK_FAILED", "no valid evidence found");
    await updateTaskStatus(investigationId, taskId, "failed", { errorLog: "No valid evidence found." });
    await tel.flush();
    return { status: "failed", telemetry: tel.entries, error: "No valid evidence found" };
  }

    tel.emit("DETERMINISTIC_ANALYSIS_STARTED", `${evidenceDocs.length} evidence items`);
  const analysis = analyzeEvidenceStructures(evidenceDocs);

  for (const a of analysis.assessments) {
    const speakers = a.conversation?.speakers || [];
    const dates = a.timeline?.dates || [];
    const sections = a.timeline?.sections || [];
    const refs = a.crossReferences?.fileRefs || [];
    const urls = a.crossReferences?.urls || [];
    tel.emit("STRUCTURE_ASSESSED", `${a.evidenceId}: ${speakers.length} speakers, ${a.conversation?.threadCount || 0} threads, ${dates.length} dates, ${sections.length} sections${refs.length ? ` +${refs.length} refs` : ""}${urls.length ? ` +${urls.length} urls` : ""}`);
  }

  const cCount = analysis.contradictions.length;
  const gCount = analysis.missingSequences.length;
  tel.emit("CROSS_EVIDENCE_ANALYSIS", `${cCount} contradictions, ${gCount} sequence gaps`);
  if (analysis.groups.length > 0) {
    tel.emit("GROUPS_FORMED", `${analysis.groups.length} evidence groups`);
  }

  tel.emit("DETERMINISTIC_ANALYSIS_COMPLETE", `${analysis.evidenceCount} items, ${cCount} contradictions, ${gCount} gaps, ${analysis.groups.length} groups`);

  tel.emit("WRITING_FINDING", `confidence=${analysis.confidence} assessments=${analysis.evidenceCount}`);
  const findingDoc = await writeFinding(investigationId, taskId, analysis, task.evidenceIds);

  const decision = analysis.confidence >= 0.3 ? (analysis.contradictions.length > 0 ? "STRUCTURE_SUSPECTED" : "STRUCTURE_IDENTIFIED") : "NO_STRUCTURE_FOUND";
  tel.emit("WRITING_DECISION", `${decision} confidence=${analysis.confidence}`);
  const decisionDoc = await writeDecision(investigationId, taskId, analysis, task.evidenceIds);

  await tel.flush();

  tel.emit("TASK_COMPLETE", `finding=${findingDoc.findingId} decision=${decisionDoc.decisionId}`);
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

/**
 * Find and process the next pending Wiggins task across all supported types.
 * Returns null if no pending task exists.
 */
async function processNextPendingTask(investigationId) {
  for (const type of SUPPORTED_TASK_TYPES) {
    for (const agentId of [WORKER_ID, EVIDENCE_ASSOCIATION_LEGACY_ID]) {
      const tasks = await listPendingTasks(investigationId, agentId, type);
      if (tasks.length > 0) {
        return processTask(investigationId, tasks[0].taskId);
      }
    }
  }
  return null;
}

module.exports = {
  processTask,
  processNextPendingTask,
  analyzeEvidenceStructures,
  analyzeEvidenceStructuresWithAssessments,
  analyzeSingleEvidence,
  analyzeConversationStructure,
  extractTimelineAnchors,
  findCrossReferences,
  detectContradictionsAcrossEvidence,
  detectSequenceGapsAcrossEvidence,
  groupRelatedEvidence,
  classifyUnknownSearch,
  extractRelationCandidates,
  searchEvidenceForUnknown,
  searchEvidenceForUnknownByIds,
  narrowArtifactsByDaySummaries,
  RELATION_SEARCH_PHRASES,
  computeStructureConfidence,
  formatStructureAnalysis,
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
