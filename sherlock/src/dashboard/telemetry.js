export const EVIDENCE_ASSOCIATION_SPECIALIST_ID = "evidence_association_specialist";
export const AGENT_COLORS = { smith: "emerald", [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: "purple", watson: "cyan" };
export const AGENT_NAMES = { smith: "Lestrade", [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: "Wiggins", watson: "Mycroft" };

export const TELEMETRY_TO_AGENT = {
    "47": EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    agent47: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    agent_47: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    forty_seven: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    [EVIDENCE_ASSOCIATION_SPECIALIST_ID]: EVIDENCE_ASSOCIATION_SPECIALIST_ID,
    smith: "smith",
    watson: "watson",
    theco: null
};

export const TELEMETRY_MESSAGES = {
    TASK_RECEIVED: "Task received, claiming...",
    TASK_STARTED: "Task started",
    LOADING_EVIDENCE: "Loading evidence",
    INVALID_EVIDENCE: "Evidence not found",
    REQUESTING_CAPABILITY: "Requesting model capability",
    COST_BOSS_SELECTED: "Model selected",
    MODEL_TIMEOUT: "Model timed out",
    MODEL_COMPLETE: "Model response received",
    WRITING_FINDING: "Writing finding",
    WRITING_DECISION: "Writing decision",
    TASK_COMPLETE: "Task complete",
    TASK_FAILED: "Task failed",
    TASK_ESCALATED: "Task escalated",
    NO_ROUTE: "No model route available",
    DETERMINISTIC_ASSESSMENT_STARTED: "Running deterministic integrity assessment",
    ARTIFACT_ASSESSED: "Artifact assessed",
    AGGREGATE_SUMMARY: "Integrity summary",
    DETERMINISTIC_ASSESSMENT_COMPLETE: "Deterministic assessment complete",
    DETERMINISTIC_ANALYSIS_STARTED: "Running deterministic structure analysis",
    STRUCTURE_ASSESSED: "Evidence structure assessed",
    CROSS_EVIDENCE_ANALYSIS: "Cross-evidence analysis",
    GROUPS_FORMED: "Evidence groups formed",
    DETERMINISTIC_ANALYSIS_COMPLETE: "Structure analysis complete",
    ASSIGNMENT_RECEIVED: "Assignment received, claiming...",
    READING_STRUCTURAL_FINDINGS: "Reading structural findings from Wiggins",
    READING_INTEGRITY_FINDINGS: "Reading integrity findings from Lestrade",
    DETERMINISTIC_RECONSTRUCTION_STARTED: "Running deterministic reconstruction",
    CHRONOLOGY_BUILT: "Chronological order built",
    MILESTONES_FOUND: "Milestones identified",
    CROSS_AGENT_ISSUE: "Cross-agent contradiction detected",
    EVIDENCE_QUALITY_RESULT: "Evidence quality assessed",
    DETERMINISTIC_RECONSTRUCTION_COMPLETE: "Reconstruction analysis complete",
    WRITING_FINDINGS: "Writing reconstruction finding",
    WRITING_DECISIONS: "Writing reconstruction decision",
    ASSIGNMENT_COMPLETE: "Assignment complete"
};
