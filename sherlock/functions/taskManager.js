/**
 * Task Manager — Investigation Task Lifecycle
 *
 * Manages the full lifecycle of worker tasks under an investigation.
 * Uses Firestore transactions for safe task claiming (optimistic locking).
 *
 * Task states: pending → claimed → running → (complete | failed | escalated)
 *              pending → claimed → running → waiting → running → ...
 *
 * Collections:
 *   investigations/{investigationId}/tasks/{taskId}
 */

const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID,
  normalizeSpecialistId
} = require("./specialistIdentity");

const VALID_TASK_STATUSES = [
  "pending", "claimed", "running", "waiting", "complete", "failed", "escalated"
];

const VALID_AGENTS = ["smith", EVIDENCE_ASSOCIATION_SPECIALIST_ID, EVIDENCE_ASSOCIATION_LEGACY_ID, "watson", "sherlock"];

const VALID_TASK_TYPES = [
  "integrity_scan",
  "conversation_structure_search",
  "timeline_anchor_search",
  "project_relationship_scan",
  "session_relationship_scan",
  "structure_scan",
  "reconstruction",
  "conversation_reconstruction",
  "timeline_reconstruction",
  "project_reconstruction",
  "milestone_reconstruction",
  "evidence_index",
  "cross_reference",
  "question_investigation",
  "timeline_analysis",
  "identity_resolution",
  "communication_analysis",
  "relationship_discovery",
  "contradiction_resolution",
  "evidence_deep_dive",
  "report_refinement"
];

/* ------------------------------------------------------------------ */
/*  Internal helpers                                                   */
/* ------------------------------------------------------------------ */

function db() {
  return getFirestore();
}

function taskRef(investigationId, taskId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("tasks")
    .doc(taskId);
}

function assignmentsColl(investigationId) {
  return db()
    .collection("investigations")
    .doc(investigationId)
    .collection("assignments");
}

function validateStatus(status) {
  if (!VALID_TASK_STATUSES.includes(status)) {
    throw new Error(`INVALID_TASK_STATUS: "${status}". Valid: ${VALID_TASK_STATUSES.join(", ")}`);
  }
}

function validateAgent(agent) {
  if (!VALID_AGENTS.includes(agent)) {
    throw new Error(`INVALID_AGENT: "${agent}". Valid: ${VALID_AGENTS.join(", ")}`);
  }
}

function validateType(type) {
  if (!VALID_TASK_TYPES.includes(type)) {
    throw new Error(`INVALID_TASK_TYPE: "${type}". Valid: ${VALID_TASK_TYPES.join(", ")}`);
  }
}

/* ------------------------------------------------------------------ */
/*  Public API                                                        */
/* ------------------------------------------------------------------ */

/**
 * Create a new task document.
 * Returns the created task object.
 */
async function createTask({ investigationId, agent, type, evidenceIds, metadata, assignmentId }) {
  validateAgent(agent);
  validateType(type);
  agent = normalizeSpecialistId(agent);

  const ref = taskRef(investigationId, "new"); // placeholder, replaced below
  const task = {
    taskId: "", // set after creation
    agent,
    type,
    status: "pending",
    evidenceIds: evidenceIds || [],
    investigationId,
    assignmentId: assignmentId || null,
    metadata: metadata || {},
    createdAt: FieldValue.serverTimestamp(),
    updatedAt: FieldValue.serverTimestamp(),
    attempts: 0,
    claimedBy: null,
    claimedAt: null,
    completedAt: null,
    errorLog: null
  };

  const docRef = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("tasks")
    .add(task);

  task.taskId = docRef.id;
  // Update the document with its own ID
  await docRef.update({ taskId: docRef.id });
  return { ...task, taskId: docRef.id };
}

/**
 * Claim a pending task using a Firestore transaction (optimistic locking).
 * Throws if the task is not in "pending" state or does not exist.
 */
async function claimTask(investigationId, taskId, workerId) {
  const ref = taskRef(investigationId, taskId);

  return db().runTransaction(async (transaction) => {
    const doc = await transaction.get(ref);
    if (!doc.exists) {
      throw new Error(`TASK_NOT_FOUND: ${taskId}`);
    }

    const task = doc.data();
    if (task.status !== "pending") {
      throw new Error(`TASK_NOT_CLAIMABLE: status is "${task.status}" (expected "pending")`);
    }

    transaction.update(ref, {
      status: "claimed",
      claimedBy: workerId,
      claimedAt: FieldValue.serverTimestamp(),
      updatedAt: FieldValue.serverTimestamp(),
      attempts: FieldValue.increment(1)
    });

    return { ...task, status: "claimed", claimedBy: workerId };
  });
}

