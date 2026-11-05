import test from "node:test";
import assert from "node:assert/strict";
import {
    DECISION_LABELS,
    formatDecisionLabel,
    normalizeDecision,
    normalizeAllEntries
} from "../src/decisionLedgerModel.js";

test("canonical decision codes are labeled", () => {
    for (const code of [
        "PIPELINE_COMPLETE",
        "INVESTIGATION_FAILED",
        "RETRIEVAL_COMPLETE",
        "SYNTHESIS_COMPLETE",
        "TIMELINE_RECONSTRUCTION_COMPLETED",
        "CHRONOS_SUMMARY_COMPLETED",
        "CHRONOS_REINGESTION_PREVENTED"
    ]) {
        assert.ok(DECISION_LABELS[code], `missing label for ${code}`);
        assert.notEqual(formatDecisionLabel(code), code, `unformatted label for ${code}`);
    }
});

test("normalizeDecision reads decisionCode OR decision and canonical fields", () => {
    const legacy = normalizeDecision({
        id: "d1",
        agent: "smith",
        decision: "ACCEPT_EVIDENCE",
        confidence: 0.9,
        createdAt: 1
    });
    assert.equal(legacy.decisionCode, "ACCEPT_EVIDENCE");
    assert.equal(legacy.label, "Evidence Accepted");

    const canonical = normalizeDecision({
        id: "d2",
        agent: "chronos",
        decisionCode: "TIMELINE_RECONSTRUCTION_COMPLETED",
        action: "Timeline reconstruction completed",
        status: "complete",
        durationMs: 250,
        confidence: 0.84,
        summary: "3 sessions reconstructed.",
        scope: "project",
        evidenceIds: ["ev_1"],
        reasonCodes: ["ARTIFACTS_NORMALIZED"],
        createdAt: 2
    });
    assert.equal(canonical.agent, "chronos");
    assert.equal(canonical.decisionCode, "TIMELINE_RECONSTRUCTION_COMPLETED");
    assert.equal(canonical.action, "Timeline reconstruction completed");
    assert.equal(canonical.status, "complete");
    assert.equal(canonical.durationMs, 250);
    assert.equal(canonical.confidence, 0.84);
    assert.equal(canonical.summary, "3 sessions reconstructed.");
    assert.equal(canonical.scope, "project");
    assert.equal(canonical.evidenceCount, 1);
});

test("normalizeAllEntries accepts a project-scoped decision-only stream", () => {
    const entries = normalizeAllEntries({
        decisions: [
            {
                id: "c1",
                agent: "chronos",
                decisionCode: "CHRONOS_REINGESTION_PREVENTED",
                status: "complete_with_warnings",
                createdAt: 3
            },
            {
                id: "c0",
                agent: "chronos",
                decisionCode: "TIMELINE_RECONSTRUCTION_COMPLETED",
                createdAt: 4
            }
        ],
        tasks: [],
        claims: [],
        synthesis: null
    });
    assert.equal(entries.length, 2);
    assert.equal(entries[0].id, "c0", "newest first");
});
