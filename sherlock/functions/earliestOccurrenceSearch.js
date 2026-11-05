/* ============================================
   Earliest-occurrence retrieval — deterministic.
   For temporal-origin questions, find the earliest canonical evidence in
   which the subject appears. Chronological scan over canonical artifacts:
   read all records (timestamps), order by canonical time, then hydrate
   content in that order with EARLY STOP at the first dated match. The noun
   existence manifests are consulted first as a fast pre-pass (their refs are
   bounded by design), but the chronological scan is authoritative.

   NEVER:
     - calls models
     - uses Firestore return order as chronology
     - uses relevance scores as chronology
     - lets undated evidence become "earliest"
     - writes to ERIE, Chronos, or any ledger
   ============================================ */

const { getFirestore } = require("firebase-admin/firestore");
const { getChronosTimestampInfo } = require("./chronosSummaryGenerator");
const { findNounInManifests } = require("./nounSummary");
const { extractRelevantSnippet, artifactEvidenceContent } = require("./ingestion/artifactSearch");
const { resolveTextPayload } = require("./ingestion/artifactPayload");
const { readProjectArtifacts } = require("./artifactReader");

const CONTEXT_CHARS = 400;
const MAX_HYDRATIONS = 400;
const HYDRATION_CONCURRENCY = 4;
const MAX_CONTENT_CHARS = 60000;
const MAX_RELEVANT_CANDIDATES = 3;
const MAX_UNCERTAIN_STASH = 5;
const MAX_REJECTED_DIAGNOSTICS = 10;

// Generic entity/activity cues: the subject appears in project/work context.
const ENTITY_CUE_RE = /\b(working\s+on|work\s+on|building|built|developing|developed|implementing|implemented|launching|launched|creating|created|starting|started|beginning|began|called|named|project|app|system|repo|repository|platform|framework|tool|pipeline|service)\b/i;

// Generic common-noun cues: geometry/styling language or a determiner/article
// directly binding the subject as an ordinary noun.
const COMMON_NOUN_CUE_RE = /\b(shape|curve|curved|radius|angle|styling|graphic|graphics|logo|layout|contour|curvature|geometry|geometric|visual|rounded|circular|bow|bend|bent|sweep|fold|folding)\b/i;

/**
 * PURE: contextual relevance classification of one lexical occurrence.
 * Answers ONLY: does this occurrence appear to refer to the subject/entity
 * intended by the temporal-origin question?
 *   RELEVANT   - clear project/work context for the subject
 *   IRRELEVANT - clear common-noun/geometric/other context
 *   UNCERTAIN  - no decisive signal (bounded disambiguation may decide)
 * Capitalization is a weak signal only; lowercase projects still work and
 * uppercase common nouns can still be rejected.
 */
function classifyOccurrenceRelevance({ context = "", subject = "", matchedText = "" } = {}) {
  const text = String(context || "");
  const term = String(subject || "").toLowerCase();
  if (!term) return "UNCERTAIN";

  // 1. Strong entity cue wins regardless of capitalization or articles.
  if (ENTITY_CUE_RE.test(text)) return "RELEVANT";

  // 2. Common-noun cues: geometry/styling vocabulary, the subject bound as an
  //    ordinary noun by a determiner/preposition, or the subject used as a
  //    verb object ("to forge the metal", "we bridge the gap").
  if (COMMON_NOUN_CUE_RE.test(text)) return "IRRELEVANT";
  if (new RegExp(`\\b(?:an|into|around|along|across|over|under|the|a)\\s+${escapeTerm(term)}\\b`, "i").test(text)) {
    return "IRRELEVANT";
  }
  if (new RegExp(`\\b${escapeTerm(term)}\\s+(?:of|around|along)\\b`, "i").test(text)) return "IRRELEVANT";
  if (new RegExp(`\\b(?:to|we|we'll|we'll|you|i'll|will|can|should|must|need|needed|would|could|shall|try|trying|going to)\\s+${escapeTerm(term)}\\b`, "i").test(text)) {
    return "IRRELEVANT";
  }

  // 3. Uppercase matched form is a weak named-thing signal.
  if (String(matchedText || "") !== term && /[A-Z]/.test(String(matchedText || ""))) return "RELEVANT";

  return "UNCERTAIN";
}

