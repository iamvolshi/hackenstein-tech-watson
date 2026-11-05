import test from "node:test";
import assert from "node:assert/strict";
import {
    deriveIngestionOperation,
    deriveIngestionOperations,
    selectRestorableOperation,
    STAGE_DISPLAY_NAMES,
    TERMINAL_STATES
} from "../src/ingestionProgress.js";
import { buildIngestionLog, containsSensitiveLogContent } from "../src/ingestionLog.js";

const source = { id: "source-a", fileName: "evidence.txt", caseId: "case-a", uploadedAt: 1000 };
const job = { id: "job-a", sourceId: "source-a", status: "processing", createdAt: 1000, updatedAt: 2000 };

test("stages advance only when their authoritative records exist", () => {
    const extracting = deriveIngestionOperation({ source, job, projectId: "case-a", now: 3000 });
    assert.equal(extracting.currentStage, "EXTRACTING_CONTENT");
    assert.equal(extracting.completedStages.includes("CREATING_ARTIFACTS"), false);

    const artifact = { id: "artifact-a", sourceId: "source-a", type: "conversation", messageCount: 4 };
    const creating = deriveIngestionOperation({ source, job, artifacts: [artifact], projectId: "case-a", now: 3000 });
    assert.equal(creating.currentStage, "CREATING_ARTIFACTS");

    const building = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        artifacts: [artifact],
        sourceSignal: { sourceId: "source-a", status: "building_chronos" },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(building.currentStage, "BUILDING_CHRONOS");
    assert.equal(building.terminal, false);
});

test("Chronos source completion is required for terminal success", () => {
    const operation = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete", completedAt: 2500 },
        artifacts: [{ sourceId: "source-a", messageCount: 2 }],
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 2800 },
        projectId: "case-a",
        now: 3000
    });
    assert.equal(operation.currentStage, "COMPLETE");
    assert.equal(operation.terminal, true);
    assert.equal(operation.counts.artifacts, 1);
});

test("historical scanResults cannot influence new ingestion progress", () => {
    const operation = deriveIngestionOperations({
        projectId: "case-a",
        jobs: [job],
        sources: [source],
        artifacts: [],
        timelineEvents: [],
        scanResults: Array.from({ length: 500 }, (_, id) => ({ id }))
    })[0];
    assert.equal(operation.currentStage, "EXTRACTING_CONTENT");
    assert.equal(operation.counts.artifacts, 0);
});

test("refresh restores active, complete, and failed operations from records", () => {
    const active = deriveIngestionOperations({ projectId: "case-a", jobs: [job], sources: [source] })[0];
    assert.equal(selectRestorableOperation([active]).operationId, "job-a");

    const failed = deriveIngestionOperations({
        projectId: "case-a",
        jobs: [{ ...job, status: "failed", error: { code: "bad_archive", message: "Archive invalid" } }],
        sources: [source]
    })[0];
    assert.equal(failed.currentStage, "FAILED");
    assert.equal(failed.error.code, "bad_archive");
});

test("simultaneous sources remain isolated", () => {
    const operations = deriveIngestionOperations({
        projectId: "case-a",
        jobs: [
            job,
            { id: "job-b", sourceId: "source-b", status: "complete", createdAt: 1100, updatedAt: 2500 }
        ],
        sources: [
            source,
            { id: "source-b", fileName: "other.txt", caseId: "case-a", status: "text_extracted", uploadedAt: 1100 }
        ],
        sourceSignals: [{ id: "source-b", sourceId: "source-b", status: "complete", completedAt: 2600 }],
        artifacts: [
            { id: "a", sourceId: "source-a" },
            { id: "b", sourceId: "source-b" },
            { id: "c", sourceId: "source-b" }
        ]
    });
    assert.equal(operations.find((item) => item.sourceId === "source-a").counts.artifacts, 1);
    assert.equal(operations.find((item) => item.sourceId === "source-b").counts.artifacts, 2);
    assert.equal(operations.find((item) => item.sourceId === "source-b").currentStage, "COMPLETE");
});

test("warning is terminal without being rendered as failure", () => {
    const operation = deriveIngestionOperation({
        source,
        job: { ...job, status: "complete", warning: "One attachment was skipped." },
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 3000 },
        projectId: "case-a"
    });
    assert.equal(operation.status, "complete_with_warnings");
    assert.equal(operation.error, null);
});

