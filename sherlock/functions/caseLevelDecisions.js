/**
 * Case-level agent decisions.
 *
 * After ingestion completes for a project (hooked into the Chronos summary
 * job, which runs once source text is extracted), this module produces three
 * canonical, case-level AgentDecision records for the case's investigation:
 *
 *   - Agent Lestrade (smith)    — evidence package accepted / warning / failed
 *   - Agent Wiggins (association) — case structure analysis (recurring threads)
 *   - Agent Mycroft (theco)     — case ready for review / next action
 *
 * Decisions are written through recordAgentDecision into
 * investigations/{investigationId}/decisions with FIXED doc ids, so re-runs
 * after each ingestion update the same records instead of duplicating them.
 * The Agent Decision Terminal consumes these records directly.
 *
 * Nothing here invents deep reasoning: counts, warnings, recovery state,
 * extracted text, temporal summaries, and timeline events are read from the
 * project, and the structure analysis is a deterministic term-frequency pass
 * over conversation titles, message bodies, and summary text. When the corpus
 * cannot support a case-level claim, an honest needs-attention decision is
 * written instead.
 */

const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { getStorage } = require("firebase-admin/storage");
const { readProjectArtifacts } = require("./artifactReader");
const { recordAgentDecision } = require("./agentDecisions");
const { ensureInvestigationDoc } = require("./telemetryMirror");
const { resolveTextPayload } = require("./ingestion/artifactPayload");

const DECISION_DOC_IDS = Object.freeze({
  LESTRADE: "lestrade_case_evidence",
  WIGGINS: "wiggins_case_structure",
  MYCROFT: "mycroft_case_readiness"
});

const AGENTS = Object.freeze({
  LESTRADE: "smith",
  WIGGINS: "evidence_association_specialist",
  MYCROFT: "theco"
});

const DECISION_CODES = Object.freeze({
  LESTRADE_ACCEPTED: "CASE_EVIDENCE_ACCEPTED",
  LESTRADE_WARNING: "CASE_EVIDENCE_WARNING",
  LESTRADE_FAILED: "CASE_EVIDENCE_FAILED",
  WIGGINS_IDENTIFIED: "CASE_STRUCTURE_IDENTIFIED",
  WIGGINS_INCOMPLETE: "CASE_STRUCTURE_INCOMPLETE",
  MYCROFT_READY: "CASE_READY_FOR_REVIEW",
  MYCROFT_READY_WITH_WARNINGS: "CASE_READY_WITH_WARNINGS",
  MYCROFT_MORE_EVIDENCE: "CASE_NEEDS_MORE_EVIDENCE",
  MYCROFT_ATTENTION: "CASE_NEEDS_ATTENTION"
});

const STRUCTURE_STOPWORDS = new Set([
  "the", "and", "that", "this", "with", "from", "have", "been", "were", "was",
  "will", "would", "should", "could", "there", "their", "they", "them", "then",
  "than", "when", "what", "which", "where", "who", "whom", "why", "how",
  "about", "into", "over", "after", "before", "between", "under", "again",
  "your", "you", "our", "are", "not", "but", "for", "just", "can", "did",
  "has", "had", "one", "out", "all", "any", "some", "its", "it's", "very",
  "because", "also", "being", "more", "most", "other", "such", "only", "than",
  "too", "very", "just", "know", "like", "good", "okay", "ok", "yes", "no",
  "hey", "hi", "hello", "right", "well", "actually", "really", "thing",
  "things", "gonna", "wanna", "im", "ive", "dont", "cant", "didnt", "isnt",
  "wont", "wouldnt", "couldnt", "shouldnt", "youre", "we're", "theyre",
  "please", "thanks", "thank", "sure", "maybe", "lets", "let's", "going",
  "need", "want", "get", "got", "see", "say", "said", "make", "made", "take",
  "took", "come", "came", "going", "went", "look", "looks", "looking",
  // Temporal/verb words must never surface as structure threads
  "start", "started", "starting", "starts", "begin", "began", "begun",
  "begins", "beginning", "work", "works", "worked", "working", "doing",
  "done", "did", "build", "built", "building", "create", "created", "creating",
  "using", "used", "use", "talk", "talking", "talked", "ask", "asked", "asking",
  "question", "questions", "answer", "answers", "answered", "message",
  "messages", "chat", "chats", "thread", "threads", "conversation",
  "conversations", "project", "projects", "case", "cases", "file", "files",
  "folder", "folders", "system", "systems", "issue", "issues", "problem",
  "problems", "fix", "fixed", "fixing", "update", "updated", "updates"
]);

