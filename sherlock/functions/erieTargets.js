/**
 * SHERLOCK ERIE PROTOTYPE — targets, criteria, satisfaction.
 *
 * The next cognitive progression: WHAT WAS SUPPOSED TO HAPPEN (target),
 * WHAT DETERMINES ACCEPTANCE (criteria), and whether the available evidence
 * establishes satisfaction. Deterministic, precision-first, evidence-backed:
 *
 *   TARGETS COME FROM EVIDENCE. CRITERIA COME FROM EVIDENCE.
 *   SATISFACTION COMES FROM EVIDENCE. ERIE NEVER DECIDES WHAT SHOULD COUNT.
 *
 * ACCEPTANCE = SATISFACTION OF CRITERIA — and satisfaction is NOT boolean:
 *   target states: unknown | partial | satisfied | unsatisfied | conflicted
 *   criterion states: unknown | satisfied | unsatisfied | conflicted
 *
 * A target without criteria is valid partial knowledge and is NEVER
 * automatically satisfied. Unknown is never unsatisfied. Criteria
 * completeness is represented explicitly; final satisfaction is only claimed
 * when completeness is defensible. Required and optional criteria are
 * distinct; optional criteria never block acceptance. Satisfaction history
 * is preserved as evidence evolves (reusing the prototype's contradiction
 * and chronology discipline). No LLM anywhere.
 */

const crypto = require("crypto");
const { getFirestore } = require("firebase-admin/firestore");

// Shared helpers (local copies — no circular require with erieLedger).
function contentHash(value) {
  return crypto.createHash("sha256").update(JSON.stringify(value)).digest("hex").slice(0, 24);
}

const TEMPORAL_STRENGTH = { current: 3, late: 2, none: 1, early: 0 };
const TEMPORAL_CURRENT_RE = /\b(now|currently|these days|at present|still|today)\b/i;
const TEMPORAL_LATE_RE = /\b(later|then|afterwards|after that|eventually|subsequently|finally|next|following that|soon after)\b/i;
const TEMPORAL_EARLY_RE = /\b(first|initially|originally|at first)\b/i;

function temporalSignal(sentence) {
  if (TEMPORAL_CURRENT_RE.test(sentence)) return "current";
  if (TEMPORAL_LATE_RE.test(sentence)) return "late";
  if (TEMPORAL_EARLY_RE.test(sentence)) return "early";
  return null;
}

function toSentence(text) {
  return String(text || "").trim().replace(/\s+/g, " ").slice(0, 400);
}

const TYPE = "sherlock_erie_prototype";
const TARGET_SCHEMA_VERSION = 1;
const CRITERION_SCHEMA_VERSION = 1;

const REQ_REQUIRED = "required";
const REQ_OPTIONAL = "optional";

const CRIT_UNKNOWN = "unknown";
const CRIT_SATISFIED = "satisfied";
const CRIT_UNSATISFIED = "unsatisfied";
const CRIT_CONFLICTED = "conflicted";

const TARGET_UNKNOWN = "unknown";
const TARGET_PARTIAL = "partial";
const TARGET_SATISFIED = "satisfied";
const TARGET_UNSATISFIED = "unsatisfied";
const TARGET_CONFLICTED = "conflicted";

const COMPLETENESS_COMPLETE = "complete";
const COMPLETENESS_INCOMPLETE = "incomplete";
const COMPLETENESS_UNKNOWN = "unknown";

const MAX_TARGETS_PER_ARTIFACT = 40;
const MAX_CRITERIA_PER_TARGET = 12;
const MAX_HISTORY_STAGES = 12;