test("operation log is bounded and excludes implementation details", () => {
    const operation = deriveIngestionOperation({
        source,
        job: { ...job, status: "complete" },
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 3000 },
        artifacts: [{ sourceId: "source-a", messageCount: 10 }],
        timelineEvents: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    const entries = buildIngestionLog(operation);
    assert.ok(entries.length <= 10);
    assert.equal(containsSensitiveLogContent(entries), false);
});

test("Chronos failure preserves evidence-ready state and exposes bounded retry metadata", () => {
    const operation = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "failed",
            chronosAttempt: 1,
            chronosRetryable: true,
            chronosErrorCategory: "SUMMARY_WRITE_FAILED",
            chronosFailedAt: 3000
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a",
        now: 4000
    });
    assert.equal(operation.currentStage, "CHRONOS_FAILED");
    assert.equal(operation.evidenceReady, true);
    assert.equal(operation.chronosRetryable, true);
    assert.match(operation.error.message, /evidence remains available/i);
});

test("authoritative timeout restores without frontend elapsed-time inference", () => {
    const building = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: { sourceId: "source-a", chronosStatus: "building", chronosAttempt: 1 },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a",
        now: 999_999_999
    });
    assert.equal(building.currentStage, "BUILDING_CHRONOS");

    const timedOut = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "timed_out",
            chronosRetryable: true,
            chronosErrorCategory: "LEASE_EXPIRED",
            chronosTimedOutAt: 4000
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(timedOut.currentStage, "CHRONOS_TIMED_OUT");
    assert.equal(timedOut.terminal, true);
});

test("Chronos warning categories restore a successful warning terminal", () => {
    const operation = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "complete_with_warnings",
            chronosWarningCategories: ["MISSING_TIMESTAMPS"],
            chronosCompletedAt: 4000
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(operation.currentStage, "COMPLETE_WITH_WARNINGS");
    assert.equal(operation.status, "complete_with_warnings");
    assert.match(operation.warning, /reliable timestamp/i);
});

test("STAGE_DISPLAY_NAMES provides user-friendly stage names", () => {
    assert.equal(STAGE_DISPLAY_NAMES.RECEIVING_EVIDENCE, "Evidence Received");
    assert.equal(STAGE_DISPLAY_NAMES.STORING_SOURCE, "Source Stored");
    assert.equal(STAGE_DISPLAY_NAMES.EXTRACTING_CONTENT, "Content Extracted");
    assert.equal(STAGE_DISPLAY_NAMES.CREATING_ARTIFACTS, "Canonical Artifacts");
    assert.equal(STAGE_DISPLAY_NAMES.BUILDING_CHRONOS, "Temporal Analysis");
    assert.equal(STAGE_DISPLAY_NAMES.COMPLETE, "Case Ready");
});

test("TERMINAL_STATES defines all possible terminal states", () => {
    assert.equal(TERMINAL_STATES.COMPLETED, "completed");
    assert.equal(TERMINAL_STATES.TIMED_OUT, "timed_out");
    assert.equal(TERMINAL_STATES.FAILED, "failed");
    assert.equal(TERMINAL_STATES.CANCELLED, "cancelled");
    assert.equal(TERMINAL_STATES.RETRY_AVAILABLE, "retry_available");
});

test("worker telemetry fields are included in operation", () => {
    const operation = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "building",
            chronosAttempt: 3
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(operation.worker.retryCount, 2);
    assert.ok(operation.worker.currentOperation);
});

test("status cards are included in operation", () => {
    const operation = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 3000 },
        artifacts: [{ sourceId: "source-a", messageCount: 100 }],
        timelineEvents: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.ok(operation.statusCards);
    assert.equal(operation.statusCards.evidence.ready, true);
    assert.equal(operation.statusCards.artifacts.ready, true);
    assert.equal(operation.statusCards.artifacts.count, 1);
    assert.equal(operation.statusCards.messages.ready, true);
    assert.equal(operation.statusCards.messages.count, 100);
    assert.equal(operation.statusCards.temporalEvents.ready, true);
    assert.equal(operation.statusCards.temporalEvents.count, 1);
    assert.equal(operation.statusCards.chronology.ready, true);
    assert.equal(operation.statusCards.search.ready, true);
    assert.equal(operation.statusCards.investigation.ready, true);
});