const MAX_TERMS = 12;
const MIN_TERM_COUNT = 2;

// Known project/entity families. Explicit and curated: members are only
// matched as whole terms from the corpus — verbs and temporal words are never
// mutated into aliases.
const ENTITY_FAMILIES = Object.freeze([
  { display: "ARCHE / ARCHETRON / Arca engine", terms: ["arche", "archetron", "arca", "arc engine", "arca engine"] },
  { display: "SHERLOCK / WATSON", terms: ["sherlock", "watson"] },
  { display: "ERIE / evidence reconstruction", terms: ["erie"] },
  { display: "PEEP / execution observation", terms: ["peep"] },
  { display: "RATTER / ARCHERAT", terms: ["ratter", "archerat"] },
  { display: "ARCHEMADA / build system", terms: ["archemada", "arcamada"] },
  { display: "ARCHESTRATOR", terms: ["archestrator"] },
  { display: "GATEHOUSE", terms: ["gatehouse"] },
  { display: "CTRL TOWER", terms: ["ctrl tower", "ctrltower"] },
  { display: "SONDER", terms: ["sonder"] }
]);

/* ─── Sampling bounds (keep the analysis deterministic and bounded) ─── */

const MAX_TITLE_SAMPLE = 2000;
const MAX_BODY_SAMPLE = 3000;
const MAX_BODY_TOTAL_CHARS = 1500000;
const CONVERSATION_WINDOW_CHARS = 1500;
const CONVERSATION_MAX_WINDOWS = 4;
const OTHER_BODY_CHARS = 2000;
const MAX_SUMMARY_SAMPLE = 200;
const MAX_SUMMARY_CHARS_PER_ITEM = 800;
const MAX_EVIDENCE_IDS = 40;
const MAX_SOURCE_IDS = 100;

/* ─── Structure analysis (pure, deterministic) ─── */

function tokenizeText(text) {
  return String(text || "")
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((word) => word.length >= 3 && !STRUCTURE_STOPWORDS.has(word));
}

function termCounts(texts) {
  const counts = new Map();
  for (const text of texts) {
    for (const word of tokenizeText(text)) {
      counts.set(word, (counts.get(word) || 0) + 1);
    }
  }
  return counts;
}

/**
 * Deterministic thread detection: known project/entity families first, then
 * top recurring single terms not already covered by a family. Every thread
 * comes from the corpus — nothing is fabricated.
 */
function buildThreads(texts, { maxTerms = MAX_TERMS, minCount = MIN_TERM_COUNT } = {}) {
  const counts = termCounts(texts);
  const covered = new Set();
  const families = [];

  for (const family of ENTITY_FAMILIES) {
    let total = 0;
    let hitMembers = 0;
    for (const term of family.terms) {
      const count = counts.get(term) || 0;
      if (count > 0) {
        total += count;
        hitMembers++;
        covered.add(term);
      }
    }
    if (hitMembers > 0 && total >= minCount) {
      families.push({ term: family.display, count: total, family: true });
    }
  }

  const singles = [...counts.entries()]
    .filter(([term, count]) => count >= minCount && !covered.has(term))
    .map(([term, count]) => ({ term, count }))
    .sort((a, b) => b.count - a.count || a.term.localeCompare(b.term));

  return [...families, ...singles].sort((a, b) => b.count - a.count).slice(0, maxTerms);
}

/**
 * Sample a long text (e.g. a full conversation transcript) as a few windows
 * spread across it, so term frequency reflects the whole conversation.
 */
function sliceWindows(text, windowChars = CONVERSATION_WINDOW_CHARS, maxWindows = CONVERSATION_MAX_WINDOWS) {
  const content = String(text || "");
  if (!content.trim()) return [];
  if (content.length <= windowChars * maxWindows) return [content.slice(0, windowChars)];
  const windows = [];
  for (let i = 0; i < maxWindows; i++) {
    const start = Math.floor((content.length - windowChars) * (i / Math.max(1, maxWindows - 1)));
    windows.push(content.slice(start, start + windowChars));
  }
  return windows;
}

/**
 * Pure corpus text pass over artifact records. Resolves bodies through the
 * injected resolver so tests can run without Firestore.
 * Message text is read from wherever it lives: conversation artifacts carry
 * the full transcript, message artifacts carry individual bodies, and other
 * content-bearing artifact types are sampled as extracted text.
 *
 * @returns {{ conversationCount, messageCount, warningCount, titleSamples,
 *   bodySamples, sampledChars }}
 */
