const EVIDENCE_ASSOCIATION_SPECIALIST_ID = "evidence_association_specialist";
const EVIDENCE_ASSOCIATION_LEGACY_ID = "47";
const EVIDENCE_ASSOCIATION_ALIASES = Object.freeze([
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID,
  "Agent 47",
  "AGENT 47",
  "agent47",
  "agent_47",
  "forty_seven"
]);
const SPECIALIST_ID_ALIASES = Object.freeze({
  smith: "smith",
  "agent smith": "smith",
  lestrade: "smith",
  theco: "theco",
  mycroft: "theco",
  watson: "watson",
  "dr. watson": "watson",
  sherlock: "sherlock"
});

const SPECIALIST_IDENTITIES = Object.freeze({
  smith: Object.freeze({
    agentId: "smith",
    displayName: "Lestrade",
    roleTitle: "Evidence Integrity Specialist",
    description: "Verifies evidence integrity, provenance, source quality, and contradictions."
  }),
  [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: Object.freeze({
    agentId: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    displayName: "Wiggins",
    roleTitle: "Evidence Association Specialist",
    description: "Identifies related evidence structures, source groupings, and connections between artifacts."
  }),
  watson: Object.freeze({
    agentId: "watson",
    displayName: "Mycroft",
    roleTitle: "Investigation Coordinator",
    description: "Coordinates the investigation plan, specialist assignments, and progression toward synthesis."
  }),
  theco: Object.freeze({
    agentId: "theco",
    displayName: "Mycroft",
    roleTitle: "Investigation Coordinator",
    description: "Coordinates the investigation plan, specialist assignments, and progression toward synthesis."
  }),
  sherlock: Object.freeze({
    agentId: "sherlock",
    displayName: "SHERLOCK",
    roleTitle: "Investigative Conclusion",
    description: "Determines what the evidence establishes and presents the grounded investigative conclusion."
  })
});

function normalizeSpecialistId(value) {
  const text = String(value || "").trim();
  const lower = text.toLowerCase();
  if (EVIDENCE_ASSOCIATION_ALIASES.some((alias) => alias.toLowerCase() === lower)) {
    return EVIDENCE_ASSOCIATION_SPECIALIST_ID;
  }
  return SPECIALIST_ID_ALIASES[lower] || text;
}

function specialistIdentity(value) {
  const agentId = normalizeSpecialistId(value);
  return SPECIALIST_IDENTITIES[agentId] || {
    agentId,
    displayName: agentId || "Specialist",
    roleTitle: "Specialist"
  };
}

function isEvidenceAssociationSpecialist(value) {
  return normalizeSpecialistId(value) === EVIDENCE_ASSOCIATION_SPECIALIST_ID;
}

module.exports = {
  EVIDENCE_ASSOCIATION_SPECIALIST_ID,
  EVIDENCE_ASSOCIATION_LEGACY_ID,
  EVIDENCE_ASSOCIATION_ALIASES,
  SPECIALIST_ID_ALIASES,
  SPECIALIST_IDENTITIES,
  normalizeSpecialistId,
  specialistIdentity,
  isEvidenceAssociationSpecialist
};
