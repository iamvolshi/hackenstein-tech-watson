/* ============================================
   Case cognition readiness — deterministic, READ-ONLY projection.
   Answers authoritatively: is ingestion / Chronos / nouns / ERIE /
   temporal summaries done for this case?

   Reads EXISTING canonical lifecycle state only:
     sources/{sid}.status                      (ingestion)
     sourceSignals/{sid}.chronosStatus         (Chronos)
     state/nounSummary                         (nouns)
     state/erieLedger                          (ERIE)
     state/chronosSummaryGeneration            (temporal summaries)

   It NEVER:
     - persists anything (no new ledger)
     - triggers processing
     - calls models
     - infers READY from elapsed time or from mere document existence.
   ============================================ */

const { getFirestore } = require("firebase-admin/firestore");

const STATES = Object.freeze({
  WAITING: "WAITING",
  BUILDING: "BUILDING",
  READY: "READY",
  FAILED: "FAILED"
});

const SIGNAL_TERMINAL_FAILED = new Set(["failed", "timed_out", "cancelled"]);
const SIGNAL_TERMINAL_OK = new Set(["complete", "complete_with_warnings"]);
const SIGNAL_ACTIVE = new Set(["queued", "building"]);

/**
 * PURE: project case cognition readiness from existing canonical state.
 * Deterministic: identical state -> identical projection.
 *
 * @param {Object} state
 *   sources: [{status}]
 *   signals: [{chronosStatus, status}]
 *   nounState: {status, discoveredNounCount, existenceNounCount, materializedNounCount}
 *   erieState: {status, eventsDiscovered, projectionsCreated, ...}
 *   summaryState: {status, counts: {day, week, month, year}, failedPeriods}
 * @returns {Object} {components, summaryFirst, caseCognition, counts}
 */
function projectCaseCognition({
  sources = [],
  signals = [],
  nounState = null,
  erieState = null,
  summaryState = null
} = {}) {
  // --- INGESTION ---
  let ingestion = STATES.WAITING;
  if (sources.length) {
    let anyActive = false;
    let anyFailed = false;
    for (const source of sources) {
      const status = String(source.status || "").toLowerCase();
      if (status === "extraction_failed" || status === "failed") anyFailed = true;
      else if (status !== "text_extracted") anyActive = true;
    }
    ingestion = anyFailed ? STATES.FAILED : anyActive ? STATES.BUILDING : STATES.READY;
  }

  // --- CHRONOS (from per-source signals) ---
  let chronos = STATES.WAITING;
  if (signals.length) {
    let anyActive = false;
    let anyFailed = false;
    for (const signal of signals) {
      const status = String(signal.chronosStatus || signal.status || "").toLowerCase();
      if (SIGNAL_TERMINAL_FAILED.has(status)) anyFailed = true;
      else if (SIGNAL_ACTIVE.has(status)) anyActive = true;
    }
    chronos = anyFailed ? STATES.FAILED : anyActive ? STATES.BUILDING : STATES.READY;
  }

  // --- NOUNS ---
  const nouns = stateOf(nounState);

  // --- ERIE ---
  const erie = stateOf(erieState);

  // --- TEMPORAL SUMMARIES ---
  let summaries = STATES.WAITING;
  if (summaryState) {
    const status = String(summaryState.status || "").toLowerCase();
    if (status === "complete") summaries = STATES.READY;
    else if (status === "building") summaries = STATES.BUILDING;
    else if (status === "partial" || status === "failed") summaries = STATES.FAILED;
  }

  const counts = {
    nouns: {
      discovered: nounState?.discoveredNounCount ?? null,
      existence: nounState?.existenceNounCount ?? null,
      materialized: nounState?.materializedNounCount ?? null
    },
    erie: {
      events: erieState?.eventsDiscovered ?? null,
      projections: erieState?.projectionsCreated ?? null,
      knownUnknowns: erieState?.currentKnownUnknownCount ?? null,
      conflicted: erieState?.conflictedProjectionCount ?? null,
      supersessions: erieState?.supersessionCount ?? null,
      dependencies: erieState?.dependenciesDiscovered ?? null,
      targets: erieState?.targets ?? null,
      criteria: erieState?.criteria ?? null,
      commitments: erieState?.commitments ?? null
    },
    summaries: {
      day: summaryState?.counts?.day ?? null,
      week: summaryState?.counts?.week ?? null,
      month: summaryState?.counts?.month ?? null,
      year: summaryState?.counts?.year ?? null
    },
    summaryFailedPeriods: Array.isArray(summaryState?.failedPeriods) ? summaryState.failedPeriods.length : 0
  };

  // --- SUMMARY-FIRST capability ---
  let summaryFirst = STATES.WAITING;
  if (chronos === STATES.READY && summaries === STATES.READY) summaryFirst = STATES.READY;
  else if (chronos === STATES.FAILED || summaries === STATES.FAILED) summaryFirst = STATES.FAILED;
  else if (chronos === STATES.BUILDING || summaries === STATES.BUILDING) summaryFirst = STATES.BUILDING;
  else if (chronos === STATES.READY || summaries === STATES.READY) summaryFirst = STATES.BUILDING;

  // --- CASE COGNITION aggregate ---
  const components = { ingestion, chronos, nouns, erie, summaries };
  let caseCognition = STATES.WAITING;
  const values = Object.values(components);
  if (values.some((s) => s === STATES.FAILED)) caseCognition = STATES.FAILED;
  else if (values.every((s) => s === STATES.READY)) caseCognition = STATES.READY;
  else if (values.some((s) => s === STATES.BUILDING)) caseCognition = STATES.BUILDING;

  return {
    components,
    summaryFirst,
    caseCognition,
    counts
  };
}

