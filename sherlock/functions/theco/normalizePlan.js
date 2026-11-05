/**
 * THECO — Investigation Plan Normalizer
 *
 * Applies defaults, normalizes agents, assigns missing IDs,
 * normalizes dependency arrays, and rejects malformed plans
 * (missing required fields, non-object payloads, etc.).
 *
 * Does NOT validate agent/type relationships or dependencies —
 * that is the responsibility of validatePlan.js.
 */

const VALID_PRIORITIES = ["low", "normal", "high", "critical"];
const { normalizeSpecialistId } = require("../specialistIdentity");

/**
 * Normalize a raw investigation plan into canonical form.
 *
 * @param {Object} raw - the plan as received from SHERLOCK.
 * @returns {Object} normalized plan.
 * @throws {Error} if the plan is structurally invalid.
 */
function normalizePlan(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("PLAN_MALFORMED: plan must be a non-null object.");
  }

  if (!raw.investigationId || typeof raw.investigationId !== "string") {
    throw new Error("PLAN_MALFORMED: investigationId is required.");
  }

  if (!raw.intent || typeof raw.intent !== "string") {
    throw new Error("PLAN_MALFORMED: intent is required.");
  }

  // requestId is optional for ad-hoc plans
  const requestId = raw.requestId || `req_${Date.now()}`;

  // Assign planId if absent
  const planId = raw.planId || `plan_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

  // Normalize priority
  const priority = VALID_PRIORITIES.includes(raw.priority) ? raw.priority : "normal";

  // Normalize assignments
  const assignments = normalizeAssignments(raw.assignments);

  return {
    planId,
    requestId,
    investigationId: raw.investigationId,
    createdBy: raw.createdBy || "sherlock",
    intent: raw.intent,
    status: "proposed",
    priority,
    assignments,
    assignmentCount: assignments.length,
    requiredAssignmentCount: assignments.filter((a) => a.required !== false).length,
    completedAssignmentCount: 0,
    failedAssignmentCount: 0,
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString()
  };
}

/**
 * Normalize an array of assignment objects.
 */
function normalizeAssignments(rawAssignments) {
  if (!Array.isArray(rawAssignments)) {
    throw new Error("PLAN_MALFORMED: assignments must be an array.");
  }

  if (rawAssignments.length === 0) {
    throw new Error("PLAN_MALFORMED: at least one assignment is required.");
  }

  return rawAssignments.map((a, index) => {
    if (!a || typeof a !== "object" || Array.isArray(a)) {
      throw new Error(`PLAN_MALFORMED: assignment at index ${index} must be a non-null object.`);
    }

    if (!a.agent || typeof a.agent !== "string") {
      throw new Error(`PLAN_MALFORMED: assignment at index ${index} is missing required field "agent".`);
    }

    if (!a.type || typeof a.type !== "string") {
      throw new Error(`PLAN_MALFORMED: assignment at index ${index} is missing required field "type".`);
    }

    const assignmentId = a.assignmentId || `asgn_${Date.now()}_${Math.random().toString(36).slice(2, 8)}_${index}`;

    return {
      assignmentId,
      agent: normalizeSpecialistId(a.agent),
      type: a.type,
      evidenceIds: Array.isArray(a.evidenceIds) ? a.evidenceIds : [],
      dependsOn: Array.isArray(a.dependsOn) ? a.dependsOn : [],
      required: a.required !== false
    };
  });
}

module.exports = { normalizePlan, VALID_PRIORITIES };