async function analyzeCorpusArtifacts(artifacts, { resolveText = async () => "" } = {}) {
  let conversationCount = 0;
  let messageCount = 0;
  let warningCount = 0;
  const titleSamples = [];
  const bodySamples = [];
  let sampledChars = 0;

  for (const artifact of artifacts) {
    if (artifact.type === "conversation") conversationCount++;
    if (typeof artifact.messageCount === "number") messageCount += artifact.messageCount;
    else if (artifact.type === "message") messageCount++;

    if (Array.isArray(artifact.warnings) && artifact.warnings.length) {
      warningCount += artifact.warnings.length;
    }

    if (artifact.title && titleSamples.length < MAX_TITLE_SAMPLE) {
      titleSamples.push(artifact.title);
    }

    if (bodySamples.length >= MAX_BODY_SAMPLE || sampledChars >= MAX_BODY_TOTAL_CHARS) continue;

    try {
      let text = String(await resolveText(artifact) || "");
      if (!text.trim()) text = String(artifact.preview || artifact.previewText || "");
      if (!text.trim()) continue;
      if (artifact.type === "conversation") {
        for (const window of sliceWindows(text)) {
          if (bodySamples.length >= MAX_BODY_SAMPLE || sampledChars >= MAX_BODY_TOTAL_CHARS) break;
          bodySamples.push(window);
          sampledChars += window.length;
        }
      } else {
        const slice = text.slice(0, OTHER_BODY_CHARS);
        bodySamples.push(slice);
        sampledChars += slice.length;
      }
    } catch (_) {}
  }

  return { conversationCount, messageCount, warningCount, titleSamples, bodySamples, sampledChars };
}

/**
 * Build the Wiggins case-level structure decision.
 * Case-level only: driven by the full corpus sample, never a single item.
 * When structure cannot be built, the decision explains exactly which corpus
 * surfaces were unavailable and why the threshold was not met.
 */
function buildWigginsDecision(stats) {
  const threads = buildThreads(stats.textSamples || []);
  const scope = {
    artifactCount: stats.artifactCount || 0,
    conversationCount: stats.conversationCount || 0,
    messageCount: stats.messageCount || 0,
    sourceCount: stats.sourceCount || 0,
    summaryCount: stats.summaryCount || 0,
    timelineEventCount: stats.timelineEventCount || 0
  };

  const diagnostics = {
    messageTextAvailable: (stats.messageTextChars || 0) > 0,
    conversationTitlesAvailable: (stats.titleCount || 0) > 0,
    temporalSummariesAvailable: (stats.summaryCount || 0) > 0,
    timelineEventsAvailable: (stats.timelineEventCount || 0) > 0,
    artifactTextAvailable: (stats.sampledChars || 0) > 0,
    itemsInspected: stats.artifactCount || 0,
    termsFound: threads.length,
    reason: null
  };

  const hasText = (stats.sampledChars || 0) > 0;
  const structurePossible = hasText && threads.length >= 3 && (stats.artifactCount || 0) >= 3;

  if (structurePossible) {
    return {
      agent: AGENTS.WIGGINS,
      decision: DECISION_CODES.WIGGINS_IDENTIFIED,
      action: "Case structure identified",
      status: "complete",
      confidence: Math.min(0.9, 0.5 + threads.length * 0.04),
      summary: "Wiggins identified recurring evidence threads across the imported case record.",
      rationale: "These threads provide the structure SHERLOCK can use for retrieval, reporting, and follow-up investigation.",
      reasonCodes: ["RECURRING_THREADS_DETECTED"],
      metadata: { ...scope, threads, diagnostics, reviewedItems: stats.artifactCount || 0 }
    };
  }

  if (!hasText) {
    diagnostics.reason = "no message or artifact text was available to the structure pass";
    return {
      agent: AGENTS.WIGGINS,
      decision: DECISION_CODES.WIGGINS_INCOMPLETE,
      action: "Case structure analysis incomplete",
      status: "needs_attention",
      confidence: 0.2,
      summary: `Wiggins inspected ${stats.artifactCount} artifacts and ${stats.titleCount || 0} conversation titles, but message bodies were unavailable to the structure pass. Without message text, the system cannot build a reliable case relationship map.`,
      rationale: "Ask Sherlock and Reports may rely on raw retrieval until Wiggins message-text access is repaired.",
      reasonCodes: ["INSUFFICIENT_STRUCTURE", "CASE_LEVEL_ANALYSIS_INCOMPLETE", "MESSAGE_TEXT_UNAVAILABLE"],
      metadata: { ...scope, threads: [], diagnostics, reviewedItems: stats.artifactCount || 0 }
    };
  }

  const candidates = buildThreads(stats.textSamples || [], { minCount: 1 }).slice(0, 5);
  diagnostics.reason = `recurring terms did not pass the case-level threshold (minimum ${MIN_TERM_COUNT} occurrences across the corpus)`;
  return {
    agent: AGENTS.WIGGINS,
    decision: DECISION_CODES.WIGGINS_INCOMPLETE,
    action: "Case structure analysis incomplete",
    status: "needs_attention",
    confidence: 0.35,
    summary: `Wiggins inspected ${stats.messageCount || 0} messages and found recurring terms, but no thread passed the case-level threshold. Top candidates were ${(candidates.map((c) => c.term)).join(", ") || "none"}.`,
    rationale: "The corpus was readable, but recurring structure was too weak to map; more evidence or a repaired analysis is needed.",
    reasonCodes: ["INSUFFICIENT_STRUCTURE", "CASE_LEVEL_ANALYSIS_INCOMPLETE", "THREAD_THRESHOLD_NOT_MET"],
    metadata: { ...scope, threads: [], diagnostics, reviewedItems: stats.artifactCount || 0 }
  };
}

