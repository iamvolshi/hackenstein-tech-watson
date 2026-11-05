/**
 * THECO — Assignment Type Registry
 *
 * Central mapping of agent → allowed assignment types.
 * THECO rejects any assignment whose agent cannot perform the requested type.
 */

const {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID,
  normalizeSpecialistId
} = require("../specialistIdentity");

const EVIDENCE_ASSOCIATION_TYPES = [
  "conversation_structure_search",
  "timeline_anchor_search",
  "project_relationship_scan",
  "session_relationship_scan"
];

const AGENT_ASSIGNMENT_TYPES = {
  smith: ["integrity_scan"],
  [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: EVIDENCE_ASSOCIATION_TYPES,
  [EVIDENCE_ASSOCIATION_LEGACY_ID]: EVIDENCE_ASSOCIATION_TYPES,
  watson: ["conversation_reconstruction", "timeline_reconstruction", "project_reconstruction", "milestone_reconstruction"]
};

const VALID_AGENTS = ["smith", EVIDENCE_ASSOCIATION_SPECIALIST_ID, "watson"];
const VALID_ASSIGNMENT_TYPES = [...new Set(Object.values(AGENT_ASSIGNMENT_TYPES).flat())];

/**
 * Returns the allowed assignment types for a given agent.
 */
function typesForAgent(agent) {
  return AGENT_ASSIGNMENT_TYPES[normalizeSpecialistId(agent)] || [];
}

/**
 * Returns true if the agent is permitted to perform the given type.
 */
function agentCanPerform(agent, type) {
  const allowed = typesForAgent(agent);
  return allowed.includes(type);
}

module.exports = {
  AGENT_ASSIGNMENT_TYPES,
  VALID_AGENTS,
  VALID_ASSIGNMENT_TYPES,
  typesForAgent,
  agentCanPerform
};
