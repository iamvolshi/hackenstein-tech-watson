/**
 * THECO — Investigation Monitor
 *
 * Tracks plan progress, detects stalled assignments,
 * applies retry policy, and signals when findings are
 * ready for SHERLOCK synthesis.
 *
 * Phase 2 enhancements:
 *   - syncTaskToAssignment now auto-dispatches downstream work
 *   - checkPlanCompletion detects when all assignments are terminal
 *   - Failures are isolated; completed work is preserved
 */

const { getFirestore, FieldValue } = require("firebase-admin/firestore");
const { logger } = require("firebase-functions");
const { getPlanAssignments, countByStatus, updateAssignmentStatus, incrementAttempt } = require("./assignmentManager");

/* ------------------------------------------------------------------ */
/*  Constants                                                          */
/* ------------------------------------------------------------------ */

const STALL_TIMEOUT_MS = 10 * 60 * 1000; // 10 minutes
const MAX_RETRY_ATTEMPTS = 3;

/* ------------------------------------------------------------------ */
/*  Internal helpers                                                   */
/* ------------------------------------------------------------------ */

function db() {
  return getFirestore();
}

/* ------------------------------------------------------------------ */
/*  Public API                                                         */
/* ------------------------------------------------------------------ */

/**
 * Review a plan's current progress.
 * Returns status summary and dispatches newly eligible work.
 *
 * @param {string} investigationId
 * @param {string} planId
 * @returns {Object} review result.
 */
async function reviewPlan(investigationId, planId) {
  const allAssignments = await getPlanAssignments(investigationId, planId);
  const counts = await countByStatus(investigationId, planId);

  // Determine plan status
  let planStatus = determinePlanStatus(counts, allAssignments);

  // Check for required complete vs optional failures
  const reqComplete = allAssignments
    .filter((a) => a.required !== false)
    .every((a) => a.status === "complete");

  const reqFailed = allAssignments
    .filter((a) => a.required !== false)
    .some((a) => a.status === "failed" || a.status === "escalated");

  const allComplete = allAssignments.every(
    (a) => a.status === "complete" || (a.required === false && (a.status === "failed" || a.status === "escalated"))
  );

  const readyForSherlock = reqComplete && !reqFailed;

  // Update plan document status if changed
  const planRef = db()
    .collection("investigations")
    .doc(investigationId)
    .collection("plans")
    .doc(planId);

  const planDoc = await planRef.get();
  if (planDoc.exists) {
    const currentPlan = planDoc.data();
    if (currentPlan.status !== planStatus) {
      await planRef.update({
        status: planStatus,
        completedAssignmentCount: counts.complete || 0,
        failedAssignmentCount: (counts.failed || 0) + (counts.escalated || 0),
        updatedAt: FieldValue.serverTimestamp()
      });
    }
  }

  return {
    planId,
    investigationId,
    status: planStatus,
    requiredComplete: reqComplete,
    readyForSherlock,
    counts
  };
}

/**
 * Determine plan status from assignment counts.
 */
function determinePlanStatus(counts, allAssignments) {
  const { pending, waiting, eligible, dispatched, running, complete, failed, escalated } = counts;

  // If any required assignments are escalated → plan escalated
  const hasRequiredEscalated = allAssignments.some(
    (a) => (a.status === "escalated" || a.status === "failed") && a.required !== false
  );
  if (hasRequiredEscalated) return "escalated";

  // All assignments terminal
  const nonTerminal = pending + waiting + eligible + dispatched + running;
  if (nonTerminal === 0) {
    return complete === allAssignments.length ? "ready" : "complete";
  }

  // Any dispatched or running → running
  if (dispatched > 0 || running > 0) return "running";

  // Any eligible or pending work
  if (pending > 0 || eligible > 0 || waiting > 0) return "dispatched";

  return "running";
}

/**
 * Detect and handle stalled assignments.
 * An assignment is stalled when status is claimed/running and updatedAt
 * exceeds the stall threshold.
 *
 * @returns {Array} handled assignments.
 */
async function recoverStalled(investigationId, planId, timeoutMs) {
  const threshold = timeoutMs || STALL_TIMEOUT_MS;
  const allAssignments = await getPlanAssignments(investigationId, planId);
  const handled = [];

  for (const asgn of allAssignments) {
    if (asgn.status !== "dispatched" && asgn.status !== "running") continue;

    if (!asgn.updatedAt) continue;

    const updatedTime = asgn.updatedAt.toMillis ? asgn.updatedAt.toMillis() : new Date(asgn.updatedAt).getTime();
    const now = Date.now();

    if (now - updatedTime < threshold) continue;

    // Stalled — apply retry policy
    const attempts = (asgn.attempts || 0) + 1;

    if (attempts < MAX_RETRY_ATTEMPTS) {
      // Retry: reset to pending, increment attempts, clear task link
      await incrementAttempt(investigationId, asgn.assignmentId);
      await updateAssignmentStatus(investigationId, asgn.assignmentId, "pending", {
        taskId: null
      });

      logger.info("THECO_STALL_RETRY", {
        assignmentId: asgn.assignmentId,
        attempt: attempts,
        maxAttempts: MAX_RETRY_ATTEMPTS
      });

      handled.push({ assignmentId: asgn.assignmentId, action: "retry", attempt: attempts });
    } else {
      // Retry budget exhausted — escalate
      await incrementAttempt(investigationId, asgn.assignmentId);
      await updateAssignmentStatus(investigationId, asgn.assignmentId, "escalated");

      logger.info("THECO_STALL_ESCALATED", {
        assignmentId: asgn.assignmentId,
        attempts
      });

      handled.push({ assignmentId: asgn.assignmentId, action: "escalate", attempt: attempts });
    }
  }

  return handled;
}