/**
 * Build the Lestrade case-level evidence decision from ingestion health.
 */
function buildLestradeDecision(stats) {
  const scope = {
    artifactCount: stats.artifactCount || 0,
    conversationCount: stats.conversationCount || 0,
    messageCount: stats.messageCount || 0,
    sourceCount: stats.sourceCount || 0,
    warningCount: stats.warningCount || 0,
    failedSources: stats.failedSources || 0,
    recoveryTotal: stats.recoveryTotal || 0,
    exactDuplicates: stats.exactDuplicates || 0,
    revisionGroups: stats.revisionGroups || 0
  };

  if ((stats.failedSources || 0) > 0) {
    return {
      agent: AGENTS.LESTRADE,
      decision: DECISION_CODES.LESTRADE_FAILED,
      action: "Evidence package failed review",
      status: "failed",
      confidence: 0.6,
      summary: `Checked the case evidence package and found ${stats.failedSources} source(s) that failed extraction; the package is not acceptable as-is.`,
      rationale: "Extraction failures must be resolved before the evidence can be relied on.",
      reasonCodes: ["SOURCE_EXTRACTION_FAILED"],
      metadata: scope
    };
  }

  if ((stats.warningCount || 0) > 0 || (stats.recoveryTotal || 0) > 0) {
    const warnings = [];
    if (stats.warningCount > 0) warnings.push(`${stats.warningCount} parsing warning(s)`);
    if (stats.recoveryTotal > 0) warnings.push(`${stats.recoveryTotal} item(s) awaiting recovery`);
    return {
      agent: AGENTS.LESTRADE,
      decision: DECISION_CODES.LESTRADE_WARNING,
      action: "Evidence package accepted with warnings",
      status: "warning",
      confidence: 0.75,
      summary: `Checked the case evidence package and accepted it with warnings: ${warnings.join(", ")}.`,
      rationale: "The case can proceed, but the flagged items should be reviewed before conclusions rely on them.",
      reasonCodes: [
        ...(stats.warningCount > 0 ? ["PARSER_WARNINGS"] : []),
        ...(stats.recoveryTotal > 0 ? ["RECOVERY_DEFERRED"] : []),
        ...(stats.exactDuplicates > 0 ? ["EXACT_DUPLICATES"] : [])
      ],
      metadata: scope
    };
  }

  return {
    agent: AGENTS.LESTRADE,
    decision: DECISION_CODES.LESTRADE_ACCEPTED,
    action: "Evidence package accepted",
    status: "accepted",
    confidence: 0.9,
    summary: `Checked the case evidence package: ${stats.artifactCount} artifacts across ${stats.sourceCount} sources with no integrity issues.`,
    rationale: "The case can rely on the imported evidence without further verification.",
    reasonCodes: ["INTEGRITY_CLEAN"],
    metadata: scope
  };
}

/**
 * Build the Mycroft case-level readiness/routing decision from ingestion,
 * Lestrade, and Wiggins outcomes.
 */
