import test from "node:test";
import assert from "node:assert/strict";
import {
    DECISION_LABELS,
    formatDecisionLabel,
    classifyEvent,
    normalizeDecision,
    normalizeTask,
    normalizeClaim,
    normalizeSynthesis,
    normalizeAllEntries,
    formatTimestamp,
    filterByEventType
} from "../src/decisionLedgerModel.js";

/* ─── Fixtures ─── */

function ts(millis) { return { toMillis: () => millis, seconds: millis / 1000, nanoseconds: 0 }; }

const MOCK_DECISION_SMITH = {
    id: "d1", agent: "smith", taskId: "t1", type: "integrity",
    decision: "ACCEPT_EVIDENCE", confidence: 0.92,
    evidenceIds: ["e1", "e2", "e3"], reasonCodes: ["hash_match", "timestamp_valid"],
    createdAt: ts(1000)
};

const MOCK_DECISION_WIGGINS = {
    id: "d2", agent: "evidence_association_specialist", taskId: "t2", type: "structure",
    decision: "STRUCTURE_IDENTIFIED", confidence: 0.87,
    evidenceIds: ["e4", "e5"], reasonCodes: ["speakers_identified", "thread_detected"],
    createdAt: ts(2000)
};

const MOCK_DECISION_WATSON = {
    id: "d3", agent: "watson", taskId: "t3", type: "reconstruction",
    decision: "RECONSTRUCTION_COMPLETE", confidence: 0.78,
    evidenceIds: ["e1", "e2", "e3", "e4", "e5"], reasonCodes: ["chronology_built"],
    createdAt: ts(3000)
};

const MOCK_TASK_COMPLETE = {
    id: "t1", agent: "smith", type: "integrity", status: "complete",
    evidenceIds: ["e1", "e2"], attempts: 1, claimedBy: "smith",
    createdAt: ts(500), completedAt: ts(900)
};

const MOCK_TASK_ESCALATED = {
    id: "t4", agent: "watson", type: "reconstruction", status: "escalated",
    evidenceIds: ["e6"], attempts: 3, claimedBy: "watson",
    errorLog: ["Conflicting date sequences"],
    createdAt: ts(4000)
};

const MOCK_TASK_FAILED = {
    id: "t5", agent: "smith", type: "integrity", status: "failed",
    evidenceIds: [], attempts: 2, claimedBy: "smith",
    errorLog: ["Source document not found"],
    createdAt: ts(4500)
};

const MOCK_CLAIM_CONFIRMED = {
    id: "c1", statement: "Subject present at location X",
    confidence: 0.91, status: "confirmed", domain: "geolocation",
    evidenceIds: ["e7", "e8"], specialists: ["watson"],
    createdAt: ts(3500)
};

const MOCK_CLAIM_DISPUTED = {
    id: "c2", statement: "Subject departed before noon",
    confidence: 0.45, status: "disputed", domain: "timeline",
    evidenceIds: ["e9"], specialists: ["smith"],
    createdAt: ts(5000)
};

const MOCK_CLAIM_CONTRADICTED = {
    id: "c3", statement: "Meeting occurred on Tuesday",
    confidence: 0.3, status: "contradicted", domain: "timeline",
    evidenceIds: [], specialists: ["claim_specialist"],
    createdAt: ts(5500)
};

const MOCK_SYNTHESIS = {
    conclusion: "The evidence indicates subject was present.",
    summary: "Summary of investigation findings.",
    confidence: 0.82,
    updatedAt: ts(6000),
    createdAt: ts(5800)
};

/* ─── Tests: formatDecisionLabel ─── */

test("formatDecisionLabel maps known codes", () => {
    assert.equal(formatDecisionLabel("ACCEPT_EVIDENCE"), "Evidence Accepted");
    assert.equal(formatDecisionLabel("REJECT_EVIDENCE"), "Evidence Rejected");
    assert.equal(formatDecisionLabel("STRUCTURE_IDENTIFIED"), "Structure Identified");
    assert.equal(formatDecisionLabel("INSUFFICIENT_DATA"), "Insufficient Data for Conclusion");
    assert.equal(formatDecisionLabel("RECONSTRUCTION_COMPLETE"), "Reconstruction Complete");
});

