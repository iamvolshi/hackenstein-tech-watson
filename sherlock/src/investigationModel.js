export { getCaseStatusPresentation } from "./workspacePresentationModel.js";

export const INVESTIGATION_TERMINAL_STATES = Object.freeze([
    "complete", "complete_with_warnings", "failed", "cancelled"
]);

export const PROGRESSIVE_PHASES = Object.freeze([
    "queued", "running", "synthesizing", "generating_questions",
    "investigating", "refining", "completed"
]);

export const PROGRESSIVE_PHASE_LABELS = Object.freeze({
    queued: "Queued",
    running: "Investigating",
    synthesizing: "Synthesizing",
    generating_questions: "Generating Follow-up Questions",
    investigating: "Deepening Investigation",
    refining: "Refining Report",
    completed: "Completed"
});

export const PROGRESSIVE_PHASE_DESCRIPTIONS = Object.freeze({
    queued: "Evidence imported, investigation awaiting dispatch.",
    running: "Specialists are actively processing evidence.",
    synthesizing: "Aggregating findings into a coherent report.",
    generating_questions: "Evaluating findings for new investigative leads.",
    investigating: "Pursuing new questions raised by previous findings.",
    refining: "Updating the report with new evidence and conclusions.",
    completed: "All meaningful investigative avenues have been exhausted."
});

export function investigationPhase(status, assignments = [], synthesis = null, progressivePhase = null) {
    // If progressive phase is set, use it
    if (progressivePhase && PROGRESSIVE_PHASES.includes(progressivePhase)) {
        if (progressivePhase === "completed") return "COMPLETE";
        return progressivePhase.toUpperCase();
    }
    // Fall back to legacy phase detection
    if (status === "ready_for_review" || status === "draft") return "PLAN_REVIEW";
    if (status === "approved" || status === "queued") return "QUEUED";
    if (status === "paused") return "PAUSED";
    if (status === "failed") return "FAILED";
    if (status === "cancelled") return "CANCELLED";
    if (status === "complete_with_warnings") return "COMPLETE_WITH_WARNINGS";
    if (status === "complete" || synthesis?.status === "complete") return "COMPLETE";
    if (status === "active" || status === "processing" || assignments.some((item) => ["running", "dispatched"].includes(item.status))) return "ACTIVE";
    return "CLOSED";
}

export function progressivePhaseLabel(phase) {
    return PROGRESSIVE_PHASE_LABELS[phase] || phase || "Unknown";
}

export function progressivePhaseDescription(phase) {
    return PROGRESSIVE_PHASE_DESCRIPTIONS[phase] || "";
}

export function isProgressiveComplete(phase) {
    return phase === "completed";
}

export function readableConfidence(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return "Not rated";
    if (number >= 0.75) return "High";
    if (number >= 0.45) return "Moderate";
    return "Low";
}

export function findingEvidenceIds(finding = {}, evidenceMap = {}) {
    const list = (value) => Array.isArray(value) ? value : [];
    return [...new Set([
        ...list(finding.artifactIds),
        ...list(finding.evidenceIds).map((id) => evidenceMap[id]).filter(Boolean),
        ...list(finding.findings).flatMap((item) => list(item.artifactIds)),
        ...list(finding.assessments).map((item) => item.artifactId).filter(Boolean)
    ])].slice(0, 12);
}

export function boundedFindings(findings, maximum = 50) {
    return (Array.isArray(findings) ? findings : []).slice(0, Math.max(0, maximum));
}