function buildMycroftDecision(stats, lestrade, wiggins) {
  const scope = {
    artifactCount: stats.artifactCount || 0,
    conversationCount: stats.conversationCount || 0,
    messageCount: stats.messageCount || 0,
    sourceCount: stats.sourceCount || 0,
    summaryCount: stats.summaryCount || 0,
    timelineEventCount: stats.timelineEventCount || 0
  };

  if ((stats.failedSources || 0) > 0 || lestrade.decision === DECISION_CODES.LESTRADE_FAILED) {
    return {
      agent: AGENTS.MYCROFT,
      decision: DECISION_CODES.MYCROFT_ATTENTION,
      action: "Review failed sources and re-ingest them",
      status: "needs_attention",
      confidence: 0.7,
      summary: "Source extraction failures block a clean review of the case record.",
      rationale: "Resolve extraction failures before relying on the case record.",
      reasonCodes: ["SOURCE_EXTRACTION_FAILED"],
      metadata: scope
    };
  }

  if ((stats.artifactCount || 0) === 0) {
    return {
      agent: AGENTS.MYCROFT,
      decision: DECISION_CODES.MYCROFT_MORE_EVIDENCE,
      action: "Add evidence to this case to begin analysis",
      status: "needs_evidence",
      confidence: 0.9,
      summary: "The case has no indexed evidence yet.",
      rationale: "Agent decisions and reports require indexed evidence.",
      reasonCodes: ["NO_INDEXED_EVIDENCE"],
      metadata: scope
    };
  }

  if ((stats.summaryCount || 0) === 0) {
    return {
      agent: AGENTS.MYCROFT,
      decision: DECISION_CODES.MYCROFT_ATTENTION,
      action: "Rebuild temporal summaries before review",
      status: "needs_attention",
      confidence: 0.6,
      summary: "The case has evidence, but temporal summaries are not available yet.",
      rationale: "Reports and reconstruction rely on temporal coverage.",
      reasonCodes: ["TEMPORAL_SUMMARIES_UNAVAILABLE"],
      metadata: scope
    };
  }

  if (wiggins.decision === DECISION_CODES.WIGGINS_INCOMPLETE) {
    const messageTextUnavailable = !(wiggins.metadata?.diagnostics?.messageTextAvailable);
    if (messageTextUnavailable) {
      return {
        agent: AGENTS.MYCROFT,
        decision: DECISION_CODES.MYCROFT_ATTENTION,
        action: "Repair Wiggins message-text access",
        status: "needs_attention",
        confidence: 0.55,
        summary: "Structure analysis could not read message text for the case corpus.",
        rationale: "Wiggins cannot build a relationship map until message bodies are available to the structure pass.",
        reasonCodes: ["STRUCTURE_ANALYSIS_INCOMPLETE", "MESSAGE_TEXT_UNAVAILABLE"],
        metadata: scope
      };
    }
    return {
      agent: AGENTS.MYCROFT,
      decision: DECISION_CODES.MYCROFT_READY_WITH_WARNINGS,
      action: "Review Wiggins gaps before relying on conclusions",
      status: "ready_with_warnings",
      confidence: 0.6,
      summary: "The case is reviewable, but Wiggins produced only partial structure for the corpus.",
      rationale: "Retrieval and reporting may rely on raw evidence until structure analysis is repaired.",
      reasonCodes: ["STRUCTURE_ANALYSIS_INCOMPLETE", "READY_WITH_WARNINGS"],
      metadata: scope
    };
  }

  return {
    agent: AGENTS.MYCROFT,
    decision: DECISION_CODES.MYCROFT_READY,
    action: "Route the case to Evidence review, Reports, and Ask Sherlock",
    status: "ready_for_review",
    confidence: 0.85,
    summary: "The case is ready for review: evidence accepted, structure analyzed, and temporal coverage available.",
    rationale: "Agents can now answer questions and Reports can be produced from the case record.",
    reasonCodes: ["INGESTION_COMPLETE", "EVIDENCE_ACCEPTED", "STRUCTURE_ANALYZED", "TEMPORAL_COVERAGE_READY"],
    metadata: scope
  };
}

/* ─── Corpus collection ─── */