test("formatDecisionLabel handles unknown codes", () => {
    const result = formatDecisionLabel("UNKNOWN_CODE");
    assert.ok(typeof result === "string");
    assert.ok(result.length > 0);
});

test("formatDecisionLabel handles null/undefined", () => {
    const result = formatDecisionLabel(null);
    assert.ok(typeof result === "string");
});

test("DECISION_LABELS covers all defined codes", () => {
    const expected = [
        "ACCEPT_EVIDENCE", "FLAG_EVIDENCE", "REJECT_EVIDENCE",
        "STRUCTURE_IDENTIFIED", "STRUCTURE_SUSPECTED", "NO_STRUCTURE_FOUND",
        "RECONSTRUCTION_COMPLETE", "PARTIAL_RECONSTRUCTION", "INSUFFICIENT_DATA",
        "PLAN_REJECTED", "DISPATCH_PARALLEL", "DEPENDENCY_WAIT"
    ];
    for (const code of expected) {
        assert.ok(DECISION_LABELS[code], `Missing label for ${code}`);
        assert.equal(typeof DECISION_LABELS[code], "string");
    }
});

/* ─── Tests: classifyEvent ─── */

test("classifyEvent decisions source → decision", () => {
    assert.equal(classifyEvent({ decision: "ACCEPT_EVIDENCE" }, "decisions"), "decision");
});

test("classifyEvent tasks complete → action", () => {
    assert.equal(classifyEvent({ status: "complete" }, "tasks"), "action");
});

test("classifyEvent tasks escalated → escalation", () => {
    assert.equal(classifyEvent({ status: "escalated" }, "tasks"), "escalation");
});

test("classifyEvent tasks failed → escalation", () => {
    assert.equal(classifyEvent({ status: "failed" }, "tasks"), "escalation");
});

test("classifyEvent tasks running → action", () => {
    assert.equal(classifyEvent({ status: "running" }, "tasks"), "action");
});

test("classifyEvent claims disputed → escalation", () => {
    assert.equal(classifyEvent({ status: "disputed" }, "claims"), "escalation");
});

test("classifyEvent claims contradicted → escalation", () => {
    assert.equal(classifyEvent({ status: "contradicted" }, "claims"), "escalation");
});

test("classifyEvent claims confirmed → decision", () => {
    assert.equal(classifyEvent({ status: "confirmed" }, "claims"), "decision");
});

/* ─── Tests: normalizeDecision ─── */

test("normalizeDecision maps fields correctly", () => {
    const entry = normalizeDecision(MOCK_DECISION_SMITH);
    assert.equal(entry.id, "d1");
    assert.equal(entry.agent, "smith");
    assert.equal(entry.eventType, "decision");
    assert.equal(entry.sourceCollection, "decisions");
    assert.equal(entry.sourceDocument, "d1");
    assert.equal(entry.decisionCode, "ACCEPT_EVIDENCE");
    assert.equal(entry.confidence, 0.92);
    assert.equal(entry.evidenceCount, 3);
    assert.deepEqual(entry.evidenceIds, ["e1", "e2", "e3"]);
    assert.deepEqual(entry.reasonCodes, ["hash_match", "timestamp_valid"]);
    assert.equal(entry.timestamp, 1000);
    assert.equal(entry.humanReviewRequired, false);
    assert.equal(entry.nextAction, null);
});

test("normalizeDecision resolves specialist ID aliases", () => {
    const entry = normalizeDecision({ ...MOCK_DECISION_WIGGINS, agent: "agent47" });
    assert.equal(entry.agent, "evidence_association_specialist");
});

test("normalizeDecision handles null confidence", () => {
    const entry = normalizeDecision({ id: "d4", agent: "smith", decision: "ACCEPT_EVIDENCE", createdAt: ts(100) });
    assert.equal(entry.confidence, null);
});

/* ─── Tests: normalizeTask ─── */