/**
 * Update a task's status with optional extra fields.
 * When a task reaches a terminal state (complete/failed), the linked
 * assignment is synchronized so the decision ledger can reflect completion.
 */
async function updateTaskStatus(investigationId, taskId, status, extra = {}) {
  validateStatus(status);

  const update = {
    status,
    updatedAt: FieldValue.serverTimestamp(),
    ...extra
  };

  if (status === "complete" || status === "failed") {
    update.completedAt = FieldValue.serverTimestamp();
  }

  await taskRef(investigationId, taskId).update(update);

  if (status === "complete" || status === "failed") {
    await syncAssignmentFromTask(investigationId, taskId, status, extra);
  }
}

/**
 * Synchronize a task's linked assignment with the task's terminal state.
 * Idempotent: updates an existing assignment by assignmentId, never creates
 * duplicates. Preserves assignment lineage (taskId, status, completedAt,
 * result/failure reference) without inventing findings or conclusions.
 */
async function syncAssignmentFromTask(investigationId, taskId, status, extra = {}) {
  const snapshot = await taskRef(investigationId, taskId).get();
  if (!snapshot.exists) return;
  const task = snapshot.data();

  // Prefer the top-level assignmentId; fall back to the legacy metadata link.
  const assignmentId = task.assignmentId || task.metadata?.assignmentId;
  if (!assignmentId) return;

  const assignmentRef = assignmentsColl(investigationId).doc(assignmentId);
  const assignmentSnap = await assignmentRef.get();
  if (!assignmentSnap.exists) return;

  const patch = {
    status: status === "complete" ? "complete" : "failed",
    taskId,
    updatedAt: FieldValue.serverTimestamp()
  };
  if (status === "complete") {
    patch.completedAt = FieldValue.serverTimestamp();
    if (extra.resultId || extra.findingId || extra.decisionId || extra.output) {
      patch.result = {
        findingId: extra.findingId || null,
        decisionId: extra.decisionId || null,
        resultId: extra.resultId || null,
        output: extra.output || null
      };
    }
  } else {
    patch.failedAt = FieldValue.serverTimestamp();
    if (extra.errorLog || extra.error || extra.failureCode) {
      patch.failure = {
        code: extra.failureCode || null,
        message: extra.errorLog || extra.error || null
      };
    }
  }

  await assignmentRef.update(patch);
}

/**
 * Derive the finding/decision doc ids produced by a task, from the
 * investigation's findings/decisions subcollections. Pre-fix tasks wrote these
 * as separate docs keyed by taskId, so we recover the references for repair.
 */
async function taskOutputRefs(investigationId, taskId) {
  let findingId = null;
  let decisionId = null;
  const base = db().collection("investigations").doc(investigationId);
  const findingSnap = await base.collection("findings").where("taskId", "==", taskId).limit(1).get();
  if (!findingSnap.empty) findingId = findingSnap.docs[0].id;
  const decisionSnap = await base.collection("decisions").where("taskId", "==", taskId).limit(1).get();
  if (!decisionSnap.empty) decisionId = decisionSnap.docs[0].id;
  return { findingId, decisionId };
}

/**
 * Repair pre-fix task→assignment lineage for an investigation.
 *
 * Scans terminal tasks (complete/failed) whose linked assignment is stale
 * (not already complete/failed) and re-runs the canonical sync logic. Used to
 * backfill assignments that completed before the sync fix (dd7d52d3) deployed.
 *
 * Idempotent: a task with an already-terminal assignment is skipped, and
 * re-running repair never creates duplicate assignments.
 *
 * @param {string} investigationId
 * @param {Object} options - { dryRun, dispatchAfterRepair }
 * @returns {Object} repair report.
 */