test("terminal state is correctly determined for each terminal stage", () => {
    const completed = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 3000 },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(completed.terminalState, TERMINAL_STATES.COMPLETED);

    const timedOut = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "timed_out",
            chronosRetryable: true,
            chronosTimedOutAt: 3000
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(timedOut.terminalState, TERMINAL_STATES.TIMED_OUT);

    const failed = deriveIngestionOperation({
        source,
        job: { ...job, status: "failed", error: { code: "test", message: "Test failure" } },
        projectId: "case-a"
    });
    assert.equal(failed.terminalState, TERMINAL_STATES.FAILED);

    const cancelled = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "cancelled",
            chronosCancelledAt: 3000
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(cancelled.terminalState, TERMINAL_STATES.CANCELLED);

    const retryAvailable = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: {
            sourceId: "source-a",
            chronosStatus: "failed",
            chronosRetryable: true,
            chronosFailedAt: 3000
        },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.equal(retryAvailable.terminalState, TERMINAL_STATES.RETRY_AVAILABLE);
});

test("worker current operation description is derived from stage", () => {
    const extracting = deriveIngestionOperation({
        source,
        job: { ...job, status: "processing" },
        projectId: "case-a"
    });
    assert.match(extracting.worker.currentOperation, /recovering/i);

    const complete = deriveIngestionOperation({
        source: { ...source, status: "text_extracted" },
        job: { ...job, status: "complete" },
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 3000 },
        artifacts: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    assert.match(complete.worker.currentOperation, /ready/i);
});

test("buildIngestionLog provides descriptive entries", () => {
    const operation = deriveIngestionOperation({
        source,
        job: { ...job, status: "complete" },
        sourceSignal: { sourceId: "source-a", status: "complete", completedAt: 3000 },
        artifacts: [{ sourceId: "source-a", messageCount: 50 }],
        timelineEvents: [{ sourceId: "source-a" }],
        projectId: "case-a"
    });
    const entries = buildIngestionLog(operation);
    assert.ok(entries.length >= 4);
    const artifactEntry = entries.find((e) => e.key === "artifacts");
    assert.ok(artifactEntry);
    assert.match(artifactEntry.label, /canonical artifacts created/i);
    assert.match(artifactEntry.detail, /evidence records/i);
    const eventEntry = entries.find((e) => e.key === "events");
    assert.ok(eventEntry);
    assert.match(eventEntry.label, /temporal events identified/i);
});

/* ─── Stale/stuck temporal analysis tests ─── */

test("stuck at BUILDING_CHRONOS when chronosStatus never reaches complete", () => {
    const operation = deriveIngestionOperation({
        source: { id: "source-a", fileName: "test.txt", caseId: "case-a", status: "text_extracted", uploadedAt: 1000 },
        job: { id: "job-a", sourceId: "source-a", status: "processing", createdAt: 1000, updatedAt: 10000 },
        sourceSignal: { sourceId: "source-a", chronosStatus: "building_chronos", chronosAttempt: 1 },
        artifacts: [{ sourceId: "source-a", type: "conversation", messageCount: 902 }],
        timelineEvents: Array.from({ length: 120 }, (_, i) => ({ id: `e${i}`, sourceId: "source-a" })),
        projectId: "case-a",
        now: 300000
    });
    assert.equal(operation.currentStage, "BUILDING_CHRONOS");
    assert.equal(operation.terminal, false);
    assert.equal(operation.counts.artifacts, 1);
    assert.equal(operation.counts.timelineEvents, 120);
    assert.equal(operation.counts.messages, 902);
    assert.equal(operation.chronosStatus, "building_chronos");
});

test("stuck at BUILDING_CHRONOS when chronosStatus is mapped but job is not complete", () => {
    const operation = deriveIngestionOperation({
        source: { id: "source-a", fileName: "test.txt", caseId: "case-a", status: "text_extracted", uploadedAt: 1000 },
        job: { id: "job-a", sourceId: "source-a", status: "processing", createdAt: 1000, updatedAt: 10000 },
        sourceSignal: { sourceId: "source-a", chronosStatus: "mapped", chronosAttempt: 1 },
        artifacts: [{ sourceId: "source-a", messageCount: 50 }],
        timelineEvents: [{ id: "e1", sourceId: "source-a" }],
        projectId: "case-a",
        now: 300000
    });
    assert.equal(operation.currentStage, "BUILDING_CHRONOS");
    assert.equal(operation.terminal, false);
});

test("mapped + job complete reaches COMPLETE", () => {
    const operation = deriveIngestionOperation({
        source: { id: "source-a", fileName: "test.txt", caseId: "case-a", status: "text_extracted", uploadedAt: 1000 },
        job: { id: "job-a", sourceId: "source-a", status: "complete", completedAt: 15000, createdAt: 1000, updatedAt: 15000 },
        sourceSignal: { sourceId: "source-a", chronosStatus: "mapped", chronosAttempt: 1 },
        artifacts: [{ sourceId: "source-a", messageCount: 50 }],
        timelineEvents: [{ id: "e1", sourceId: "source-a" }],
        projectId: "case-a",
        now: 300000
    });
    assert.equal(operation.currentStage, "COMPLETE");
    assert.equal(operation.terminal, true);
});

test("stuck operation has status cards showing evidence ready but chronology not ready", () => {
    const operation = deriveIngestionOperation({
        source: { id: "source-a", fileName: "test.txt", caseId: "case-a", status: "text_extracted", uploadedAt: 1000 },
        job: { id: "job-a", sourceId: "source-a", status: "processing", createdAt: 1000, updatedAt: 10000 },
        sourceSignal: { sourceId: "source-a", chronosStatus: "building_chronos", chronosAttempt: 1 },
        artifacts: [{ sourceId: "source-a", type: "conversation", messageCount: 100 }],
        timelineEvents: Array.from({ length: 50 }, (_, i) => ({ id: `e${i}`, sourceId: "source-a" })),
        projectId: "case-a",
        now: 300000
    });
    assert.equal(operation.statusCards.artifacts.ready, true);
    assert.equal(operation.statusCards.artifacts.count, 1);
    assert.equal(operation.statusCards.temporalEvents.ready, true);
    assert.equal(operation.statusCards.temporalEvents.count, 50);
    assert.equal(operation.statusCards.chronology.ready, false);
    assert.equal(operation.statusCards.search.ready, true);
    assert.equal(operation.statusCards.investigation.ready, false);
});

test("chronosStatus stuck at building for extended duration remains non-terminal", () => {
    const operation = deriveIngestionOperation({
        source: { id: "source-a", fileName: "data.zip", caseId: "case-a", status: "text_extracted", uploadedAt: 1000 },
        job: { id: "job-a", sourceId: "source-a", status: "processing", createdAt: 1000, updatedAt: 6000 },
        sourceSignal: { sourceId: "source-a", chronosStatus: "building", chronosAttempt: 1, chronosUpdatedAt: 6000 },
        artifacts: [{ sourceId: "source-a", messageCount: 200 }],
        timelineEvents: [{ id: "e1", sourceId: "source-a" }, { id: "e2", sourceId: "source-a" }],
        projectId: "case-a",
        now: 999999999
    });
    assert.equal(operation.currentStage, "BUILDING_CHRONOS");
    assert.equal(operation.terminal, false);
    assert.equal(operation.chronosStatus, "building");
});

test("chronosStatus complete_with_warnings is recognized as terminal", () => {
    const operation = deriveIngestionOperation({
        source: { id: "source-a", fileName: "data.zip", caseId: "case-a", status: "text_extracted", uploadedAt: 1000 },
        job: { id: "job-a", sourceId: "source-a", status: "complete", completedAt: 15000, createdAt: 1000, updatedAt: 15000 },
        sourceSignal: { sourceId: "source-a", chronosStatus: "complete_with_warnings", chronosWarningCategories: ["MISSING_TIMESTAMPS"], chronosCompletedAt: 15000 },
        artifacts: [{ sourceId: "source-a" }],
        timelineEvents: [{ id: "e1", sourceId: "source-a" }],
        projectId: "case-a",
        now: 300000
    });
    assert.equal(operation.currentStage, "COMPLETE_WITH_WARNINGS");
    assert.equal(operation.terminal, true);
    assert.equal(operation.terminalState, TERMINAL_STATES.COMPLETED);
});