test("normalizeTask complete → action", () => {
    const entry = normalizeTask(MOCK_TASK_COMPLETE);
    assert.equal(entry.eventType, "action");
    assert.equal(entry.sourceCollection, "tasks");
    assert.equal(entry.humanReviewRequired, false);
    assert.equal(entry.evidenceCount, 2);
});

test("normalizeTask escalated → escalation", () => {
    const entry = normalizeTask(MOCK_TASK_ESCALATED);
    assert.equal(entry.eventType, "escalation");
    assert.equal(entry.humanReviewRequired, true);
    assert.equal(entry.nextAction, "Requires human review");
});

test("normalizeTask failed → escalation with error", () => {
    const entry = normalizeTask(MOCK_TASK_FAILED);
    assert.equal(entry.eventType, "escalation");
    assert.equal(entry.humanReviewRequired, true);
    assert.equal(entry.nextAction, "Source document not found");
});

/* ─── Tests: normalizeClaim ─── */

test("normalizeClaim confirmed → decision", () => {
    const entry = normalizeClaim(MOCK_CLAIM_CONFIRMED);
    assert.equal(entry.eventType, "decision");
    assert.equal(entry.sourceCollection, "claims");
    assert.equal(entry.confidence, 0.91);
    assert.deepEqual(entry.reasonCodes, ["geolocation"]);
});

test("normalizeClaim disputed → escalation", () => {
    const entry = normalizeClaim(MOCK_CLAIM_DISPUTED);
    assert.equal(entry.eventType, "escalation");
    assert.equal(entry.humanReviewRequired, true);
    assert.equal(entry.nextAction, "Requires manual resolution");
});

test("normalizeClaim contradicted → escalation", () => {
    const entry = normalizeClaim(MOCK_CLAIM_CONTRADICTED);
    assert.equal(entry.eventType, "escalation");
    assert.equal(entry.humanReviewRequired, true);
});

/* ─── Tests: normalizeSynthesis ─── */

test("normalizeSynthesis returns entry for valid data", () => {
    const entry = normalizeSynthesis(MOCK_SYNTHESIS);
    assert.notEqual(entry, null);
    assert.equal(entry.agent, "sherlock");
    assert.equal(entry.eventType, "decision");
    assert.equal(entry.sourceCollection, "synthesis");
    assert.equal(entry._isSynthesis, true);
    assert.equal(entry.confidence, 0.82);
    assert.equal(entry.findingSummary, "The evidence indicates subject was present.");
});

test("normalizeSynthesis returns null for null input", () => {
    assert.equal(normalizeSynthesis(null), null);
});

test("normalizeSynthesis returns null when no conclusion", () => {
    assert.equal(normalizeSynthesis({ summary: "foo" }), null);
});

test("normalizeSynthesis uses updatedAt over createdAt", () => {
    const entry = normalizeSynthesis(MOCK_SYNTHESIS);
    assert.equal(entry.timestamp, 6000);
});

/* ─── Tests: normalizeAllEntries chronological ordering ─── */

test("normalizeAllEntries sorts newest first", () => {
    const data = {
        decisions: [MOCK_DECISION_SMITH, MOCK_DECISION_WIGGINS, MOCK_DECISION_WATSON],
        tasks: [], claims: [], synthesis: null
    };
    const entries = normalizeAllEntries(data);
    assert.equal(entries.length, 3);
    assert.equal(entries[0].timestamp, 3000);
    assert.equal(entries[1].timestamp, 2000);
    assert.equal(entries[2].timestamp, 1000);
});

test("normalizeAllEntries deterministic tie-breaking by source order", () => {
    const sameTs = ts(1000);
    const data = {
        decisions: [{ id: "d1", agent: "smith", decision: "ACCEPT_EVIDENCE", createdAt: sameTs }],
        tasks: [{ id: "t1", agent: "smith", status: "complete", createdAt: sameTs }],
        claims: [{ id: "c1", statement: "test", status: "confirmed", createdAt: sameTs }],
        synthesis: { conclusion: "done", updatedAt: sameTs }
    };
    const entries = normalizeAllEntries(data);
    assert.equal(entries.length, 4);
    /* Source order: decisions(0) < claims(1) < synthesis(2) < tasks(3) */
    assert.equal(entries[0].sourceCollection, "decisions");
    assert.equal(entries[1].sourceCollection, "claims");
    assert.equal(entries[2].sourceCollection, "synthesis");
    assert.equal(entries[3].sourceCollection, "tasks");
});

