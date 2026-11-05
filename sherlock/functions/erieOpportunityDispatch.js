/* ============================================
   ERIE opportunity dispatch — deterministic adapter.
   Translates EXISTING deterministic ERIE epistemic state into derived
   investigative work opportunities and routes them to EXISTING agents via
   the EXISTING task mechanism. No new agent, no new ledger, no new
   cognition, no truth authority.

   ARCHITECTURAL BOUNDARY (must hold):
   - Opportunity discovery is deterministic: identical ERIE state produces
     identical opportunities with identical identities. No Gemini.
   - Agents NEVER write into ERIE. They investigate existing canonical
     evidence; ERIE evaluates what evidence establishes.
   - Same unresolved state -> one active investigative task. Terminal open,
     refresh, unchanged rebuild, repeated orchestration: no duplicate.
   - A completed investigation is NOT automatically recreated (no invented
     retry scheduling). Re-dispatch is human-triggered via onCall.
   ============================================ */

const { logger } = require("firebase-functions/v2");
const chronosSummary = require("./chronosSummaryGenerator");
const { getPeriodKeys } = chronosSummary;

const TYPE_KNOWN_UNKNOWN = "known_unknown";
const TYPE_CONTRADICTION = "contradiction";

// Task lifecycle states that mean the opportunity is already being worked.
const ACTIVE_TASK_STATUSES = Object.freeze([
  "pending", "claimed", "running", "waiting"
]);

// Fixed type priority (only when multiple signal types are implemented).
const PRIORITY_BY_TYPE = Object.freeze({
  contradiction: { basis: "contradiction", rank: 0 },
  known_unknown: { basis: "known_unknown", rank: 1 }
});

/**
 * PURE: derive investigative opportunities from existing ERIE projections.
 * Only state that creates investigative pressure produces an opportunity:
 * a known unknown (unresolved object) or an unresolved contradiction
 * (conflicted candidates). Noun existence, ordinary events, superseded
 * history, and zero commitments create nothing.
 *
 * Deterministic identity: opportunityId derives from the underlying
 * projection identity + opportunity type. Same unresolved state -> same
 * opportunity identity. Resolved state -> no opportunity.
 *
 * @param {Array} projections - erieProjections documents
 * @param {Object} [opts.eventsByProjection] - map projectionId -> supporting
 *   erieEvents (for bounded evidence context; optional, derived caller-side)
 * @param {Object} [opts.artifactTimestampsByProjection] - map projectionId ->
 *   artifactId -> canonical timestampMs (evidence-derived temporal context)
 * @returns {Array<{opportunityId, type, canonicalRef, subject, relation,
 *   unresolvedField, supportingEventIds, evidenceRefs, candidates,
 *   temporalContext, priorityBasis}>}
 */
function deriveOpportunities(projections = [], { eventsByProjection = null, artifactTimestampsByProjection = null } = {}) {
  if (!Array.isArray(projections)) return [];
  const opportunities = [];

  for (const projection of projections) {
    const object = projection?.object || {};
    const isUnknown = object.state === "known_unknown";
    const isConflict = object.state === "conflicted";
    if (!isUnknown && !isConflict) continue;

    const projectionId = projection.projectionId || projection.id;
    if (!projectionId) continue;

    const subject = projection.subject?.noun || projection.subject?.normalizedNoun || null;
    if (!subject) continue;

    const supportingEvents = (eventsByProjection && eventsByProjection[projectionId]) || [];
    const evidenceRefs = [];
    for (const event of supportingEvents) {
      for (const ref of event?.evidenceRefs || []) {
        const artifactId = ref?.artifactId;
        if (artifactId && !evidenceRefs.includes(artifactId)) {
          evidenceRefs.push(artifactId);
        }
      }
      if (evidenceRefs.length >= 8) break;
    }

    const type = isConflict ? TYPE_CONTRADICTION : TYPE_KNOWN_UNKNOWN;
    const candidates = isConflict
      ? (object.candidates || []).map((c) => c?.noun || c?.normalizedNoun).filter(Boolean)
      : [];

    opportunities.push({
      opportunityId: `opp_${isConflict ? "conflict" : "unknown"}_${projectionId.replace(/^proj_/, "")}`,
      type,
      canonicalRef: projectionId,
      subject,
      relation: projection.relation || "relation",
      unresolvedField: isConflict ? "candidates" : "object",
      supportingEventIds: projection.supportingEventIds || [],
      evidenceRefs,
      candidates,
      temporalContext: temporalContextFromEvidence({
        events: supportingEvents,
        artifactTimestamps: artifactTimestampsByProjection?.[projectionId] || {}
      }),
      priorityBasis: PRIORITY_BY_TYPE[type]
    });
  }

  // Deterministic ordering: fixed type priority, then stable identity.
  opportunities.sort((a, b) =>
    ((a.priorityBasis?.rank ?? 9) - (b.priorityBasis?.rank ?? 9)) ||
    (a.opportunityId < b.opportunityId ? -1 : a.opportunityId > b.opportunityId ? 1 : 0)
  );
  return opportunities;
}