async function collectCorpusStats({ db, uid, projectId }) {
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);

  const artifactRecords = await readProjectArtifacts(projectBase);
  const artifacts = artifactRecords.map((record) => ({ artifactId: record.id, ...record.data }));

  const sourceIds = new Set();
  const artifactIds = [];
  const evidenceIds = [];
  for (const artifact of artifacts) {
    if (artifact.sourceId) sourceIds.add(artifact.sourceId);
    if (artifactIds.length < MAX_EVIDENCE_IDS && artifact.artifactId) artifactIds.push(artifact.artifactId);
    if (evidenceIds.length < MAX_EVIDENCE_IDS && artifact.artifactId) evidenceIds.push(artifact.artifactId);
  }

  const bucket = getStorage().bucket();
  const corpus = await analyzeCorpusArtifacts(artifacts, {
    resolveText: async (artifact) => resolveTextPayload(artifact, { fieldName: "extractedContent", bucket })
  });

  const sourcesSnap = await projectBase.collection("sources").limit(500).get();
  let sourceCount = 0;
  let failedSources = 0;
  let warningCount = corpus.warningCount;
  for (const doc of sourcesSnap.docs) {
    const source = doc.data();
    sourceCount++;
    const status = String(source.status || "").toLowerCase();
    if (status === "extraction_failed" || status === "failed") failedSources++;
    const sourceWarnings = Array.isArray(source.warnings) ? source.warnings : (Array.isArray(source.parserWarnings) ? source.parserWarnings : []);
    if (sourceWarnings.length) warningCount += sourceWarnings.length;
  }

  const recoverySnap = await projectBase.collection("state").doc("artifactRecoveryInventory").get().catch(() => null);
  const recovery = recoverySnap?.exists ? recoverySnap.data() : null;

  const summarySnap = await projectBase.collection("temporalSummaries").limit(MAX_SUMMARY_SAMPLE).get();
  const summaryCount = summarySnap.size;
  const summaryTexts = [];
  for (const doc of summarySnap.docs) {
    const summary = doc.data();
    const parts = [];
    if (summary.narrative) parts.push(summary.narrative);
    if (summary.dateKey) parts.push(summary.dateKey);
    const sections = summary.sections || {};
    for (const value of Object.values(sections)) {
      if (Array.isArray(value)) parts.push(value.filter((v) => typeof v === "string").join(" "));
      else if (typeof value === "string") parts.push(value);
    }
    const combined = parts.join(" ").slice(0, MAX_SUMMARY_CHARS_PER_ITEM);
    if (combined.trim()) summaryTexts.push(combined);
  }

  const timelineSnap = await projectBase.collection("timelineEvents").limit(500).get();
  const timelineTexts = [];
  for (const doc of timelineSnap.docs) {
    const event = doc.data();
    if (event.title) timelineTexts.push(event.title);
  }

  return {
    artifactCount: artifacts.length,
    conversationCount: corpus.conversationCount,
    messageCount: corpus.messageCount,
    sourceCount,
    failedSources,
    warningCount,
    recoveryTotal: Number(recovery?.total || 0),
    exactDuplicates: Number(recovery?.exactDuplicates || 0),
    revisionGroups: Number(recovery?.revisionGroups || 0),
    summaryCount,
    timelineEventCount: timelineSnap.size,
    textSamples: [...corpus.titleSamples, ...corpus.bodySamples, ...summaryTexts, ...timelineTexts],
    sampledChars: corpus.sampledChars,
    messageTextChars: corpus.sampledChars,
    titleCount: corpus.titleSamples.length,
    sourceIds: [...sourceIds].slice(0, MAX_SOURCE_IDS),
    artifactIds,
    evidenceIds
  };
}

/* ─── Investigation resolution ─── */

async function resolveCanonicalInvestigation({ db, userId, projectId, caseId }) {
  const snap = await db.collection("investigations").where("caseId", "==", caseId).limit(20).get();
  const candidates = snap.docs.map((doc) => ({ id: doc.id, ...doc.data() }));
  const canonical = candidates.find((candidate) => !String(candidate.id).startsWith("chat_")) || candidates[0];
  if (canonical) return { investigationId: canonical.id, created: false };

  const investigationId = `case_${caseId}`;
  await ensureInvestigationDoc(investigationId, userId, projectId, {
    caseId,
    status: "ready_for_review"
  });
  return { investigationId, created: true };
}

async function resolveCaseForProject({ db, uid, projectId }) {
  const snap = await db
    .collection("users").doc(uid)
    .collection("cases")
    .where("projectId", "==", projectId)
    .limit(10)
    .get();
  const candidates = snap.docs
    .map((doc) => ({ id: doc.id, ...doc.data() }))
    .filter((candidate) => candidate.status !== "deleted")
    .sort((a, b) => {
      const right = b.updatedAt?.toMillis?.() || b.createdAt?.toMillis?.() || 0;
      const left = a.updatedAt?.toMillis?.() || a.createdAt?.toMillis?.() || 0;
      return right - left || a.id.localeCompare(b.id);
    });
  return candidates[0] || null;
}