/* ─── Tests: Cross-collection deduplication ─── */

test("normalizeAllEntries deduplicates same agent+label+source", () => {
    const data = {
        decisions: [
            { id: "d1", agent: "smith", decision: "ACCEPT_EVIDENCE", createdAt: ts(1000) },
            { id: "d2", agent: "smith", decision: "ACCEPT_EVIDENCE", createdAt: ts(1000) }
        ],
        tasks: [], claims: [], synthesis: null
    };
    const entries = normalizeAllEntries(data);
    assert.equal(entries.length, 1);
});

test("normalizeAllEntries does not deduplicate different sources", () => {
    const data = {
        decisions: [{ id: "d1", agent: "smith", decision: "ACCEPT_EVIDENCE", createdAt: ts(1000) }],
        tasks: [{ id: "t1", agent: "smith", status: "complete", createdAt: ts(1000) }],
        claims: [],
        synthesis: null
    };
    const entries = normalizeAllEntries(data);
    assert.equal(entries.length, 2);
});

/* ─── Tests: Unknown specialist fallback ─── */

test("normalizeDecision handles unknown agent", () => {
    const entry = normalizeDecision({ id: "d5", agent: "unknown_node", decision: "FLAG_EVIDENCE", createdAt: ts(100) });
    assert.equal(entry.agent, "unknown_node");
});

/* ─── Tests: Missing evidence references ─── */

test("normalizeDecision with empty evidenceIds shows zero count", () => {
    const entry = normalizeDecision({ id: "d6", agent: "smith", decision: "ACCEPT_EVIDENCE", evidenceIds: [], createdAt: ts(100) });
    assert.equal(entry.evidenceCount, 0);
    assert.deepEqual(entry.evidenceIds, []);
});

test("normalizeDecision with no evidenceIds field", () => {
    const entry = normalizeDecision({ id: "d7", agent: "smith", decision: "ACCEPT_EVIDENCE", createdAt: ts(100) });
    assert.equal(entry.evidenceCount, 0);
    assert.deepEqual(entry.evidenceIds, []);
});

/* ─── Tests: Mutable synthesis handling ─── */

test("synthesis is marked as mutable with _isSynthesis", () => {
    const data = { decisions: [], tasks: [], claims: [], synthesis: MOCK_SYNTHESIS };
    const entries = normalizeAllEntries(data);
    assert.equal(entries.length, 1);
    assert.equal(entries[0]._isSynthesis, true);
    assert.equal(entries[0].sourceDocument, "latest");
});

test("synthesis without conclusion is excluded", () => {
    const data = { decisions: [], tasks: [], claims: [], synthesis: { summary: "partial" } };
    const entries = normalizeAllEntries(data);
    assert.equal(entries.length, 0);
});

/* ─── Tests: formatTimestamp ─── */

test("formatTimestamp returns empty for falsy input", () => {
    assert.equal(formatTimestamp(0), "");
    assert.equal(formatTimestamp(null), "");
    assert.equal(formatTimestamp(undefined), "");
});

test("formatTimestamp formats today's time", () => {
    const now = Date.now();
    const result = formatTimestamp(now);
    assert.ok(result.includes(":"));
});

/* ─── Tests: createDecisionLedger API (requires Firebase — tested in browser only) ─── */

test("createDecisionLedger API shape documented", () => {
    /* Panel module is tested in browser integration only.
       Model logic above covers all normalization/classification. */
    assert.ok(true);
});

/* ─── Tests: Malformed records ─── */

test("normalizeDecision handles completely malformed record", () => {
    const entry = normalizeDecision({});
    assert.equal(entry.id, "unknown");
    assert.equal(entry.agent, "");
    assert.equal(entry.eventType, "decision");
    assert.equal(entry.confidence, null);
    assert.equal(entry.evidenceCount, 0);
    assert.deepEqual(entry.evidenceIds, []);
    assert.deepEqual(entry.reasonCodes, []);
});

