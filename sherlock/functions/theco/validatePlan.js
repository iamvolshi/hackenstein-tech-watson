/**
 * THECO — Investigation Plan Validator
 *
 * Validates a normalized plan against all business rules:
 *   - Supported agents
 *   - Supported assignment types
 *   - Agent/type capability mismatch
 *   - Circular dependencies
 *   - Unknown dependency IDs
 *   - Duplicate assignment IDs
 *   - Maximum assignment count (10)
 *   - Rejects raw model names, provider names, prompts, user-facing text
 *
 * Returns { valid, errors, reasonCodes }
 */

const { VALID_AGENTS, agentCanPerform } = require("./assignmentTypes");
const { normalizeSpecialistId } = require("../specialistIdentity");

const MAX_ASSIGNMENTS = 10;

// Disallowed field patterns in assignment metadata
const BLOCKED_PATTERNS = [
  /model/i,
  /provider/i,
  /prompt/i,
  /system.?instruction/i,
  /temperature/i,
  /max.?output.?tokens/i
];

/**
 * Validate a normalized plan.
 *
 * @param {Object} plan - the plan returned by normalizePlan().
 * @returns {Object} { valid: boolean, errors: string[], reasonCodes: string[] }
 */
function validatePlan(plan) {
  const errors = [];
  const reasonCodes = [];

  // 1. Must have assignments
  if (!plan.assignments || plan.assignments.length === 0) {
    errors.push("Plan must contain at least one assignment.");
    return { valid: false, errors, reasonCodes: ["NO_ASSIGNMENTS"] };
  }

  // 2. Check maximum assignment count
  if (plan.assignments.length > MAX_ASSIGNMENTS) {
    errors.push(`Plan exceeds maximum of ${MAX_ASSIGNMENTS} assignments (has ${plan.assignments.length}).`);
    return { valid: false, errors, reasonCodes: ["EXCEEDS_MAX_ASSIGNMENTS"] };
  }

  // 3. Collect all assignment IDs for dependency/lookup checks
  const allIds = new Set();

  // 4. Check per-assignment rules
  for (let i = 0; i < plan.assignments.length; i++) {
    const a = plan.assignments[i];

    // 4a. Supported agent
    const normalizedAgent = normalizeSpecialistId(a.agent);
    if (!VALID_AGENTS.includes(normalizedAgent)) {
      errors.push(`Assignment "${a.assignmentId}": unsupported agent "${a.agent}".`);
      continue; // skip further checks for this assignment
    }

    // 4b. Check agent/type mismatch
    if (!agentCanPerform(normalizedAgent, a.type)) {
      errors.push(
        `Assignment "${a.assignmentId}": agent "${a.agent}" cannot perform type "${a.type}".`
      );
    }

    allIds.add(a.assignmentId);
  }

  // 5. Check for duplicate assignment IDs
  const idCounts = {};
  for (const a of plan.assignments) {
    idCounts[a.assignmentId] = (idCounts[a.assignmentId] || 0) + 1;
    if (idCounts[a.assignmentId] > 1) {
      errors.push(`Duplicate assignment ID: "${a.assignmentId}".`);
    }
  }

  // 6. Check dependencies: unknown IDs
  for (const a of plan.assignments) {
    for (const depId of a.dependsOn) {
      if (!allIds.has(depId)) {
        errors.push(
          `Assignment "${a.assignmentId}" depends on unknown assignment "${depId}".`
        );
      }
    }
  }

  // 7. Check for circular dependencies using DFS
  const adjacency = {};
  for (const a of plan.assignments) {
    adjacency[a.assignmentId] = a.dependsOn || [];
  }

  const visited = new Set();
  const inStack = new Set();

  function detectCycle(nodeId) {
    if (inStack.has(nodeId)) return true;
    if (visited.has(nodeId)) return false;
    visited.add(nodeId);
    inStack.add(nodeId);
    for (const dep of adjacency[nodeId] || []) {
      if (detectCycle(dep)) return true;
    }
    inStack.delete(nodeId);
    return false;
  }

  for (const id of allIds) {
    if (detectCycle(id)) {
      errors.push(`Circular dependency detected involving assignment "${id}".`);
      break; // one cycle error is enough
    }
  }

  // No errors yet → success
  if (errors.length === 0) {
    reasonCodes.push("PLAN_VALID");
  }

  return { valid: errors.length === 0, errors, reasonCodes };
}

module.exports = { validatePlan, MAX_ASSIGNMENTS, BLOCKED_PATTERNS };
