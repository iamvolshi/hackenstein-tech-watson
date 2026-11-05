/**
 * SHERLOCK case indexing readiness — Ask Sherlock evidence gate.
 *
 * Ask Sherlock must never present a partial-case answer as if it searched the
 * completed case. Canonical artifacts are created during Chronos ingestion
 * (sourceSignals: queued → building → complete). While any source is still
 * active (queued/building) or failed to complete, the canonical evidence set
 * is not authoritative, so Ask Sherlock blocks with an explicit message.
 */

const ACTIVE_STATUSES = new Set(["queued", "building"]);
const INCOMPLETE_STATUSES = new Set(["failed", "timed_out", "cancelled"]);
const COMPLETE_STATUSES = new Set(["complete", "complete_with_warnings"]);

/**
 * Pure classifier over source signal statuses. Each signal contributes its
 * chronosStatus (or legacy `status`) field.
 *
 * @param {Array<{status?: string, chronosStatus?: string, sourceId?: string}>} signals
 * @returns {{ ready: boolean, state: string, activeCount: number,
 *   incompleteCount: number, completeCount: number, activeSources: string[],
 *   incompleteSources: string[], reason: string }}
 */
function evaluateSourceSignals(signals = []) {
  const activeSources = [];
  const incompleteSources = [];
  let completeCount = 0;
  for (const signal of signals) {
    const status = String(signal.chronosStatus || signal.status || "").toLowerCase();
    const sourceId = String(signal.sourceId || signal.id || "source");
    if (ACTIVE_STATUSES.has(status)) activeSources.push(sourceId);
    else if (INCOMPLETE_STATUSES.has(status)) incompleteSources.push(sourceId);
    else if (COMPLETE_STATUSES.has(status)) completeCount++;
  }
  const ready = activeSources.length === 0 && incompleteSources.length === 0;
  let state = "complete";
  let reason = "All sources reached a complete indexing state.";
  if (activeSources.length > 0) {
    state = "indexing";
    reason = `Canonical artifacts are still being built (${activeSources.length} source${activeSources.length > 1 ? "s" : ""} indexing).`;
  } else if (incompleteSources.length > 0) {
    state = "incomplete";
    reason = `${incompleteSources.length} source${incompleteSources.length > 1 ? "s" : ""} did not complete indexing.`;
  }
  return {
    ready,
    state,
    activeCount: activeSources.length,
    incompleteCount: incompleteSources.length,
    completeCount,
    activeSources,
    incompleteSources,
    reason
  };
}

/**
 * Read the case's source signals and classify indexing readiness.
 * Empty signals (no Chronos lifecycle records) are treated as ready so
 * legacy ingestions keep working.
 *
 * @returns {Promise<{ready: boolean, state: string, reason: string, counts: object}>}
 */
async function checkIndexingReadiness({ db, uid, projectId }) {
  if (!db || !uid || !projectId) {
    return { ready: true, state: "unknown", reason: "No project context to gate on.", counts: null };
  }
  let signals = [];
  try {
    const snapshot = await db
      .collection("users").doc(uid)
      .collection("projects").doc(projectId)
      .collection("sourceSignals")
      .limit(50)
      .get();
    signals = (snapshot.docs || []).map((doc) => ({ id: doc.id, ...doc.data() }));
  } catch (error) {
    // Read failure is not evidence readiness — do not block on it.
    return { ready: true, state: "unknown", reason: "Indexing state could not be read.", counts: null };
  }
  const evaluated = evaluateSourceSignals(signals);
  return {
    ready: evaluated.ready,
    state: evaluated.state,
    reason: evaluated.reason,
    counts: {
      active: evaluated.activeCount,
      incomplete: evaluated.incompleteCount,
      complete: evaluated.completeCount
    }
  };
}

/**
 * Build the blocking response shown when the case is still indexing.
 * Never claims the case was searched completely.
 */
function buildIndexingWarningResponse(readiness) {
  const detail = readiness.state === "incomplete"
    ? `${readiness.counts?.incomplete || 0} source(s) did not complete indexing for this case. Retry or resolve those sources before asking for a completed-case answer.`
    : "Canonical artifacts are still being built for this case. Ask again after indexing finishes.";
  return {
    response: `This case is still indexing — I cannot search it completely yet. ${detail}`,
    confidence: {
      level: "insufficient",
      reason: `Indexing incomplete: ${readiness.reason}`
    }
  };
}

module.exports = {
  evaluateSourceSignals,
  checkIndexingReadiness,
  buildIndexingWarningResponse,
  ACTIVE_STATUSES,
  INCOMPLETE_STATUSES,
  COMPLETE_STATUSES
};