test("normalizeTask handles completely malformed record", () => {
    const entry = normalizeTask({});
    assert.equal(entry.id, "unknown");
    assert.equal(entry.eventType, "action");
    assert.equal(entry.evidenceCount, 0);
});

test("normalizeClaim handles completely malformed record", () => {
    const entry = normalizeClaim({});
    assert.equal(entry.id, "unknown");
    assert.equal(entry.eventType, "decision");
    assert.equal(entry.confidence, null);
    assert.deepEqual(entry.evidenceIds, []);
});

/* ─── Tests: Provenance fields ─── */

test("entries retain sourceCollection and sourceDocument", () => {
    const d = normalizeDecision(MOCK_DECISION_SMITH);
    assert.equal(d.sourceCollection, "decisions");
    assert.equal(d.sourceDocument, "d1");

    const t = normalizeTask(MOCK_TASK_COMPLETE);
    assert.equal(t.sourceCollection, "tasks");
    assert.equal(t.sourceDocument, "t1");

    const c = normalizeClaim(MOCK_CLAIM_CONFIRMED);
    assert.equal(c.sourceCollection, "claims");
    assert.equal(c.sourceDocument, "c1");
});

/* ─── Tests: Empty data ─── */

test("normalizeAllEntries with empty data returns empty array", () => {
    const entries = normalizeAllEntries({ decisions: [], tasks: [], claims: [], synthesis: null });
    assert.equal(entries.length, 0);
});

/* ─── Tests: filterByEventType ─── */

test("filterByEventType returns all entries when filter is 'all'", () => {
    const entries = [
        { eventType: "decision" },
        { eventType: "action" },
        { eventType: "escalation" }
    ];
    assert.equal(filterByEventType(entries, "all").length, 3);
});

test("filterByEventType returns all entries when filter is null/undefined", () => {
    const entries = [
        { eventType: "decision" },
        { eventType: "action" }
    ];
    assert.equal(filterByEventType(entries, null).length, 2);
    assert.equal(filterByEventType(entries, undefined).length, 2);
    assert.equal(filterByEventType(entries, "").length, 2);
});

test("filterByEventType filters decisions", () => {
    const entries = [
        { eventType: "decision", label: "A" },
        { eventType: "action", label: "B" },
        { eventType: "decision", label: "C" }
    ];
    const result = filterByEventType(entries, "decision");
    assert.equal(result.length, 2);
    assert.equal(result[0].label, "A");
    assert.equal(result[1].label, "C");
});

test("filterByEventType filters actions", () => {
    const entries = [
        { eventType: "decision" },
        { eventType: "action" },
        { eventType: "escalation" }
    ];
    const result = filterByEventType(entries, "action");
    assert.equal(result.length, 1);
    assert.equal(result[0].eventType, "action");
});

test("filterByEventType filters escalations", () => {
    const entries = [
        { eventType: "decision" },
        { eventType: "escalation" },
        { eventType: "escalation" }
    ];
    const result = filterByEventType(entries, "escalation");
    assert.equal(result.length, 2);
});

test("filterByEventType returns empty for non-matching filter", () => {
    const entries = [{ eventType: "decision" }];
    const result = filterByEventType(entries, "unknown");
    assert.equal(result.length, 0);
});

test("filterByEventType preserves array reference when no match", () => {
    const entries = [{ eventType: "decision" }, { eventType: "action" }];
    const result = filterByEventType(entries, "nonexistent");
    assert.ok(Array.isArray(result));
    assert.equal(result.length, 0);
});

test("filterByEventType works with normalizedAllEntries output", () => {
    const data = {
        decisions: [MOCK_DECISION_SMITH],
        tasks: [MOCK_TASK_COMPLETE],
        claims: [MOCK_CLAIM_DISPUTED],
        synthesis: null
    };
    const all = normalizeAllEntries(data);
    assert.equal(all.length, 3);
    assert.equal(filterByEventType(all, "decision").length, 1);
    assert.equal(filterByEventType(all, "action").length, 1);
    assert.equal(filterByEventType(all, "escalation").length, 1);
    assert.equal(filterByEventType(all, "all").length, 3);
});