/**
 * Sync a completed/failed task back to its assignment.
 * After updating, auto-dispatches downstream work and checks plan completion.
 *
 * @param {string} investigationId
 * @param {Object} task - the task document with metadata.planId and metadata.assignmentId.
 * @returns {Object|null} sync result with assignmentId, newStatus, newlyDispatched, planCompletion.
 */
async function syncTaskToAssignment(investigationId, task, options = {}) {
  const metadata = task.metadata || {};
  const assignmentId = metadata.assignmentId;
  const planId = metadata.planId;
  if (!assignmentId) return null;
  if (!planId) {
    // Cannot proceed without plan context
    const asgnDocs = await getPlanAssignments(investigationId, "__unknown__");
    return null;
  }

  const asgnDocs = await getPlanAssignments(investigationId, planId);
  const assignment = asgnDocs.find((a) => a.assignmentId === assignmentId);
  if (!assignment) return null;

  const taskStatusMap = {
    complete: "complete",
    failed: "failed",
    escalated: "escalated"
  };

  const mapped = taskStatusMap[task.status];
  if (!mapped) return null;

  await updateAssignmentStatus(investigationId, assignmentId, mapped);

  // Auto-dispatch downstream work when this assignment finishes (terminal state)
  let newlyDispatched = [];
  const terminalStates = ["complete", "failed"];
  if (terminalStates.includes(mapped)) {
    try {
      const { dispatchEligible } = require("./dispatchEngine");
      const plan = {
        investigationId,
        planId,
        immediateDispatch: options.immediateDispatch !== false
      };
      const refreshedAssignments = await getPlanAssignments(investigationId, planId);
      const dispatchResult = await dispatchEligible(plan, refreshedAssignments);
      newlyDispatched = dispatchResult.dispatched;
      if (newlyDispatched.length > 0) {
        logger.info("THECO_DOWNSTREAM_DISPATCH", {
          planId,
          completedAssignment: assignmentId,
          downstreamCount: newlyDispatched.length,
          downstream: newlyDispatched.map((d) => d.assignmentId)
        });
      }
    } catch (err) {
      logger.warn("THECO_DOWNSTREAM_DISPATCH_FAILED", {
        planId,
        completedAssignment: assignmentId,
        error: err.message
      });
    }
  }

  // Check if the plan is fully complete
  const planCompletion = await checkPlanCompletion(investigationId, planId);

  return {
    assignmentId,
    newStatus: mapped,
    newlyDispatched,
    planCompletion
  };
}

/**
 * Check if all assignments for a plan are in terminal states.
 * When the plan is fully terminal, update the plan document and return
 * whether the plan succeeded or failed.
 *
 * A plan succeeds when all required assignments are complete.
 * A plan fails when any required assignment is failed or escalated.
 * Optional assignment failures are tolerated.
 *
 * @param {string} investigationId
 * @param {string} planId
 * @returns {Object} { complete: boolean, success: boolean | null }
 */
async function checkPlanCompletion(investigationId, planId) {
  const allAssignments = await getPlanAssignments(investigationId, planId);
  const counts = await countByStatus(investigationId, planId);

  const reqComplete = allAssignments
    .filter((a) => a.required !== false)
    .every((a) => a.status === "complete");

  const reqFailed = allAssignments
    .filter((a) => a.required !== false)
    .some((a) => a.status === "failed" || a.status === "escalated");

  const nonTerminal = allAssignments.filter(
    (a) => !["complete", "failed", "escalated"].includes(a.status)
  );

  if (nonTerminal.length > 0) {
    return { complete: false, success: null };
  }

  const planSuccess = reqComplete && !reqFailed;
  const planStatus = planSuccess ? "ready" : "failed";

  // Update plan document
  try {
    const planRef = db()
      .collection("investigations")
      .doc(investigationId)
      .collection("plans")
      .doc(planId);

    const planDoc = await planRef.get();
    if (planDoc.exists) {
      await planRef.update({
        status: planStatus,
        completedAssignmentCount: counts.complete || 0,
        failedAssignmentCount: (counts.failed || 0) + (counts.escalated || 0),
        updatedAt: FieldValue.serverTimestamp()
      });
    }
  } catch (err) {
    logger.warn("THECO_PLAN_UPDATE_FAILED", { planId, error: err.message });
  }

  return { complete: true, success: planSuccess, planStatus };
}

module.exports = {
  reviewPlan,
  recoverStalled,
  syncTaskToAssignment,
  checkPlanCompletion,
  determinePlanStatus,
  STALL_TIMEOUT_MS,
  MAX_RETRY_ATTEMPTS
};
