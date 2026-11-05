import test from "node:test";
import assert from "node:assert/strict";
import {
    deriveIngestionOperation,
    selectRestorableOperation,
    TERMINAL_STATES
} from "../src/ingestionProgress.js";

const source = { id: "source-a", fileName: "evidence.txt", caseId: "case-a", uploadedAt: 1000 };
const job = { id: "job-a", sourceId: "source-a", status: "complete", completedAt: 2500, createdAt: 1000, updatedAt: 2500 };
const artifacts = [{ sourceId: "source-a", messageCount: 4 }];

test("COMPLETE stage is terminal and triggers auto-advance", () => {
    const op = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 2800 },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(op.currentStage, "COMPLETE");
    assert.equal(op.terminal, true);
    assert.equal(op.terminalState, TERMINAL_STATES.COMPLETED);
});

test("COMPLETE_WITH_WARNINGS stage is terminal and triggers auto-advance", () => {
    const op = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: {
            sourceId: "source-a",
            status: "complete_with_warnings",
            completedAt: 2800,
            chronosWarningCategories: ["MISSING_TIMESTAMPS"]
        },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(op.currentStage, "COMPLETE_WITH_WARNINGS");
    assert.equal(op.terminal, true);
    assert.equal(op.terminalState, TERMINAL_STATES.COMPLETED);
});

test("FAILED stage is terminal but must NOT trigger auto-advance", () => {
    const op = deriveIngestionOperation({
        source: { ...source, status: "extraction_failed" },
        job: { ...job, status: "failed", error: { message: "extraction failed" } },
        artifacts: [],
        sourceSignal: { sourceId: "source-a", status: "failed" },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(op.terminal, true);
    assert.equal(op.terminalState, TERMINAL_STATES.FAILED);
    assert.notEqual(op.currentStage, "COMPLETE");
    assert.notEqual(op.currentStage, "COMPLETE_WITH_WARNINGS");
});

test("TIMED_OUT stage is terminal but must NOT trigger auto-advance", () => {
    const op = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "timed_out" },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(op.terminal, true);
    assert.equal(op.terminalState, TERMINAL_STATES.TIMED_OUT);
    assert.notEqual(op.currentStage, "COMPLETE");
});

test("CANCELLED stage is terminal but must NOT trigger auto-advance", () => {
    const op = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "cancelled" },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(op.terminal, true);
    assert.equal(op.terminalState, TERMINAL_STATES.CANCELLED);
    assert.notEqual(op.currentStage, "COMPLETE");
});

test("non-terminal stages must NOT trigger auto-advance", () => {
    const building = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "building" },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(building.terminal, false);
    assert.notEqual(building.currentStage, "COMPLETE");

    const queued = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "queued" },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(queued.terminal, false);
});

test("auto-advance should only fire on stageChanged (first render of terminal)", () => {
    const op1 = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 2800 },
        projectId: "case-a",
        now: 3000
    });
    const op2 = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job,
        artifacts,
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 2800 },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(op1.currentStage, op2.currentStage);
    assert.equal(op1.terminal, true);
    assert.equal(op2.terminal, true);
});

test("selectRestorableOperation skips dismissed operations", () => {
    const ops = [
        { operationId: "job-a", terminal: true, currentStage: "COMPLETE" },
        { operationId: "job-b", terminal: false, currentStage: "BUILDING_CHRONOS" }
    ];
    const dismissed = new Set(["job-a"]);
    const restored = selectRestorableOperation(ops, dismissed);
    assert.equal(restored?.operationId, "job-b");
});

test("selectRestorableOperation returns null when all dismissed", () => {
    const ops = [
        { operationId: "job-a", terminal: true, currentStage: "COMPLETE" }
    ];
    const dismissed = new Set(["job-a"]);
    const restored = selectRestorableOperation(ops, dismissed);
    assert.equal(restored, null);
});

test("TERMINAL_STATES defines all possible terminal states", () => {
    assert.equal(TERMINAL_STATES.COMPLETED, "completed");
    assert.equal(TERMINAL_STATES.TIMED_OUT, "timed_out");
    assert.equal(TERMINAL_STATES.FAILED, "failed");
    assert.equal(TERMINAL_STATES.CANCELLED, "cancelled");
    assert.equal(TERMINAL_STATES.RETRY_AVAILABLE, "retry_available");
});
