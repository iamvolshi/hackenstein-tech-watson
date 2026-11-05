/* ============================================
   SHERLOCK — Decision Ledger Model
   Pure normalization, classification, and formatting
   logic for the Agent Decision Ledger.
   No Firebase or DOM dependencies.
   ============================================ */

import { normalizeSpecialistId } from "./specialistIdentity.js";

/* ─── Decision label mapping ─── */
export const DECISION_LABELS = Object.freeze({
    ACCEPT_EVIDENCE: "Evidence Accepted",
    FLAG_EVIDENCE: "Evidence Flagged for Review",
    REJECT_EVIDENCE: "Evidence Rejected",
    STRUCTURE_IDENTIFIED: "Structure Identified",
    STRUCTURE_SUSPECTED: "Structure Suspected",
    NO_STRUCTURE_FOUND: "No Structure Found",
    RECONSTRUCTION_COMPLETE: "Reconstruction Complete",
    PARTIAL_RECONSTRUCTION: "Partial Reconstruction",
    INSUFFICIENT_DATA: "Insufficient Data for Conclusion",
    PLAN_REJECTED: "Plan Rejected",
    DISPATCH_PARALLEL: "Parallel Dispatch",
    DEPENDENCY_WAIT: "Dependency Wait",
    PIPELINE_COMPLETE: "Pipeline Complete",
    INVESTIGATION_FAILED: "Investigation Failed",
    RETRIEVAL_COMPLETE: "Evidence Retrieval Complete",
    SYNTHESIS_COMPLETE: "Synthesis Complete",
    TIMELINE_RECONSTRUCTION_COMPLETED: "Timeline Reconstruction Completed",
    CHRONOS_SUMMARY_COMPLETED: "Chronos Summary Completed",
    CHRONOS_REINGESTION_PREVENTED: "Re-ingestion Prevented",
    ERIE_UNKNOWN_INVESTIGATED: "ERIE Known Unknown Investigated"
});