async function repairTaskAssignmentLineage(investigationId, { dryRun = false, dispatchAfterRepair = false } = {}) {
  const report = {
    investigationId,
    scannedTasks: 0,
    eligibleRepairs: 0,
    repairedAssignments: 0,
    skippedAssignments: 0,
    errors: 0,
    wouldRepair: [],
    repaired: [],
    skipped: [],
    errorDetails: []
  };

  const tasksSnapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("tasks")
    .get();

  const tasks = tasksSnapshot.docs.map((doc) => ({ taskId: doc.id, ...doc.data() }));
  report.scannedTasks = tasks.length;

  for (const task of tasks) {
    const status = task.status;
    if (status !== "complete" && status !== "failed") continue;

    const assignmentId = task.assignmentId || task.metadata?.assignmentId;
    if (!assignmentId) {
      report.skipped.push({ taskId: task.taskId, reason: "no_assignment_link" });
      report.skippedAssignments += 1;
      continue;
    }

    const assignmentRef = assignmentsColl(investigationId).doc(assignmentId);
    const assignmentSnap = await assignmentRef.get();
    if (!assignmentSnap.exists) {
      report.skipped.push({ taskId: task.taskId, assignmentId, reason: "assignment_missing" });
      report.skippedAssignments += 1;
      continue;
    }
    const assignment = assignmentSnap.data();
    if (assignment.status === "complete" || assignment.status === "failed") {
      report.skipped.push({ taskId: task.taskId, assignmentId, reason: "already_terminal" });
      report.skippedAssignments += 1;
      continue;
    }

    let extra;
    if (status === "complete") {
      const refs = await taskOutputRefs(investigationId, task.taskId);
      extra = {
        findingId: task.metadata?.findingId || refs.findingId || null,
        decisionId: task.metadata?.decisionId || refs.decisionId || null
      };
    } else {
      extra = { errorLog: task.errorLog || null, failureCode: task.failureCode || null };
    }

    report.eligibleRepairs += 1;
    report.wouldRepair.push({ taskId: task.taskId, assignmentId, status });

    if (dryRun) continue;

    try {
      await syncAssignmentFromTask(investigationId, task.taskId, status, extra);
      report.repaired.push({ taskId: task.taskId, assignmentId, status });
      report.repairedAssignments += 1;
    } catch (error) {
      report.errors += 1;
      report.errorDetails.push({ taskId: task.taskId, assignmentId, message: error.message });
    }
  }

  if (dispatchAfterRepair && !dryRun) {
    report.dispatch = await dispatchReadyPlans(investigationId, { dryRun: false });
  } else if (dispatchAfterRepair && dryRun) {
    report.dispatch = await dispatchReadyPlans(investigationId, { dryRun: true });
  }

  return report;
}

/**
 * Run the normal downstream dispatch path for every plan present in an
 * investigation. Used after a lineage repair to advance waiting downstream
 * assignments (e.g. WATSON) whose dependencies have just become terminal.
 * Respects normal eligibility (dependenciesSatisfied, status waiting/eligible,
 * empty taskId). Never creates duplicates because dispatchEligible checks
 * assignment.taskId and status before creating a task.
 *
 * @param {string} investigationId
 * @param {Object} options - { dryRun }
 * @returns {Object} dispatch report.
 */
async function dispatchReadyPlans(investigationId, { dryRun = false } = {}) {
  const { dispatchEligible } = require("./theco/dispatchEngine");
  const { getPlanAssignments } = require("./theco/assignmentManager");

  const report = {
    investigationId,
    plansScanned: 0,
    wouldDispatch: [],
    dispatched: [],
    skipped: [],
    errorDetails: []
  };

  const assignmentsSnapshot = await assignmentsColl(investigationId).get();
  const planIds = [...new Set(assignmentsSnapshot.docs.map((doc) => doc.data()?.planId).filter(Boolean))];

  for (const planId of planIds) {
    report.plansScanned += 1;
    const allAssignments = await getPlanAssignments(investigationId, planId);
    const plan = { investigationId, planId, immediateDispatch: true };

    for (const asgn of allAssignments) {
      const ready = (asgn.status === "waiting" || asgn.status === "eligible") &&
        !asgn.taskId;
      if (!ready) continue;
      const { dependenciesSatisfied } = require("./theco/dispatchEngine");
      const satisfied = dependenciesSatisfied(asgn, allAssignments);
      if (!satisfied) {
        report.skipped.push({ assignmentId: asgn.assignmentId, planId, reason: "dependencies_unsatisfied" });
        continue;
      }
      report.wouldDispatch.push({ assignmentId: asgn.assignmentId, planId, agent: asgn.agent });
      if (dryRun) continue;
      try {
        const result = await dispatchEligible(plan, allAssignments);
        const dispatched = (result.dispatched || []).find((d) => d.assignmentId === asgn.assignmentId);
        if (dispatched) {
          report.dispatched.push({ assignmentId: dispatched.assignmentId, planId, taskId: dispatched.taskId, agent: dispatched.agent });
        }
      } catch (error) {
        report.errorDetails.push({ assignmentId: asgn.assignmentId, planId, message: error.message });
      }
    }
  }

  return report;
}