function stateOf(doc) {
  if (!doc) return STATES.WAITING;
  const status = String(doc.status || "").toLowerCase();
  if (status === "ready") return STATES.READY;
  if (status === "building") return STATES.BUILDING;
  if (status === "failed") return STATES.FAILED;
  return STATES.WAITING;
}

/**
 * PURE: disclosure note for Ask Sherlock when cognition is incomplete.
 * Distinguishes "processing has not finished" from "the completed evidence
 * does not establish an answer". Returns null when cognition is READY.
 */
function buildCognitionNote({ cognition, isTemporalQuestion = false }) {
  if (!cognition) return null;
  const chronos = cognition.components?.chronos;
  const summaries = cognition.components?.summaries;
  const erie = cognition.components?.erie;
  if (!isTemporalQuestion) {
    if (erie === STATES.FAILED || chronos === STATES.FAILED || summaries === STATES.FAILED) {
      return "Case cognition failed to complete for this case, so this investigation may be incomplete.";
    }
    return null;
  }
  if (chronos === STATES.FAILED || summaries === STATES.FAILED) {
    return "The temporal index required for this investigation has not completed for this case.";
  }
  if (chronos === STATES.BUILDING || summaries === STATES.BUILDING) {
    return "Chronos is still processing this case, so the temporal investigation is not complete yet.";
  }
  return null;
}

/**
 * BOUNDED read of existing canonical lifecycle state for a project.
 * ~3 state docs + bounded sources/signals lists. Read-only; no writes.
 */
async function readCaseCognition({ db = getFirestore(), uid, projectId }) {
  if (!uid || !projectId) {
    return projectCaseCognition({});
  }
  const projectBase = db.collection("users").doc(uid).collection("projects").doc(projectId);
  let sources = [];
  let signals = [];
  let nounState = null;
  let erieState = null;
  let summaryState = null;
  try {
    const [sourceSnap, signalSnap, nounSnap, erieSnap, summarySnap] = await Promise.all([
      projectBase.collection("sources").limit(50).get().catch(() => null),
      projectBase.collection("sourceSignals").limit(50).get().catch(() => null),
      projectBase.collection("state").doc("nounSummary").get().catch(() => null),
      projectBase.collection("state").doc("erieLedger").get().catch(() => null),
      projectBase.collection("state").doc("chronosSummaryGeneration").get().catch(() => null)
    ]);
    sources = (sourceSnap?.docs || []).map((d) => d.data());
    signals = (signalSnap?.docs || []).map((d) => d.data());
    nounState = nounSnap?.exists ? nounSnap.data() : null;
    erieState = erieSnap?.exists ? erieSnap.data() : null;
    summaryState = summarySnap?.exists ? summarySnap.data() : null;
  } catch (_) {
    // A readiness read failure must never break the caller; the projection
    // falls back to the state it did observe.
  }
  return projectCaseCognition({ sources, signals, nounState, erieState, summaryState });
}

module.exports = {
  STATES,
  projectCaseCognition,
  buildCognitionNote,
  readCaseCognition
};