export function formatDecisionLabel(code) {
    return DECISION_LABELS[code] || String(code || "Unknown Decision").replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

/* ─── Event classification ─── */

export function classifyEvent(raw, source) {
    if (source === "decisions") return "decision";
    if (source === "tasks") {
        const status = String(raw.status || "").toLowerCase();
        if (status === "complete" || status === "completed") return "action";
        if (status === "escalated" || status === "failed") return "escalation";
        return "action";
    }
    if (source === "claims") {
        const status = String(raw.status || "").toLowerCase();
        if (status === "disputed" || status === "contradicted") return "escalation";
        return "decision";
    }
    return "action";
}

/* ─── Timestamp extraction (Firestore Timestamp or millis) ─── */

export function toMillis(value) {
    if (!value) return 0;
    if (typeof value === "number") return value;
    if (typeof value === "object" && typeof value.toMillis === "function") return value.toMillis();
    if (typeof value === "object" && typeof value.seconds === "number") return value.seconds * 1000 + (value.nanoseconds || 0) / 1e6;
    if (typeof value === "string") return Date.parse(value) || 0;
    if (value instanceof Date) return value.getTime();
    return 0;
}

/* ─── Deterministic tie-breaking: source order weight ─── */
export const SOURCE_ORDER = Object.freeze({ decisions: 0, claims: 1, synthesis: 2, tasks: 3 });

/* ─── Deduplication key ─── */
export function deduplicationKey(entry) {
    return `${entry.agent}:${entry.decisionCode || entry.label}:${entry.sourceCollection}`;
}

/* ─── Resolve next action from decision code ─── */
function resolveDecisionNextAction(code) {
    if (code === "REJECT_EVIDENCE") return "Evidence excluded from conclusions";
    if (code === "FLAG_EVIDENCE") return "Flagged for manual review";
    if (code === "INSUFFICIENT_DATA") return "Investigation may require additional evidence";
    if (code === "RECONSTRUCTION_COMPLETE") return "Proceeding to synthesis";
    if (code === "PARTIAL_RECONSTRUCTION") return "Partial reconstruction — gaps remain";
    if (code === "PLAN_REJECTED") return "Orchestration plan requires revision";
    if (code === "STRUCTURE_SUSPECTED") return "Structure flagged for review";
    if (code === "PIPELINE_COMPLETE") return "Investigation complete";
    if (code === "SYNTHESIS_COMPLETE") return "Conclusion available";
    if (code === "CHRONOS_REINGESTION_PREVENTED") return "Source already ingested";
    return null;
}

/* ─── Normalize a decision document ─── */
export function normalizeDecision(d) {
    const agent = normalizeSpecialistId(d.agent);
    const code = d.decisionCode || d.decision || null;
    return {
        id: d.id || "unknown",
        timestamp: toMillis(d.createdAt),
        agent,
        eventType: "decision",
        sourceCollection: "decisions",
        sourceDocument: d.id,
        label: formatDecisionLabel(code),
        decisionCode: code,
        action: d.action || null,
        status: d.status || null,
        durationMs: typeof d.durationMs === "number" ? d.durationMs : null,
        confidence: typeof d.confidence === "number" ? d.confidence : null,
        evidenceCount: Array.isArray(d.evidenceIds) ? d.evidenceIds.length : 0,
        evidenceIds: Array.isArray(d.evidenceIds) ? d.evidenceIds : [],
        sourceIds: Array.isArray(d.sourceIds) ? d.sourceIds : [],
        artifactIds: Array.isArray(d.artifactIds) ? d.artifactIds : [],
        metadata: d.metadata && typeof d.metadata === "object" ? d.metadata : null,
        reasonCodes: Array.isArray(d.reasonCodes) ? d.reasonCodes : [],
        summary: d.summary || null,
        rationale: d.rationale || null,
        scope: d.scope || null,
        findingSummary: d.findingSummary || null,
        findingFlags: [],
        nextAction: resolveDecisionNextAction(code),
        humanReviewRequired: false,
        taskId: d.taskId || null,
        planId: d.planId || null,
        _sortSource: SOURCE_ORDER.decisions
    };
}

/* ─── Normalize a task document ─── */
export function normalizeTask(t) {
    const agent = normalizeSpecialistId(t.agent);
    const status = String(t.status || "").toLowerCase();
    const eventType = classifyEvent(t, "tasks");
    const evidenceIds = Array.isArray(t.evidenceIds) ? t.evidenceIds : [];

    let label;
    if (status === "complete" || status === "completed") {
        label = "Task completed";
    } else if (status === "escalated") {
        label = "Task escalated";
    } else if (status === "failed") {
        label = "Task failed";
    } else if (status === "running") {
        label = "Task in progress";
    } else if (status === "claimed") {
        label = "Task claimed";
    } else {
        label = `Task ${status}`;
    }

    let nextAction = null;
    if (status === "complete" || status === "completed") {
        nextAction = t.completedAt ? "Completed" : "Completed (no timestamp)";
    } else if (status === "escalated") {
        nextAction = "Requires human review";
    } else if (status === "failed") {
        nextAction = Array.isArray(t.errorLog) && t.errorLog.length > 0 ? t.errorLog[0] : "Task failed";
    }

    return {
        id: t.id || "unknown",
        timestamp: toMillis(t.createdAt),
        agent,
        eventType,
        sourceCollection: "tasks",
        sourceDocument: t.id,
        label,
        decisionCode: null,
        confidence: null,
        evidenceCount: evidenceIds.length,
        evidenceIds,
        reasonCodes: [],
        findingSummary: null,
        findingFlags: [],
        nextAction,
        humanReviewRequired: eventType === "escalation",
        taskId: t.id || null,
        planId: null,
        _sortSource: SOURCE_ORDER.tasks
    };
}

/* ─── Normalize a claim document ─── */
export function normalizeClaim(c) {
    const status = String(c.status || "").toLowerCase();
    const eventType = classifyEvent(c, "claims");
    const evidenceIds = Array.isArray(c.evidenceIds) ? c.evidenceIds : [];

    let label;
    if (status === "disputed") {
        label = "Claim disputed";
    } else if (status === "contradicted") {
        label = "Claim contradicted";
    } else if (status === "confirmed") {
        label = "Claim confirmed";
    } else if (status === "supported") {
        label = "Claim supported";
    } else if (status === "likely") {
        label = "Claim likely";
    } else if (status === "possible") {
        label = "Claim possible";
    } else {
        label = `Claim: ${status}`;
    }

    const domain = c.domain || null;

    return {
        id: c.id || "unknown",
        timestamp: toMillis(c.createdAt),
        agent: normalizeSpecialistId(Array.isArray(c.specialists) ? c.specialists[0] : "claim_specialist"),
        eventType,
        sourceCollection: "claims",
        sourceDocument: c.id,
        label,
        decisionCode: null,
        confidence: typeof c.confidence === "number" ? c.confidence : null,
        evidenceCount: evidenceIds.length,
        evidenceIds,
        reasonCodes: domain ? [domain] : [],
        findingSummary: c.statement || null,
        findingFlags: [],
        nextAction: (status === "disputed" || status === "contradicted") ? "Requires manual resolution" : null,
        humanReviewRequired: eventType === "escalation",
        taskId: null,
        planId: null,
        _sortSource: SOURCE_ORDER.claims
    };
}

/* ─── Normalize synthesis (mutable — treated as current conclusion, not historical event) ─── */
export function normalizeSynthesis(synthesis) {
    if (!synthesis || !synthesis.conclusion) return null;

    return {
        id: "synthesis-latest",
        timestamp: toMillis(synthesis.updatedAt || synthesis.createdAt),
        agent: "sherlock",
        eventType: "decision",
        sourceCollection: "synthesis",
        sourceDocument: "latest",
        label: "Investigation synthesis updated",
        decisionCode: null,
        confidence: typeof synthesis.confidence === "number" ? synthesis.confidence : null,
        evidenceCount: 0,
        evidenceIds: [],
        reasonCodes: [],
        findingSummary: synthesis.conclusion || synthesis.summary || null,
        findingFlags: [],
        nextAction: "Current conclusion",
        humanReviewRequired: false,
        taskId: null,
        planId: null,
        _sortSource: SOURCE_ORDER.synthesis,
        _isSynthesis: true
    };
}

/* ─── Merge, deduplicate, sort ─── */
export function normalizeAllEntries(data) {
    const entries = [];

    for (const d of (data.decisions || [])) entries.push(normalizeDecision(d));
    for (const t of (data.tasks || [])) entries.push(normalizeTask(t));
    for (const c of (data.claims || [])) entries.push(normalizeClaim(c));

    const synth = normalizeSynthesis(data.synthesis);
    if (synth) entries.push(synth);

    /* Deduplicate: same agent + same decisionCode/label + same source → keep first */
    const seen = new Set();
    const deduped = [];
    for (const entry of entries) {
        const key = deduplicationKey(entry);
        if (seen.has(key)) continue;
        seen.add(key);
        deduped.push(entry);
    }

    /* Sort: timestamp descending, deterministic tie-breaking by source order */
    deduped.sort((a, b) => {
        if (b.timestamp !== a.timestamp) return b.timestamp - a.timestamp;
        return a._sortSource - b._sortSource;
    });

    return deduped;
}

/* ─── Filter by event type ─── */
export function filterByEventType(entries, filter) {
    if (!filter || filter === "all") return entries;
    return entries.filter((e) => e.eventType === filter);
}

/* ─── Format timestamp ─── */
export function formatTimestamp(millis) {
    if (!millis) return "";
    const d = new Date(millis);
    const now = new Date();
    const isToday = d.toDateString() === now.toDateString();
    const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    if (isToday) return time;
    return `${d.toLocaleDateString([], { month: "short", day: "numeric" })} ${time}`;
}