/* ─── Cognition gate for Mycroft readiness ─── */

/**
 * PURE: Mycroft may only claim case readiness when the authoritative
 * cognition-readiness contract establishes it. At the reconstruction
 * boundary (before nouns/ERIE build) the decision is truthfully reported as
 * still processing instead of "ready for review".
 */
function applyCognitionGate(mycroftDecision, cognition) {
  if (!cognition) return mycroftDecision;
  const code = mycroftDecision?.decision;
  const isReadyCode = code === DECISION_CODES.MYCROFT_READY || code === DECISION_CODES.MYCROFT_READY_WITH_WARNINGS;
  if (!isReadyCode) return mycroftDecision;
  if (cognition.caseCognition === "READY") return mycroftDecision;
  const failed = cognition.caseCognition === "FAILED";
  return {
    ...mycroftDecision,
    decision: DECISION_CODES.MYCROFT_ATTENTION,
    action: failed ? "Resolve the failed cognition component before review" : "Complete case cognition before review",
    status: "processing",
    confidence: 0.55,
    summary: failed
      ? "Reconstruction is complete, but case cognition failed to complete; case-level review may be incomplete."
      : "Reconstruction is complete, but case cognition is still processing (Chronos, nouns, ERIE, summaries).",
    rationale: "Case-level review becomes available when the authoritative cognition-readiness contract establishes READY.",
    reasonCodes: ["COGNITION_NOT_READY"]
  };
}

/**
 * Emit the Mycroft readiness decision ONLY at the authoritative cognition-
 * ready boundary. Deduplicated: the fixed `mycroft_case_readiness` doc is
 * not rewritten once it already carries a ready decision.
 */
async function ensureMycroftReadinessDecision({ db = getFirestore(), userId, projectId }) {
  if (!userId || !projectId) return { emitted: false, reason: "missing_scope" };
  const { readCaseCognition } = require("./caseCognitionReadiness");
  const cognition = await readCaseCognition({ db, uid: userId, projectId });
  if (cognition.caseCognition !== "READY") {
    return { emitted: false, reason: "cognition_not_ready", caseCognition: cognition.caseCognition };
  }

  const investigationId = await resolveInvestigationForProject(db, userId, projectId);
  if (!investigationId) return { emitted: false, reason: "no_investigation" };

  const decisionRef = db.collection("investigations").doc(investigationId)
    .collection("decisions").doc(DECISION_DOC_IDS.MYCROFT);
  const existing = await decisionRef.get().catch(() => null);
  const existingCode = existing?.exists ? existing.data().decision : null;
  if (existingCode === DECISION_CODES.MYCROFT_READY || existingCode === DECISION_CODES.MYCROFT_READY_WITH_WARNINGS) {
    return { emitted: false, reason: "already_ready", existingCode };
  }

  const scope = {
    artifactCount: cognition.counts?.nouns?.discovered ?? null,
    sourceCount: null,
    nounCount: cognition.counts?.nouns?.discovered ?? null,
    materializedNounCount: cognition.counts?.nouns?.materialized ?? null,
    eventCount: cognition.counts?.erie?.events ?? null,
    projectionCount: cognition.counts?.erie?.projections ?? null,
    summaryCount: (cognition.counts?.summaries?.day ?? 0) + (cognition.counts?.summaries?.week ?? 0) + (cognition.counts?.summaries?.month ?? 0) + (cognition.counts?.summaries?.year ?? 0)
  };
  const decision = {
    agent: AGENTS.MYCROFT,
    decision: DECISION_CODES.MYCROFT_READY,
    action: "Route the case to Evidence review, Reports, and Ask Sherlock",
    status: "ready_for_review",
    confidence: 0.85,
    summary: "The case is ready for review: evidence accepted, structure analyzed, and temporal coverage available.",
    rationale: "Agents can now answer questions and Reports can be produced from the case record.",
    reasonCodes: ["INGESTION_COMPLETE", "EVIDENCE_ACCEPTED", "STRUCTURE_ANALYZED", "TEMPORAL_COVERAGE_READY", "COGNITION_READY"],
    metadata: scope
  };
  await writeCaseLevelDecision({ db, investigationId, docId: DECISION_DOC_IDS.MYCROFT, decision });
  return { emitted: true, decisionCode: decision.decision, investigationId };
}