// Target extraction: explicit intent language only. Speculative language is
// never a target.
const TARGET_INTENT_RE = /(?:we|they|the\s+(?:team|company|org(?:anization)?|group)|you|i)\s+(?:need to|must|have to|are required to|want to)\s+([A-Za-z][A-Za-z0-9'\-]*(?:\s+[A-Za-z0-9'\-]+){1,14})/i;
const TARGET_GOAL_RE = /(?:the\s+)?(?:goal|objective|aim)\s+is\s+(?:to\s+)?([A-Za-z][A-Za-z0-9'\-]*(?:\s+[A-Za-z0-9'\-]+){1,14})/i;
const SPECULATION_RE = /\b(maybe|could|might|would be nice|ideally|if we|hypothetic|speculat|suggest|possibly|perhaps)\b/i;
const TARGET_ENTITY_RE = /^the\s+([A-Za-z][A-Za-z0-9'\-]*)\s+(?:needs to|must|has to)\s+(.+)$/i;

// Criterion extraction: explicit structural language, linked to a target by
// its leading identity word. The entity must be a real noun — never a
// pronoun (we/you/they/i) and never a determiner (the/a/an), which would
// swallow target-intent lines ("We need to launch...").
const CRITERION_ENTITY = "(?!(?:we|you|they|i|the|a|an)\\b)[A-Za-z][A-Za-z0-9'\\-]*";
const CRITERION_ONLY_IF_RE = new RegExp(`^(${CRITERION_ENTITY})\\s+only\\s+if\\s+(.+)$`, "i");
const CRITERION_REQUIRES_RE = new RegExp(`^(${CRITERION_ENTITY})\\s+requires?\\s+(.+)$`, "i");
const CRITERION_MUST_RE = new RegExp(`^(${CRITERION_ENTITY})\\s+must\\s+(.+)$`, "i");
const CRITERION_NEEDS_RE = new RegExp(`^(${CRITERION_ENTITY})\\s+(?:needs? to|has to)\\s+(.+)$`, "i");
const CRITERION_OPTIONAL_RE = /\b(would be nice|nice to have|ideally|prefer(?:ably)?)\b/i;
const COMPLETENESS_RE = /^the\s+only\s+requirements?\s+(?:are|is)\s+(.+)$/i;
const COMPLETENESS_SINGLE_RE = /^the\s+only\s+(?:requirement|criterion)\s+is\s+(.+)$/i;

// Numeric criterion parsing: comparator + explicit threshold + unit.
const NUMERIC_LT_RE = /\b(?:below|under|less than|<)\s*(\d+(?:\.\d+)?)\s*(ms|s|sec|mb|gb|%)/i;
const NUMERIC_GT_RE = /\b(?:above|over|more than|>)\s*(\d+(?:\.\d+)?)\s*(ms|s|sec|mb|gb|%)/i;
const NUMERIC_OBSERVED_RE = /\b(?:measured|was|is|=)\s*(\d+(?:\.\d+)?)\s*(ms|s|sec|mb|gb|%)/i;

// Satisfaction vocabulary (narrow, deterministic).
const SATISFIED_RE = /\b(passed|passes|ok|healthy|confirmed|succeeded|successful|complete|green)\b/i;
const UNSATISFIED_RE = /\b(failed|failing|still failing|not passed|unhealthy|not ok|rejected|blocked)\b/i;

const STOPWORDS = new Set("a an the this that these those and or but in on at to for of with by from is are was were be been will would could should may might must not no nor if then else we you they i it its it's our your their so too very".split(/\s+/));

function normalize(text) {
  return String(text || "").trim().replace(/\s+/g, " ").toLowerCase().replace(/[.!?]+$/, "").slice(0, 120);
}

function targetId(caseId, normalizedTarget) {
  return `tgt_${contentHash({ caseId, target: normalizedTarget })}`;
}

function criterionId(targetIdValue, normalizedCriterion) {
  return `crit_${contentHash({ targetId: targetIdValue, criterion: normalizedCriterion })}`;
}

function significantWords(text) {
  return normalize(text).split(/\s+/).filter((w) => w.length >= 3 && !STOPWORDS.has(w)).slice(0, 4);
}

function parseNumericCriterion(text) {
  const lt = NUMERIC_LT_RE.exec(text);
  const gt = NUMERIC_GT_RE.exec(text);
  if (!lt && !gt) return null;
  const match = lt || gt;
  const comparator = lt ? "<" : ">";
  const subjectWords = significantWords(text.replace(lt || gt, " "));
  const subject = subjectWords[0] || "value";
  return { type: "numeric", subject, comparator, threshold: Number(match[1]), unit: match[2].toLowerCase() };
}

function splitCriterionList(text) {
  return String(text || "").split(/\s+(?:and|&)\s+|,\s*(?:and\s+)?/).map((s) => s.trim()).filter(Boolean);
}

// 4-char stem for deterministic requirement-overlap matching: "pass/passed/
// passing" -> "pass", "fail/failed/failing" -> "fail", "confirm/confirmed"
// -> "conf", "health/healthy" -> "heal".
function stem4(word) {
  return String(word || "").toLowerCase().slice(0, 4);
}

function wordStems(text) {
  return new Set(significantWords(text).map(stem4));
}

function stemsOverlap(a, b) {
  const sa = wordStems(a);
  const sb = wordStems(b);
  for (const s of sa) if (sb.has(s)) return true;
  return false;
}

/**
 * Pure target/criterion extraction from one artifact's lines.
 * Returns { targets, criteria, completenessLines } — local, deterministic.
 */
function extractTargetCognitionFromRecord(record) {
  const data = record.data || {};
  const artifactId = record.id;
  const content = data.extractedContent || data.searchableContent || data.preview || "";
  const targets = [];
  const criteria = [];
  const completenessLines = [];
  if (!content.trim()) return { targets, criteria, completenessLines };

  const lines = content.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  for (const line of lines) {
    if (SPECULATION_RE.test(line)) continue;
    const sentence = toSentence(line);

    // Target-intent lines first: "We need to launch..." is a TARGET, never a
    // criterion line.
    if (TARGET_INTENT_RE.test(sentence) || TARGET_GOAL_RE.test(sentence)) {
      const targetMatch = TARGET_INTENT_RE.exec(sentence) || TARGET_GOAL_RE.exec(sentence);
      const targetText = (targetMatch[1] || "").replace(/^(to|the)\s+/i, "").trim();
      targets.push({ artifactId, targetText, line: sentence });
      continue;
    }

    let match = TARGET_ENTITY_RE.exec(sentence);
    if (match) {
      const entity = match[1];
      targets.push({ artifactId, targetText: entity, line: sentence });
      criteria.push({ artifactId, targetWord: entity.toLowerCase(), criterionText: match[2], strength: REQ_REQUIRED, line: sentence });
      continue;
    }
    match = CRITERION_ONLY_IF_RE.exec(sentence);
    if (match) {
      const targetWord = match[1].toLowerCase();
      for (const criterionText of splitCriterionList(match[2])) {
        criteria.push({ artifactId, targetWord, criterionText, strength: REQ_REQUIRED, line: sentence });
      }
      continue;
    }
    match = CRITERION_REQUIRES_RE.exec(sentence);
    if (match) {
      criteria.push({ artifactId, targetWord: match[1].toLowerCase(), criterionText: match[2], strength: REQ_REQUIRED, line: sentence });
      continue;
    }
    match = CRITERION_MUST_RE.exec(sentence);
    if (match) {
      criteria.push({ artifactId, targetWord: match[1].toLowerCase(), criterionText: match[2], strength: REQ_REQUIRED, line: sentence });
      continue;
    }
    match = CRITERION_NEEDS_RE.exec(sentence);
    if (match) {
      criteria.push({ artifactId, targetWord: match[1].toLowerCase(), criterionText: match[2], strength: REQ_REQUIRED, line: sentence });
      continue;
    }
    match = COMPLETENESS_RE.exec(sentence) || COMPLETENESS_SINGLE_RE.exec(sentence);
    if (match) {
      for (const criterionText of splitCriterionList(match[1])) {
        // The completeness list's leading entity identifies the target word.
        const firstWord = (criterionText.split(/\s+/)[0] || "").toLowerCase();
        criteria.push({ artifactId, targetWord: firstWord, criterionText, strength: REQ_REQUIRED, line: sentence });
      }
      completenessLines.push({ artifactId, line: sentence, complete: true });
      continue;
    }
  }

  return {
    targets: targets.slice(0, MAX_TARGETS_PER_ARTIFACT),
    criteria,
    completenessLines
  };
}

/**
 * Satisfaction evaluation for a criterion against the case's evidence lines.
 * Deterministic vocabulary matching; no semantics beyond the narrow lexicon.
 * Lines that ESTABLISH the criterion are never counted as satisfaction
 * evidence ("Launch only if ... is confirmed" is a requirement, not a
 * verification).
 * Returns { state, satisfactionEvidenceRefs, historyStages }.
 */
function evaluateCriterionSatisfaction(criterion, artifactLines, excludedLines = new Set()) {
  const keys = criterion.keyWords;
  const evidence = [];
  for (const line of artifactLines) {
    if (excludedLines.has(line)) continue;
    const lower = line.toLowerCase();
    const keyHit = keys.length === 0 || keys.some((k) => lower.includes(k));
    if (!keyHit) continue;
    if (criterion.numeric) {
      const observed = NUMERIC_OBSERVED_RE.exec(line);
      if (!observed) continue;
      if (observed[2].toLowerCase() !== criterion.numeric.unit) continue; // incompatible units: no evaluation
      const value = Number(observed[1]);
      const satisfied = criterion.numeric.comparator === "<" ? value < criterion.numeric.threshold : value > criterion.numeric.threshold;
      evidence.push({ line, state: satisfied ? CRIT_SATISFIED : CRIT_UNSATISFIED, value, temporal: temporalSignal(line) });
      continue;
    }
    if (SATISFIED_RE.test(line)) evidence.push({ line, state: CRIT_SATISFIED, temporal: temporalSignal(line) });
    else if (UNSATISFIED_RE.test(line)) evidence.push({ line, state: CRIT_UNSATISFIED, temporal: temporalSignal(line) });
  }
  if (!evidence.length) return { state: CRIT_UNKNOWN, satisfactionEvidenceRefs: [], historyStages: [] };

  const satisfiedEv = evidence.filter((e) => e.state === CRIT_SATISFIED);
  const unsatisfiedEv = evidence.filter((e) => e.state === CRIT_UNSATISFIED);

  const strengthOf = (e) => (e.temporal ? TEMPORAL_STRENGTH[e.temporal] ?? TEMPORAL_STRENGTH.none : TEMPORAL_STRENGTH.none);
  let state;
  let historyStages = [];
  if (satisfiedEv.length && unsatisfiedEv.length) {
    const strongest = (list) => Math.max(...list.map(strengthOf));
    const sMax = strongest(satisfiedEv);
    const uMax = strongest(unsatisfiedEv);
    if (sMax !== uMax) {
      // Chronology resolves: the stronger temporal class is current.
      const current = sMax > uMax ? CRIT_SATISFIED : CRIT_UNSATISFIED;
      const previous = sMax > uMax ? CRIT_UNSATISFIED : CRIT_SATISFIED;
      state = current;
      historyStages = [
        { stage: previous, evidenceLine: (sMax > uMax ? unsatisfiedEv : satisfiedEv)[0].line },
        { stage: current, evidenceLine: (sMax > uMax ? satisfiedEv : unsatisfiedEv)[0].line }
      ];
    } else {
      state = CRIT_CONFLICTED;
      historyStages = [
        { stage: CRIT_SATISFIED, evidenceLine: satisfiedEv[0].line },
        { stage: CRIT_UNSATISFIED, evidenceLine: unsatisfiedEv[0].line },
        { stage: CRIT_CONFLICTED, evidenceLine: evidence[evidence.length - 1].line }
      ];
    }
  } else if (satisfiedEv.length) {
    state = CRIT_SATISFIED;
    historyStages = [{ stage: CRIT_SATISFIED, evidenceLine: satisfiedEv[0].line }];
  } else {
    state = CRIT_UNSATISFIED;
    historyStages = [{ stage: CRIT_UNSATISFIED, evidenceLine: unsatisfiedEv[0].line }];
  }
  return {
    state,
    satisfactionEvidenceRefs: evidence.map((e) => e.line).slice(0, 8),
    historyStages: historyStages.slice(0, MAX_HISTORY_STAGES)
  };
}

/**
 * Pure assembly: artifact records -> targets + criteria with ids, states,
 * history, and target satisfaction. Deterministic; artifact-id order stable.
 */
function assembleTargetCognition(orderedRecords) {
  const targets = new Map();
  const criteria = new Map();
  const completeness = new Map(); // targetId -> complete|incomplete|unknown
  const completenessEntries = []; // { line, listTexts }
  const artifactLines = new Map(); // artifactId -> [lines]
  const artifactTargetWords = new Map(); // targetWord -> targetId (case-level)

  // Pass 1: targets + criteria extraction + completeness.
  for (const record of orderedRecords) {
    const artifactId = record.id;
    const lines = [];
    const content = record.data?.extractedContent || record.data?.searchableContent || record.data?.preview || "";
    for (const line of String(content).split(/\r?\n/)) {
      const trimmed = line.trim();
      if (trimmed) lines.push(toSentence(trimmed));
    }
    artifactLines.set(artifactId, lines);
    const { targets: extractedTargets, criteria: extractedCriteria, completenessLines } = extractTargetCognitionFromRecord(record);

    for (const t of extractedTargets) {
      const normalizedTarget = normalize(t.targetText.replace(/^(to|the)\s+/i, ""));
      if (!normalizedTarget) continue;
      const id = targetId(record.data?.caseId || "case", normalizedTarget);
      if (!targets.has(id)) {
        targets.set(id, {
          targetId: id,
          artifactId,
          target: t.targetText.trim(),
          normalizedTarget,
          evidenceRefs: [{ artifactId, line: t.line }],
          criterionIds: [],
          satisfactionState: TARGET_UNKNOWN,
          satisfactionHistory: [],
          criteriaCompleteness: COMPLETENESS_UNKNOWN
        });
      } else {
        targets.get(id).evidenceRefs.push({ artifactId, line: t.line });
      }
      const firstWord = normalizedTarget.split(/\s+/)[0];
      artifactTargetWords.set(firstWord, id);
    }

    for (const c of extractedCriteria) {
      const targetIdValue = artifactTargetWords.get(c.targetWord);
      if (!targetIdValue) continue; // precision: criterion must link to a known target
      const numeric = parseNumericCriterion(c.criterionText);
      const keyWords = numeric ? [numeric.subject] : significantWords(c.criterionText);
      const normalizedCriterion = normalize(c.criterionText);
      const id = criterionId(targetIdValue, normalizedCriterion);
      if (!criteria.has(id)) {
        criteria.set(id, {
          criterionId: id,
          targetId: targetIdValue,
          artifactId: c.artifactId,
          criterion: c.criterionText.trim(),
          normalizedCriterion,
          requirementStrength: c.strength,
          numeric,
          keyWords,
          criterionEvidenceRefs: [{ artifactId: c.artifactId, line: c.line }],
          state: CRIT_UNKNOWN,
          satisfactionEvidenceRefs: [],
          satisfactionHistory: []
        });
      } else {
        criteria.get(id).criterionEvidenceRefs.push({ artifactId: c.artifactId, line: c.line });
      }
      const target = targets.get(targetIdValue);
      if (target && !target.criterionIds.includes(id)) target.criterionIds.push(id);
    }

    for (const cl of completenessLines) {
      const listTexts = splitCriterionList(cl.line.replace(/^the\s+only\s+requirements?\s+(?:are|is)\s+/i, "").replace(/^the\s+only\s+(?:requirement|criterion)\s+is\s+/i, ""));
      completenessEntries.push({ line: cl.line, listTexts });
    }
  }

  // Completeness linking: a "the only requirements are X and Y" line applies
  // to the targets whose criteria overlap the listed requirements. It also
  // re-establishes those criteria (same criterion, new provenance line).
  for (const entry of completenessEntries) {
    for (const listText of entry.listTexts) {
      const matches = [...criteria.values()].filter((c) => stemsOverlap(c.normalizedCriterion, listText));
      for (const criterion of matches) {
        if (!criterion.criterionEvidenceRefs.some((r) => r.line === entry.line)) {
          criterion.criterionEvidenceRefs.push({ artifactId: criterion.artifactId, line: entry.line });
        }
        completeness.set(criterion.targetId, COMPLETENESS_COMPLETE);
      }
    }
  }

  // Pass 2: satisfaction evaluation (all artifact lines per criterion).
  // Lines that establish criteria or completeness are never satisfaction
  // evidence.
  const allLines = [];
  for (const lines of artifactLines.values()) allLines.push(...lines);
  const excludedLines = new Set();
  for (const criterion of criteria.values()) {
    for (const ref of criterion.criterionEvidenceRefs) excludedLines.add(ref.line);
  }
  for (const entry of completenessEntries) excludedLines.add(entry.line);
  for (const criterion of criteria.values()) {
    const evaluation = evaluateCriterionSatisfaction(criterion, allLines, excludedLines);
    criterion.state = evaluation.state;
    criterion.satisfactionEvidenceRefs = evaluation.satisfactionEvidenceRefs;
    if (evaluation.historyStages.length) criterion.satisfactionHistory = evaluation.historyStages;
    else criterion.satisfactionHistory = [{ stage: criterion.state, evidenceLine: null }];
  }

  // Pass 3: target satisfaction aggregation (required criteria only).
  for (const target of targets.values()) {
    const criterionList = target.criterionIds.map((id) => criteria.get(id)).filter(Boolean);
    const required = criterionList.filter((c) => c.requirementStrength === REQ_REQUIRED);
    const history = [];
    const computeState = () => {
      if (!required.length) return TARGET_UNKNOWN;
      if (required.some((c) => c.state === CRIT_CONFLICTED)) return TARGET_CONFLICTED;
      if (required.some((c) => c.state === CRIT_UNSATISFIED)) return TARGET_UNSATISFIED;
      const allSatisfied = required.every((c) => c.state === CRIT_SATISFIED);
      const completenessState = completeness.get(target.targetId) || COMPLETENESS_UNKNOWN;
      if (allSatisfied && completenessState === COMPLETENESS_COMPLETE) return TARGET_SATISFIED;
      if (allSatisfied) return TARGET_PARTIAL; // evaluation incomplete: completeness not defensible
      if (required.some((c) => c.state === CRIT_SATISFIED)) return TARGET_PARTIAL;
      return TARGET_UNKNOWN;
    };
    const state = computeState();
    target.satisfactionState = state;
    target.criteriaCompleteness = completeness.get(target.targetId) || COMPLETENESS_UNKNOWN;
    history.push({ stage: state, criterionStates: required.map((c) => ({ criterionId: c.criterionId, state: c.state })) });
    target.satisfactionHistory = history.slice(0, MAX_HISTORY_STAGES);
  }

  return { targets: [...targets.values()], criteria: [...criteria.values()] };
}

module.exports = {
  TYPE,
  TARGET_SCHEMA_VERSION,
  CRITERION_SCHEMA_VERSION,
  REQ_REQUIRED,
  REQ_OPTIONAL,
  CRIT_UNKNOWN,
  CRIT_SATISFIED,
  CRIT_UNSATISFIED,
  CRIT_CONFLICTED,
  TARGET_UNKNOWN,
  TARGET_PARTIAL,
  TARGET_SATISFIED,
  TARGET_UNSATISFIED,
  TARGET_CONFLICTED,
  COMPLETENESS_COMPLETE,
  COMPLETENESS_INCOMPLETE,
  COMPLETENESS_UNKNOWN,
  targetId,
  criterionId,
  extractTargetCognitionFromRecord,
  evaluateCriterionSatisfaction,
  assembleTargetCognition
};