/**
 * PURE: classify existing tasks for an opportunity.
 * @returns {{active: boolean, completed: boolean}}
 */
function taskStateForOpportunity(tasks = []) {
  let active = false;
  let completed = false;
  for (const task of tasks) {
    const status = String(task?.status || "");
    if (ACTIVE_TASK_STATUSES.includes(status)) active = true;
    else if (status === "complete" || status === "failed" || status === "escalated") completed = true;
  }
  return { active, completed };
}

/**
 * Resolve the case's canonical investigation (prefer non-chat_), matching
 * the same rule the Agent Decisions terminal and Ask Sherlock use.
 */
async function findCanonicalInvestigation(db, caseId) {
  if (!caseId || !db) return null;
  try {
    const snap = await db.collection("investigations").where("caseId", "==", caseId).limit(20).get();
    const docs = snap.docs.map((doc) => ({ id: doc.id, ...doc.data() }));
    return docs.find((doc) => !String(doc.id).startsWith("chat_")) || docs[0] || null;
  } catch (_) {
    return null;
  }
}

/**
 * PURE: derive defensible temporal context for an opportunity from its
 * supporting evidence. Only artifact timestamps (canonical event time) can
 * place an opportunity in time — never inference, never system time. Undated
 * artifacts produce no day keys. Empty events produce no context.
 *
 * @param {Array} events - supporting erieEvents
 * @param {Object} artifactTimestamps - map artifactId -> timestampMs (canonical)
 * @returns {{artifactIds: string[], dayKeys: string[]}}
 */
function temporalContextFromEvidence({ events = [], artifactTimestamps = {} } = {}) {
  const artifactIds = [];
  const dayKeys = [];
  const seenDays = new Set();
  for (const event of events) {
    for (const ref of event?.evidenceRefs || []) {
      const artifactId = ref?.artifactId;
      if (!artifactId || artifactIds.includes(artifactId)) continue;
      artifactIds.push(artifactId);
      const ms = Number(artifactTimestamps[artifactId]);
      if (Number.isFinite(ms) && ms > 0) {
        const dayKey = getPeriodKeys(ms).day;
        if (dayKey && !seenDays.has(dayKey)) {
          seenDays.add(dayKey);
          dayKeys.push(dayKey);
        }
      }
    }
    if (artifactIds.length >= 8) break;
  }
  return { artifactIds, dayKeys: dayKeys.sort() };
}

/**
 * BOUNDED read: resolve the canonical timestamps of the opportunity's
 * supporting evidence artifacts (UTC day keys via the Chronos policy).
 * Never invents temporal context — artifacts without a defensible timestamp
 * are excluded.
 * @returns {Promise<Object<string, number>>} map artifactId -> timestampMs
 */
async function resolveOpportunityTimestamps({ db, uid, projectId, events }) {
  const { artifactIds } = temporalContextFromEvidence({ events });
  if (!artifactIds.length) return {};
  const artifactTimestamps = {};
  for (const artifactId of artifactIds.slice(0, 8)) {
    try {
      const snap = await db
        .collection("users").doc(uid).collection("projects").doc(projectId)
        .collection("artifacts").doc(artifactId).get();
      if (!snap.exists) continue;
      const info = chronosSummary.getChronosTimestampInfo(snap.data());
      if (info?.timestampMs) artifactTimestamps[artifactId] = info.timestampMs;
    } catch (_) {
      // A missing artifact must not block opportunity derivation.
    }
  }
  return artifactTimestamps;
}

/**
 * Load supporting erieEvents for a projection (bounded) so the opportunity
 * carries the evidence refs ERIE already attached.
 */
async function loadSupportingEvents({ db, uid, projectId, eventIds }) {
  const events = [];
  for (const eventId of (eventIds || []).slice(0, 8)) {
    try {
      const snap = await db
        .collection("users").doc(uid).collection("projects").doc(projectId)
        .collection("erieEvents").doc(eventId).get();
      if (snap.exists) events.push({ id: snap.id, ...snap.data() });
    } catch (_) {
      // A missing supporting event must not block opportunity derivation.
    }
  }
  return events;
}

/**
 * Deterministic dispatch of ERIE-driven investigative work to existing
 * agents via the existing task mechanism.
 *
 * Guarantees:
 * - read-only with respect to ERIE: never mutates erie collections
 * - same opportunity -> one active task (dedup by metadata.opportunityId)
 * - completed tasks are never auto-recreated (no autonomous retry loop)
 * - terminal open / refresh / unchanged rebuild create nothing
 *
 * @returns {Promise<{opportunities, dispatched, skipped, investigationId, reason}>}
 */