async function resolveInvestigationForProject(db, userId, projectId) {
  const snap = await db.collection("investigations")
    .where("projectId", "==", projectId)
    .limit(20)
    .get()
    .catch(() => null);
  const docs = snap?.docs?.map((d) => ({ id: d.id, ...d.data() })) || [];
  return docs.find((d) => !String(d.id).startsWith("chat_"))?.id || docs[0]?.id || null;
}

/* ─── Writer ─── */

async function writeCaseLevelDecision({ db, investigationId, docId, decision }) {
  const input = {
    agent: decision.agent,
    decision: decision.decision,
    action: decision.action || null,
    status: decision.status || null,
    confidence: decision.confidence ?? null,
    summary: decision.summary || null,
    rationale: decision.rationale || null,
    reasonCodes: Array.isArray(decision.reasonCodes) ? decision.reasonCodes : [],
    metadata: decision.metadata || {},
    evidenceIds: decision.evidenceIds || [],
    sourceIds: decision.sourceIds || [],
    artifactIds: decision.artifactIds || []
  };
  return recordAgentDecision({
    db,
    investigationId,
    docId,
    input
  });
}

/**
 * Generate (or refresh) the three case-level decisions for a project after
 * ingestion completes. Idempotent: fixed doc ids, merge updates.
 */
async function generateCaseLevelDecisions({ db = getFirestore(), userId, projectId }) {
  if (!userId || !projectId) {
    throw new Error("generateCaseLevelDecisions: userId and projectId are required.");
  }

  const stats = await collectCorpusStats({ db, uid: userId, projectId });
  const lestrade = buildLestradeDecision(stats);
  const wiggins = buildWigginsDecision(stats);
  let mycroft = buildMycroftDecision(stats, lestrade, wiggins);
  // Mycroft may only claim case readiness under the authoritative
  // cognition-readiness contract — never from reconstruction completion.
  const { readCaseCognition } = require("./caseCognitionReadiness");
  const cognition = await readCaseCognition({ db, uid: userId, projectId });
  mycroft = applyCognitionGate(mycroft, cognition);

  const caseDoc = await resolveCaseForProject({ db, uid: userId, projectId });
  if (!caseDoc) {
    throw new Error(`generateCaseLevelDecisions: no case is bound to project ${projectId}.`);
  }

  const { investigationId } = await resolveCanonicalInvestigation({
    db,
    userId,
    projectId,
    caseId: caseDoc.id
  });

  const anchors = {
    evidenceIds: stats.evidenceIds,
    sourceIds: stats.sourceIds,
    artifactIds: stats.artifactIds
  };

  const [lestradeRecord, wigginsRecord, mycroftRecord] = await Promise.all([
    writeCaseLevelDecision({ db, investigationId, docId: DECISION_DOC_IDS.LESTRADE, decision: { ...lestrade, ...anchors } }),
    writeCaseLevelDecision({ db, investigationId, docId: DECISION_DOC_IDS.WIGGINS, decision: { ...wiggins, ...anchors } }),
    writeCaseLevelDecision({ db, investigationId, docId: DECISION_DOC_IDS.MYCROFT, decision: { ...mycroft, ...anchors } })
  ]);

  // Keep the canonical investigation fresh in the case's investigation list.
  await db.collection("investigations").doc(investigationId).update({
    updatedAt: FieldValue.serverTimestamp()
  }).catch(() => {});

  return {
    investigationId,
    caseId: caseDoc.id,
    decisions: [lestradeRecord.id, wigginsRecord.id, mycroftRecord.id],
    counts: {
      artifactCount: stats.artifactCount,
      conversationCount: stats.conversationCount,
      messageCount: stats.messageCount,
      sourceCount: stats.sourceCount,
      summaryCount: stats.summaryCount
    },
    wiggins: {
      decision: wiggins.decision,
      threads: (wiggins.metadata.threads || []).slice(0, MAX_TERMS)
    }
  };
}

module.exports = {
  DECISION_DOC_IDS,
  DECISION_CODES,
  buildLestradeDecision,
  buildWigginsDecision,
  buildMycroftDecision,
  applyCognitionGate,
  ensureMycroftReadinessDecision,
  buildThreads,
  sliceWindows,
  analyzeCorpusArtifacts,
  collectCorpusStats,
  resolveCanonicalInvestigation,
  generateCaseLevelDecisions
};
