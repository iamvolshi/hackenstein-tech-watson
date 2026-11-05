/**
 * THECO — Dispatch Engine
 *
 * Determines which assignments are eligible for dispatch,
 * creates execution tasks through taskManager,
 * and triggers immediate worker execution for supported agents.
 *
 * Eligibility rules:
 *   - Assignment must be in "pending" or "waiting" state
 *   - All dependencies must be in "complete" state
 *   - Assignment must not already have a taskId
 *
 * Duplicate dispatch is prevented by checking taskId existence
 * and by the assignment status already being non-pending.
 */

const { logger } = require("firebase-functions");
const taskManager = require("../taskManager");
const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  isEvidenceAssociationSpecialist,
  normalizeSpecialistId
} = require("../specialistIdentity");

// Workers that support immediate dispatch after task creation
const IMMEDIATE_DISPATCH_AGENTS = ["smith", EVIDENCE_ASSOCIATION_SPECIALIST_ID, "watson"];

/* ------------------------------------------------------------------ */
/*  Internal helpers                                                   */
/* ------------------------------------------------------------------ */

/**
 * Check if all dependencies of an assignment are complete.
 */
function dependenciesSatisfied(assignment, allAssignments) {
  if (!assignment.dependsOn || assignment.dependsOn.length === 0) return true;

  const depMap = {};
  for (const a of allAssignments) {
    depMap[a.assignmentId] = a;
  }

  for (const depId of assignment.dependsOn) {
    const dep = depMap[depId];
    if (!dep) return false;
    if (dep.status !== "complete" && dep.status !== "failed") return false;
  }

  return true;
}

/**
 * Build agent code → type mapping for taskManager.
 */
function agentTaskType(agent, assignmentType) {
  agent = normalizeSpecialistId(agent);
  // taskManager uses these types
  const typeMap = {
    smith: { type: "integrity_scan" },
    [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: { type: "structure_scan" },
    watson: { type: "reconstruction" }
  };

  const mapped = typeMap[agent];
  if (!mapped) {
    // Fallback: use assignment type directly
    return { type: assignmentType.replace(/_search|_scan|_match|_detection|_reconstruction/g, "") };
  }
  return mapped;
}

/* ------------------------------------------------------------------ */
/*  Public API                                                         */
/* ------------------------------------------------------------------ */

/**
 * Determine eligible assignments and dispatch them.
 *
 * @param {Object} plan - normalized plan.
 * @param {Array} allAssignments - current assignment docs from Firestore.
 * @returns {Object} { dispatched: Array, waiting: Array, reasonCodes: string[] }
 */
async function dispatchEligible(plan, allAssignments) {
  const { investigationId } = plan;
  const immediateDispatch = plan.immediateDispatch !== false;
  const dispatched = [];
  const waiting = [];
  const reasonCodes = [];
  const errors = [];

  for (const asgn of allAssignments) {
    // Skip already dispatched or non-eligible states
    if (asgn.status !== "pending" && asgn.status !== "waiting") {
      continue;
    }

    // Skip if already has a task
    if (asgn.taskId) {
      continue;
    }

    // Check dependencies
    if (!dependenciesSatisfied(asgn, allAssignments)) {
      waiting.push(asgn.assignmentId);
      continue;
    }

    // Assignment is eligible — mark it as eligible state
    const { updateAssignmentStatus } = require("./assignmentManager");
    await updateAssignmentStatus(investigationId, asgn.assignmentId, "eligible");

    // Create execution task via taskManager
    const taskMeta = agentTaskType(asgn.agent, asgn.type);
    const task = await taskManager.createTask({
      investigationId,
      agent: asgn.agent,
      type: taskMeta.type,
      evidenceIds: asgn.evidenceIds || [],
      assignmentId: asgn.assignmentId,
      metadata: {
        planId: plan.planId,
        assignmentId: asgn.assignmentId
      }
    });

    // Link task to assignment
    await updateAssignmentStatus(investigationId, asgn.assignmentId, "dispatched", {
      taskId: task.taskId
    });

    dispatched.push({
      assignmentId: asgn.assignmentId,
      taskId: task.taskId,
      agent: asgn.agent
    });

    // Immediate dispatch for supported agents
    if (immediateDispatch && IMMEDIATE_DISPATCH_AGENTS.includes(normalizeSpecialistId(asgn.agent))) {
      try {
        let worker;
        if (isEvidenceAssociationSpecialist(asgn.agent)) {
          worker = require("../agent47Worker");
        } else if (asgn.agent === "watson") {
          worker = require("../watsonWorker");
        } else {
          worker = require("../smithWorker");
        }
        // Fire and forget — don't block dispatch on worker completion
        worker.processTask(investigationId, task.taskId).catch((err) => {
          logger.error("DISPATCH_IMMEDIATE_FAILED", {
            assignmentId: asgn.assignmentId,
            taskId: task.taskId,
            agent: asgn.agent,
            error: err.message
          });
        });
      } catch (err) {
        errors.push(`Immediate dispatch failed for ${asgn.assignmentId}: ${err.message}`);
      }
    }
  }

  if (dispatched.length > 0) {
    reasonCodes.push("ELIGIBLE_WORK_DISPATCHED");
  }
  if (waiting.length > 0) {
    reasonCodes.push("DEPENDENCIES_INCOMPLETE");
  }
  if (errors.length > 0) {
    reasonCodes.push("PARTIAL_DISPATCH_FAILURE");
  }

  return { dispatched, waiting, errors, reasonCodes };
}

/**
 * Determine if an assignment is eligible to dispatch (non-mutating check).
 */
function isEligible(assignment, allAssignments) {
  if (assignment.status !== "pending" && assignment.status !== "waiting") return false;
  if (assignment.taskId) return false;
  if (!dependenciesSatisfied(assignment, allAssignments)) return false;
  return true;
}

module.exports = { dispatchEligible, isEligible, dependenciesSatisfied, IMMEDIATE_DISPATCH_AGENTS };