/**
 * Find the next pending task for a given agent and type.
 * Ordered by createdAt ascending (FIFO).
 * Returns null if no pending tasks.
 */
async function getNextPendingTask(investigationId, agent, type) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("tasks")
    .where("status", "==", "pending")
    .where("agent", "==", agent)
    .where("type", "==", type)
    .orderBy("createdAt", "asc")
    .limit(1)
    .get();

  if (snapshot.empty) return null;
  return { id: snapshot.docs[0].id, ...snapshot.docs[0].data() };
}

/**
 * Find all pending tasks for a given agent and type.
 */
async function listPendingTasks(investigationId, agent, type) {
  const snapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("tasks")
    .where("status", "==", "pending")
    .where("agent", "==", agent)
    .where("type", "==", type)
    .orderBy("createdAt", "asc")
    .get();

  return snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
}

/**
 * Fetch a task by ID.
 */
async function getTask(investigationId, taskId) {
  const doc = await taskRef(investigationId, taskId).get();
  if (!doc.exists) return null;
  return { id: doc.id, ...doc.data() };
}

/**
 * Inspect (or reclaim) a stale running WATSON task.
 *
 * Reclaims only when every guard passes:
 *   - task exists, agent is watson
 *   - status is "running"
 *   - claimedBy is watson (or null/absent)
 *   - updatedAt is older than staleBefore (no fresh heartbeat)
 *   - no terminal output / completion / failure marker
 *   - linked assignment exists, points at this taskId, status dispatched/running
 *
 * Never reclaims pending/complete/failed tasks, non-WATSON tasks, fresh
 * heartbeats, or tasks whose assignment points elsewhere.
 *
 * @param {string} investigationId
 * @param {string} taskId
 * @param {Object} options - { dryRun, staleMs }
 * @returns {Object} { reclaimable, reason?, requeued?, report }
 */
async function reclaimStaleWatsonTask(investigationId, taskId, { dryRun = false, staleMs = 5 * 60 * 1000 } = {}) {
  const taskSnapshot = await taskRef(investigationId, taskId).get();
  if (!taskSnapshot.exists) {
    return { reclaimable: false, reason: "task_missing" };
  }
  const task = taskSnapshot.data();

  if (task.status !== "running") {
    return { reclaimable: false, reason: `status_${task.status}` };
  }
  const agent = task.agent || task.assignedAgent || task.assigned_agent;
  if (agent !== "watson") {
    return { reclaimable: false, reason: `agent_${agent || "unknown"}` };
  }
  if (task.claimedBy && task.claimedBy !== "watson") {
    return { reclaimable: false, reason: `claimed_by_${task.claimedBy}` };
  }
  if (task.completedAt || task.errorLog || task.failureCode || task.result) {
    return { reclaimable: false, reason: "terminal_or_output_present" };
  }

  const updatedAtMs = task.updatedAt?.toMillis ? task.updatedAt.toMillis() : (task.updatedAt ? Date.parse(task.updatedAt) : 0);
  const staleBefore = Date.now() - staleMs;
  if (!updatedAtMs || updatedAtMs > staleBefore) {
    return { reclaimable: false, reason: "fresh_heartbeat" };
  }

  const assignmentId = task.assignmentId || task.metadata?.assignmentId;
  if (!assignmentId) {
    return { reclaimable: false, reason: "no_assignment_link" };
  }
  const assignmentSnapshot = await assignmentsColl(investigationId).doc(assignmentId).get();
  if (!assignmentSnapshot.exists) {
    return { reclaimable: false, reason: "assignment_missing" };
  }
  const assignment = assignmentSnapshot.data();
  if (assignment.taskId !== taskId) {
    return { reclaimable: false, reason: "assignment_task_mismatch" };
  }
  if (assignment.status !== "dispatched" && assignment.status !== "running") {
    return { reclaimable: false, reason: `assignment_status_${assignment.status}` };
  }

  const report = {
    investigationId,
    taskId,
    assignmentId,
    reclaimable: true,
    reason: null,
    requeued: false,
    previousStatus: task.status,
    previousClaimedBy: task.claimedBy || null
  };

  if (dryRun) return report;

  await taskRef(investigationId, taskId).update({
    status: "pending",
    claimedBy: null,
    claimedAt: null,
    recovery: {
      reason: "orphaned_local_dispatch_process",
      requeuedAt: FieldValue.serverTimestamp(),
      previousStatus: task.status,
      previousClaimedBy: task.claimedBy || null
    },
    updatedAt: FieldValue.serverTimestamp()
  });

  report.requeued = true;
  return report;
}