function escapeTerm(term) {
  return term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * PURE: word-boundary, case-insensitive occurrence matching. Returns the
 * position of the FIRST match for each term, or null when the term does not
 * occur as a standalone word. Substring garbage ("architecture" for "arc")
 * never matches.
 */
function findOccurrencesInText(content, terms) {
  const text = String(content || "");
  if (!text || !Array.isArray(terms) || !terms.length) return [];
  const occurrences = [];
  for (const term of terms) {
    const normalized = String(term || "").toLowerCase();
    if (!normalized) continue;
    const re = new RegExp(`\\b${normalized.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "gi");
    const match = re.exec(text);
    if (match) occurrences.push({ term: normalized, index: match.index, matchedText: match[0] });
  }
  return occurrences;
}

const PRIOR_ACTIVITY_RE = /\b(since|for\s+(?:about\s+)?\d+\s+(?:day|week|month|year)s?|already|have\s+been|had\s+been|have\s+had|started\s+.{0,12}\s+ago|been\s+working|for\s+a\s+while)\b/i;
const START_CUE_RE = /\b(?:just\s+|today\s+|this\s+(?:week|month|year)\s+)?(?:started|began|kicked\s+off|initiated|launched|created|set\s+up|founded)\b/i;

/**
 * PURE: conservative context classification of the earliest occurrence.
 *   START_SUPPORTED          - context cues an active beginning
 *   PRIOR_ACTIVITY_REFERENCED- context explicitly references earlier work
 *   AMBIGUOUS                - neither established
 */
function classifyOriginContext(context) {
  const text = String(context || "");
  if (PRIOR_ACTIVITY_RE.test(text)) return "PRIOR_ACTIVITY_REFERENCED";
  if (START_CUE_RE.test(text)) return "START_SUPPORTED";
  return "AMBIGUOUS";
}

/**
 * PURE: deterministic chronological ordering. timestampMs ASC, then stable
 * canonical identity ASC. Undated occurrences are returned separately and
 * can never become "earliest".
 */
function orderOccurrences(occurrences) {
  const dated = [];
  const undated = [];
  for (const occurrence of occurrences) {
    if (Number.isFinite(occurrence.timestampMs) && occurrence.timestampMs > 0) dated.push(occurrence);
    else undated.push(occurrence);
  }
  dated.sort((a, b) =>
    (a.timestampMs - b.timestampMs) ||
    (a.artifactId < b.artifactId ? -1 : a.artifactId > b.artifactId ? 1 : 0)
  );
  return { dated, undated };
}

/**
 * PURE: resolve hydrated candidate evidence into dated occurrences.
 */
function occurrencesFromCandidates(candidates) {
  const occurrences = [];
  for (const candidate of candidates) {
    const found = findOccurrencesInText(candidate.content, candidate.terms);
    if (!found.length) continue;
    const first = found.reduce((a, b) => (b.index < a.index ? b : a));
    const context = extractRelevantSnippet(candidate.content, [first.term], CONTEXT_CHARS);
    const info = candidate.timestampInfo || null;
    occurrences.push({
      artifactId: candidate.artifactId,
      sourceId: candidate.sourceId || candidate.artifactId,
      matchedTerm: first.term,
      index: first.index,
      context,
      timestampMs: info ? info.timestampMs : null,
      timestamp: info ? new Date(info.timestampMs).toISOString() : null,
      timestampField: info ? info.field : null
    });
  }
  return orderOccurrences(occurrences);
}

/**
 * BOUNDED read-only retrieval. Fast pre-pass: noun-existence manifests (the
 * existing lexical index; refs bounded by design). Authoritative pass:
 * chronological scan of canonical artifacts with full content hydration.
 *
 * For ORIGIN intent, lexical matches are contextually filtered: irrelevant
 * (common-noun) occurrences are rejected and the scan continues until enough
 * RELEVANT candidates exist, the corpus ends, or the safety budget is
 * exhausted. A single bounded model disambiguation call may resolve
 * UNCERTAIN occurrences (via resolveAmbiguous, when provided).
 * For FIRST_MENTION intent the deterministic lexical earliest stands.
 *
 * Returns { occurrences: {dated, undated}, surface, candidateCount,
 *           hydrations, scannedCount, durationMs, lexicalOccurrenceCount,
 *           relevantOccurrenceCount, rejectedOccurrenceCount,
 *           ambiguousOccurrenceCount, earliestLexicalEvidenceId,
 *           earliestRelevantEvidenceId, earliestRelevantTimestamp,
 *           rejectedCandidates, contextualDisambiguation,
 *           disambiguationModelCalls }.
 */
async function lookupEarliestOccurrence({
  db = getFirestore(),
  uid,
  projectId,
  terms = [],
  aliases = [],
  intent = "origin",
  resolveAmbiguous = null
} = {}) {
  const report = {
    occurrences: { dated: [], undated: [] },
    surface: "noun_manifest",
    candidateCount: 0,
    hydrations: 0,
    scannedCount: 0,
    durationMs: 0,
    lexicalOccurrenceCount: 0,
    relevantOccurrenceCount: 0,
    rejectedOccurrenceCount: 0,
    ambiguousOccurrenceCount: 0,
    earliestLexicalEvidenceId: null,
    earliestRelevantEvidenceId: null,
    earliestRelevantTimestamp: null,
    rejectedCandidates: [],
    contextualDisambiguation: false,
    disambiguationModelCalls: 0
  };
  const startedAt = Date.now();
  if (!uid || !projectId || !terms.length) return report;

  const searchTerms = [...new Set([...terms, ...aliases].filter(Boolean))];
  const disambiguate = intent === "origin";

  // Fast pre-pass: the noun manifests may already name candidate artifacts.
  const manifestRefs = new Set();
  for (const term of searchTerms) {
    const found = await findNounInManifests(db, uid, projectId, term.toLowerCase()).catch(() => null);
    if (!found) continue;
    for (const ref of found.evidenceRefs || []) manifestRefs.add(ref);
  }
  if (!manifestRefs.size) report.surface = "noun_manifest_miss";

  // Authoritative pass: chronological scan with full hydration. For origin
  // intent the scan CONTINUES past irrelevant lexical matches; it stops when
  // enough relevant candidates exist or the safety budget is exhausted.
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  const records = await readProjectArtifacts(projectBase).catch(() => []);
  report.scannedCount = records.length;

  const ordered = records
    .map((record) => ({
      id: record.id,
      sourceId: record.data?.sourceId || record.id,
      data: record.data || {},
      timestampMs: (() => { const info = getChronosTimestampInfo(record.data || {}); return info ? info.timestampMs : null; })()
    }))
    .sort((a, b) => {
      const am = Number.isFinite(a.timestampMs) ? a.timestampMs : Number.MAX_SAFE_INTEGER;
      const bm = Number.isFinite(b.timestampMs) ? b.timestampMs : Number.MAX_SAFE_INTEGER;
      return (am - bm) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    });

  const datedMatches = [];
  const undatedMatches = [];
  const relevantDated = [];
  const rejected = [];
  const uncertain = [];
  let earliestLexical = null;
  let firstLexicalTimestamp = null;
  const bucket = getStorageBucket();

  async function hydrate(record) {
    report.hydrations++;
    const data = record.data;
    let content = artifactEvidenceContent({ ...data, artifactId: record.id });
    if ((!content || content.length < 20) && data.payloads) {
      content = await resolveTextPayload(data, { fieldName: "extractedContent", bucket }).catch(() => "");
    }
    if (!content) content = String(data.searchableContent || data.preview || "");
    return content.slice(0, MAX_CONTENT_CHARS);
  }

  function makeOccurrence(record, content, found) {
    const first = found.reduce((a, b) => (b.index < a.index ? b : a));
    const context = extractRelevantSnippet(content, [first.term], CONTEXT_CHARS);
    return {
      artifactId: record.id,
      sourceId: record.sourceId,
      matchedTerm: first.term,
      matchedText: first.matchedText,
      index: first.index,
      context,
      timestampMs: record.timestampMs,
      timestamp: record.timestampMs ? new Date(record.timestampMs).toISOString() : null,
      timestampField: null
    };
  }

  let index = 0;
  while (index < ordered.length && report.hydrations < MAX_HYDRATIONS) {
    const done =
      !disambiguate ? datedMatches.length >= 3
        : relevantDated.length >= MAX_RELEVANT_CANDIDATES;
    if (done) break;
    const batchEnd = Math.min(index + HYDRATION_CONCURRENCY, ordered.length);
    const batch = ordered.slice(index, batchEnd);
    const contents = await Promise.all(batch.map((record) => hydrate(record).catch(() => "")));
    for (let i = 0; i < batch.length; i++) {
      const record = batch[i];
      const content = contents[i];
      const found = findOccurrencesInText(content, searchTerms);
      if (found.length) {
        const occurrence = makeOccurrence(record, content, found);
        report.lexicalOccurrenceCount++;
        if (!earliestLexical) {
          earliestLexical = occurrence;
          firstLexicalTimestamp = occurrence.timestampMs;
        }
        const isDated = Number.isFinite(record.timestampMs) && record.timestampMs > 0;
        if (isDated) datedMatches.push(occurrence);
        else undatedMatches.push(occurrence);

        if (disambiguate && isDated) {
          const relevance = classifyOccurrenceRelevance({
            context: occurrence.context,
            subject: searchTerms[0],
            matchedText: occurrence.matchedText
          });
          if (relevance === "RELEVANT") {
            relevantDated.push(occurrence);
          } else if (relevance === "IRRELEVANT") {
            rejected.push({ evidenceId: record.id, reason: "common_noun_context", timestamp: occurrence.timestamp });
            if (rejected.length <= MAX_REJECTED_DIAGNOSTICS) report.rejectedCandidates.push({ evidenceId: record.id, reason: "common_noun_context" });
          } else {
            uncertain.push(occurrence);
            if (uncertain.length > MAX_UNCERTAIN_STASH) uncertain.shift();
          }
        }
      }
    }
    index = batchEnd;
  }

  // Bounded disambiguation: a single model call resolves the stashed
  // UNCERTAIN contexts when the scan produced too few relevant candidates.
  if (disambiguate && relevantDated.length < MAX_RELEVANT_CANDIDATES && uncertain.length && typeof resolveAmbiguous === "function") {
    report.contextualDisambiguation = true;
    try {
      const accepted = await resolveAmbiguous({
        question: null,
        subject: searchTerms[0],
        candidates: uncertain.map((o) => ({ id: o.artifactId, timestamp: o.timestamp, context: o.context.slice(0, 300) }))
      });
      report.disambiguationModelCalls++;
      const acceptedIds = new Set(Array.isArray(accepted) ? accepted : []);
      for (const occurrence of uncertain) {
        if (acceptedIds.has(occurrence.artifactId)) relevantDated.push(occurrence);
        else rejected.push({ evidenceId: occurrence.artifactId, reason: "model_rejected" });
      }
    } catch (_) {
      // Disambiguation failure preserves uncertainty; the scan result stands.
    }
  }

  if (disambiguate) {
    relevantDated.sort((a, b) =>
      (a.timestampMs - b.timestampMs) ||
      (a.artifactId < b.artifactId ? -1 : a.artifactId > b.artifactId ? 1 : 0)
    );
    report.relevantOccurrenceCount = relevantDated.length;
    report.rejectedOccurrenceCount = rejected.length;
    report.ambiguousOccurrenceCount = report.contextualDisambiguation ? 0 : uncertain.length;
    report.earliestLexicalEvidenceId = earliestLexical ? earliestLexical.artifactId : null;
    if (relevantDated.length) {
      report.earliestRelevantEvidenceId = relevantDated[0].artifactId;
      report.earliestRelevantTimestamp = relevantDated[0].timestamp;
    }
    report.occurrences.dated = relevantDated;
    report.occurrences.undated = undatedMatches;
    if (!relevantDated.length && report.hydrations >= MAX_HYDRATIONS) {
      report.surface = "contextual_budget_exhausted";
    }
  } else {
    report.occurrences.dated = datedMatches;
    report.occurrences.undated = undatedMatches;
    if (!datedMatches.length && report.hydrations >= MAX_HYDRATIONS) {
      report.surface = "hydration_budget_exhausted";
    }
  }
  report.durationMs = Date.now() - startedAt;
  return report;
}

function getStorageBucket() {
  try {
    return require("firebase-admin/storage").getStorage().bucket();
  } catch (_) {
    return null;
  }
}

module.exports = {
  findOccurrencesInText,
  classifyOriginContext,
  classifyOccurrenceRelevance,
  orderOccurrences,
  occurrencesFromCandidates,
  lookupEarliestOccurrence,
  MAX_HYDRATIONS,
  MAX_RELEVANT_CANDIDATES
};
