/* ============================================
   Case cognition readiness — PURE deterministic model.
   Read-only projection over existing canonical lifecycle state:
   sources, sourceSignals, state/nounSummary, state/erieLedger,
   state/chronosSummaryGeneration. Never triggers processing,
   never calls models, never persists. Mirrored by
   functions/caseCognitionReadiness.js (identical rules).
   ============================================ */

export const STATES = Object.freeze({
  WAITING: "WAITING",
  BUILDING: "BUILDING",
  READY: "READY",
  FAILED: "FAILED"
});

const SIGNAL_TERMINAL_FAILED = new Set(["failed", "timed_out", "cancelled"]);
const SIGNAL_ACTIVE = new Set(["queued", "building"]);

function stateOf(doc) {
  if (!doc) return STATES.WAITING;
  const status = String(doc.status || "").toLowerCase();
  if (status === "ready") return STATES.READY;
  if (status === "building") return STATES.BUILDING;
  if (status === "failed") return STATES.FAILED;
  return STATES.WAITING;
}

/**
 * PURE: deterministic projection. Identical state -> identical projection.
 */
export function projectCaseCognition({
  sources = [],
  signals = [],
  nounState = null,
  erieState = null,
  summaryState = null
} = {}) {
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

  const nouns = stateOf(nounState);
  const erie = stateOf(erieState);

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

  let summaryFirst = STATES.WAITING;
  if (chronos === STATES.READY && summaries === STATES.READY) summaryFirst = STATES.READY;
  else if (chronos === STATES.FAILED || summaries === STATES.FAILED) summaryFirst = STATES.FAILED;
  else if (chronos === STATES.BUILDING || summaries === STATES.BUILDING) summaryFirst = STATES.BUILDING;
  else if (chronos === STATES.READY || summaries === STATES.READY) summaryFirst = STATES.BUILDING;

  const components = { ingestion, chronos, nouns, erie, summaries };
  const values = Object.values(components);
  let caseCognition = STATES.WAITING;
  if (values.some((s) => s === STATES.FAILED)) caseCognition = STATES.FAILED;
  else if (values.every((s) => s === STATES.READY)) caseCognition = STATES.READY;
  else if (values.some((s) => s === STATES.BUILDING)) caseCognition = STATES.BUILDING;

  return { components, summaryFirst, caseCognition, counts };
}

/**
 * PURE: terminal CURRENT STATE label for a case cognition state.
 * Uses existing product vocabulary. Historical agent decisions never
 * determine this — only the authoritative readiness projection does.
 */
export function cognitionStateLabel(state) {
  if (state === STATES.WAITING) return "Waiting";
  if (state === STATES.BUILDING) return "Processing";
  if (state === STATES.READY) return "Ready for review";
  if (state === STATES.FAILED) return "Processing issue";
  return "Waiting";
}

/**
 * PURE: disclosure note for Ask Sherlock when cognition is incomplete.
 * Distinguishes "processing has not finished" from "the completed evidence
 * does not establish an answer". Returns null when cognition is READY.
 */
export function buildCognitionNote({ cognition, isTemporalQuestion = false }) {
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