/**
 * Determine whether an auto-dispatch investigation is ready for SHERLOCK
 * synthesis, and optionally advance it through the existing synthesis path.
 *
 * Eligibility (all must hold):
 *   - investigation exists with an auto-dispatch plan
 *   - all required assignments are terminal (complete/failed/escalated)
 *   - the required WATSON assignment is complete
 *   - findings exist for the plan's completed assignments
 *   - synthesis does not already exist in a complete state
 *
 * Live run reuses theco.completeInvestigation (checkPlanCompletion →
 * synthesize → write latest/revision → update reportRevision). Idempotent:
 * re-running after synthesis exists skips.
 *
 * @param {string} investigationId
 * @param {Object} options - { dryRun }
 * @returns {Object} readiness report.
 */
async function advanceSynthesisIfReady(investigationId, { dryRun = false } = {}) {
  const report = {
    investigationId,
    assignmentsScanned: 0,
    terminalAssignments: 0,
    blockingAssignments: [],
    findingsFound: 0,
    decisionsFound: 0,
    synthesisExists: false,
    wouldStartSynthesis: false,
    wouldSkipReason: null,
    started: false,
    error: null
  };

  const invSnapshot = await db().collection("investigations").doc(investigationId).get();
  if (!invSnapshot.exists) {
    report.wouldSkipReason = "investigation_missing";
    return report;
  }

  const synthesisSnapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("synthesis")
    .doc("latest")
    .get();
  if (synthesisSnapshot.exists && synthesisSnapshot.data()?.status === "complete") {
    report.synthesisExists = true;
    report.wouldSkipReason = "synthesis_already_complete";
    return report;
  }

  const assignmentsSnapshot = await assignmentsColl(investigationId).get();
  const assignments = assignmentsSnapshot.docs.map((doc) => ({ assignmentId: doc.id, ...doc.data() }));
  report.assignmentsScanned = assignments.length;

  const required = assignments.filter((a) => a.required !== false);
  const terminal = required.filter((a) => ["complete", "failed", "escalated"].includes(a.status));
  report.terminalAssignments = terminal.length;
  const blocking = required.filter((a) => !["complete", "failed", "escalated"].includes(a.status));
  report.blockingAssignments = blocking.map((a) => ({ assignmentId: a.assignmentId, status: a.status }));

  const watson = required.find((a) => (a.agent === "watson") && a.status === "complete");

  const planIds = [...new Set(assignments.map((a) => a.planId).filter(Boolean))];
  if (planIds.length === 0) {
    report.wouldSkipReason = "no_plan";
    return report;
  }

  if (blocking.length > 0) {
    report.wouldSkipReason = "non_terminal_assignments";
    return report;
  }

  if (!watson) {
    report.wouldSkipReason = "watson_not_complete";
    return report;
  }

  const findingSnapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("findings")
    .limit(1)
    .get();
  report.findingsFound = findingSnapshot.docs.length;
  const decisionSnapshot = await db()
    .collection("investigations")
    .doc(investigationId)
    .collection("decisions")
    .limit(1)
    .get();
  report.decisionsFound = decisionSnapshot.docs.length;

  if (report.findingsFound === 0) {
    report.wouldSkipReason = "missing_findings";
    return report;
  }

  report.wouldStartSynthesis = true;
  if (dryRun) return report;

  try {
    const { completeInvestigation } = require("./theco");
    for (const planId of planIds) {
      await completeInvestigation(investigationId, planId);
    }
    report.started = true;
  } catch (error) {
    report.error = error.message;
  }

  return report;
}

module.exports = {
  createTask,
  claimTask,
  updateTaskStatus,
  syncAssignmentFromTask,
  repairTaskAssignmentLineage,
  taskOutputRefs,
  dispatchReadyPlans,
  reclaimStaleWatsonTask,
  advanceSynthesisIfReady,
  getNextPendingTask,
  listPendingTasks,
  getTask,
  VALID_TASK_STATUSES,
  VALID_AGENTS,
  VALID_TASK_TYPES
};