async function dispatchErieOpportunities({ db, uid, projectId, caseId }) {
  const report = {
    opportunities: [],
    dispatched: [],
    skipped: { active: [], completed: [] },
    investigationId: null,
    reason: "ok"
  };

  if (!uid || !projectId || !caseId) {
    report.reason = "missing_scope";
    return report;
  }

  const investigation = await findCanonicalInvestigation(db, caseId);
  if (!investigation) {
    report.reason = "no_investigation";
    return report;
  }
  report.investigationId = investigation.id;

  // 1. Read existing ERIE projections (bounded, read-only). Opportunity
  // derivation filters states deterministically; dispatch never mutates.
  let projectionDocs = [];
  try {
    const snap = await db
      .collection("users").doc(uid).collection("projects").doc(projectId)
      .collection("erieProjections")
      .limit(25)
      .get();
    projectionDocs = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
  } catch (_) {
    report.reason = "erie_read_failed";
    return report;
  }
  if (!projectionDocs.length) {
    report.reason = "no_known_unknowns";
    return report;
  }

  // 2. Enrich with supporting events (bounded evidence context) and resolve
  //    defensible temporal context from canonical artifact timestamps.
  const eventsByProjection = {};
  const artifactTimestampsByProjection = {};
  for (const projection of projectionDocs) {
    const projectionId = projection.projectionId || projection.id;
    const events = await loadSupportingEvents({
      db, uid, projectId,
      eventIds: projection.supportingEventIds || []
    });
    eventsByProjection[projectionId] = events;
    artifactTimestampsByProjection[projectionId] = await resolveOpportunityTimestamps({
      db, uid, projectId, events
    });
  }

  const opportunities = deriveOpportunities(projectionDocs, { eventsByProjection, artifactTimestampsByProjection });
  report.opportunities = opportunities;
  if (!opportunities.length) {
    report.reason = "no_opportunities";
    return report;
  }

  // 3. Deduplicate against existing tasks, then create + dispatch work.
  const taskManager = require("./taskManager");
  const agent47Worker = require("./agent47Worker");

  for (const opportunity of opportunities) {
    let existingTasks = [];
    try {
      const snap = await db
        .collection("investigations").doc(investigation.id).collection("tasks")
        .where("metadata.opportunityId", "==", opportunity.opportunityId)
        .limit(5)
        .get();
      existingTasks = snap.docs.map((d) => ({ id: d.id, ...d.data() }));
    } catch (_) {
      // Dedup could not be verified: skip creation conservatively. Creating
      // without a dedup check could duplicate active work for the same
      // unresolved state.
      report.skipped.active.push(opportunity.opportunityId);
      logger.error("ERIE_OPPORTUNITY_DEDUP_QUERY_FAILED", {
        opportunityId: opportunity.opportunityId
      });
      continue;
    }

    const state = taskStateForOpportunity(existingTasks);
    if (state.active) {
      report.skipped.active.push(opportunity.opportunityId);
      continue;
    }
    if (state.completed) {
      // A completed investigation is a valid terminal state. No autonomous
      // retry: re-dispatch is a deliberate human action via onCall.
      report.skipped.completed.push(opportunity.opportunityId);
      continue;
    }

    try {
      const task = await taskManager.createTask({
        investigationId: investigation.id,
        agent: "evidence_association_specialist",
        type: "relationship_discovery",
        evidenceIds: [],
        metadata: {
          source: "erie",
          opportunityId: opportunity.opportunityId,
          opportunityType: opportunity.type,
          erieProjectionId: opportunity.canonicalRef,
          subjectNoun: opportunity.subject,
          relation: opportunity.relation,
          unresolvedField: opportunity.unresolvedField,
          candidates: opportunity.candidates || [],
          temporalContext: {
            artifactIds: opportunity.temporalContext.artifactIds || [],
            dayKeys: opportunity.temporalContext.dayKeys || []
          },
          priorityBasis: opportunity.priorityBasis?.basis || null,
          uid,
          projectId,
          caseId
        }
      });

      // Fire-and-forget, exactly like theco's immediate dispatch pattern.
      agent47Worker.processTask(investigation.id, task.taskId).catch((err) => {
        logger.error("ERIE_OPPORTUNITY_DISPATCH_IMMEDIATE_FAILED", {
          taskId: task.taskId,
          opportunityId: opportunity.opportunityId,
          error: err.message
        });
      });

      report.dispatched.push({
        taskId: task.taskId,
        opportunityId: opportunity.opportunityId,
        agent: "evidence_association_specialist",
        type: "relationship_discovery"
      });
    } catch (error) {
      logger.error("ERIE_OPPORTUNITY_TASK_CREATION_FAILED", {
        opportunityId: opportunity.opportunityId,
        error: error.message
      });
    }
  }

  logger.info("ERIE_OPPORTUNITY_DISPATCH_COMPLETE", {
    projectId,
    caseId,
    investigationId: investigation.id,
    opportunityCount: opportunities.length,
    dispatchedCount: report.dispatched.length,
    skippedActive: report.skipped.active.length,
    skippedCompleted: report.skipped.completed.length
  });
  return report;
}

module.exports = {
  TYPE_KNOWN_UNKNOWN,
  TYPE_CONTRADICTION,
  PRIORITY_BY_TYPE,
  ACTIVE_TASK_STATUSES,
  deriveOpportunities,
  taskStateForOpportunity,
  findCanonicalInvestigation,
  temporalContextFromEvidence,
  dispatchErieOpportunities
};
