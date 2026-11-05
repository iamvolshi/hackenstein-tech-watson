import test from "node:test";
import assert from "node:assert/strict";
import {
    INVENTORY_TERMINAL_STATUSES,
    canonicalInventoryMetrics,
    buildInventoryCopy,
    recoveryJobPresentation,
    exportJobPresentation,
    recoveryTicketActions,
    normalizeInventoryPresentationState
} from "../src/artifactInventoryModel.js";

test("canonicalInventoryMetrics returns zero values for null summary", () => {
    const result = canonicalInventoryMetrics(null);
    assert.equal(result.available, false);
    assert.equal(result.total, 0);
    assert.equal(result.categoryTotal, 0);
    assert.equal(result.consistent, true);
    assert.deepEqual(result.byType, {});
    assert.equal(result.truncated, false);
});

test("canonicalInventoryMetrics computes totals from byType", () => {
    const summary = {
        total: 100,
        byType: {
            document: 40,
            handoff: 20,
            architecture_note: 10,
            milestone_report: 5,
            plan: 5,
            application: 5,
            prompt: 5,
            decision: 5,
            code_or_configuration: 3,
            unclassified: 2
        },
        exactDuplicates: 10,
        revisionGroups: 5,
        truncated: false
    };
    const result = canonicalInventoryMetrics(summary);
    assert.equal(result.available, true);
    assert.equal(result.total, 100);
    assert.equal(result.categoryTotal, 100);
    assert.equal(result.consistent, true);
    assert.equal(result.truncated, false);
});

test("canonicalInventoryMetrics detects inconsistency", () => {
    const summary = {
        total: 100,
        byType: {
            document: 40,
            handoff: 20
        },
        truncated: false
    };
    const result = canonicalInventoryMetrics(summary);
    assert.equal(result.consistent, false);
    assert.equal(result.categoryTotal, 60);
});

test("canonicalInventoryMetrics exposes truncated flag", () => {
    const summary = {
        total: 2000,
        byType: {
            document: 1000,
            handoff: 500,
            architecture_note: 250,
            milestone_report: 100,
            plan: 50,
            application: 30,
            prompt: 20,
            decision: 20,
            code_or_configuration: 20,
            unclassified: 10
        },
        exactDuplicates: 100,
        revisionGroups: 50,
        truncated: true
    };
    const result = canonicalInventoryMetrics(summary);
    assert.equal(result.truncated, true);
    assert.equal(result.total, 2000);
});

test("recoveryJobPresentation returns null for null job", () => {
    const result = recoveryJobPresentation(null);
    assert.equal(result, null);
});

test("recoveryJobPresentation computes job status", () => {
    const now = Date.now();
    const job = {
        status: "running",
        stage: "examining_archive",
        processedCount: 500,
        totalRecords: 1000,
        currentBatch: 2,
        totalBatches: 10,
        skippedCount: 50,
        warningCount: 5,
        heartbeatAt: { toMillis: () => now - 500 },
        updatedAt: { toMillis: () => now - 1000 }
    };
    const result = recoveryJobPresentation(job);
    assert.equal(result.status, "running");
    assert.equal(result.recordsExamined, 500);
    assert.equal(result.totalRecords, 1000);
    assert.equal(result.currentBatch, 2);
    assert.equal(result.totalBatches, 10);
    assert.equal(result.skippedRecords, 50);
    assert.equal(result.warnings, 5);
    assert.equal(result.stale, false);
    assert.equal(result.active, true);
});

test("exportJobPresentation returns null for null job", () => {
    const result = exportJobPresentation(null);
    assert.equal(result, null);
});

test("exportJobPresentation computes export status", () => {
    const job = {
        status: "running",
        stage: "reconstructing_documents",
        exportTargetItems: 500,
        processedCount: 250,
        currentBatch: 5,
        exportTargetBatches: 10,
        batchSize: 50,
        packagedCount: 200,
        warningCount: 10,
        warningCounts: { POSSIBLE_DUPLICATE: 5, FRAGMENT_RECONSTRUCTED: 3, LOW_CONFIDENCE: 2 }
    };
    const result = exportJobPresentation(job);
    assert.equal(result.lifecycle, "reconstructing");
    assert.equal(result.processedArtifacts, 250);
    assert.equal(result.totalArtifacts, 500);
    assert.equal(result.currentBatch, 5);
    assert.equal(result.totalBatches, 10);
    assert.equal(result.batchSize, 50);
    assert.equal(result.packagedDocuments, 200);
    assert.equal(result.warnings, 10);
    assert.equal(result.duplicateCount, 5);
    assert.equal(result.fragmentCount, 3);
    assert.equal(result.lowConfidenceCount, 2);
});

test("recoveryTicketActions returns null for null entitlement", () => {
    const result = recoveryTicketActions(null, null);
    assert.equal(result.remainingArtifacts, 0);
    assert.equal(result.availableCapacity, 0);
    assert.equal(result.availableTickets, 0);
    assert.equal(result.showBuy, false);
    assert.equal(result.showStart, false);
    assert.equal(result.showDownload, false);
});

test("recoveryTicketActions computes ticket availability", () => {
    const entitlement = {
        remainingArtifacts: 1000,
        availableCapacity: 100,
        deliveredCount: 100
    };
    const exportView = { lifecycle: "ready", downloadable: true };
    const result = recoveryTicketActions(entitlement, exportView);
    assert.equal(result.remainingArtifacts, 1000);
    assert.equal(result.availableCapacity, 100);
    assert.equal(result.availableTickets, 0);
    assert.equal(result.nextExportCapacity, 500);
    assert.equal(result.showBuy, true);
    assert.equal(result.showStart, false);
    assert.equal(result.showDownload, true);
});

test("normalizeInventoryPresentationState normalizes values", () => {
    const input = {
        filters: {
            category: "document",
            projectLabel: "Test Project",
            origin: "user_created",
            duplicate: "exact",
            revision: "grouped",
            confidence: "high",
            unclassified: true,
            search: "test search",
            sort: "newest"
        },
        pageIndex: 5,
        selectedId: "recovery_abcdef1234567890abcdef12",
        previewOpen: true
    };
    const result = normalizeInventoryPresentationState(input);
    assert.equal(result.filters.category, "document");
    assert.equal(result.filters.projectLabel, "Test Project");
    assert.equal(result.filters.origin, "user_created");
    assert.equal(result.filters.duplicate, "exact");
    assert.equal(result.filters.revision, "grouped");
    assert.equal(result.filters.confidence, "high");
    assert.equal(result.filters.unclassified, true);
    assert.equal(result.filters.search, "test search");
    assert.equal(result.filters.sort, "newest");
    assert.equal(result.pageIndex, 5);
    assert.equal(result.selectedId, "recovery_abcdef1234567890abcdef12");
    assert.equal(result.previewOpen, true);
});

test("normalizeInventoryPresentationState handles invalid input", () => {
    const input = {
        filters: {
            category: "document",
            projectLabel: "x".repeat(200),
            origin: "user_created",
            duplicate: "invalid",
            revision: "invalid",
            confidence: "invalid",
            unclassified: "yes",
            search: "x".repeat(300),
            sort: "invalid"
        },
        pageIndex: -5,
        selectedId: "invalid",
        previewOpen: "yes"
    };
    const result = normalizeInventoryPresentationState(input);
    assert.equal(result.filters.category, "document");
    assert.equal(result.filters.projectLabel, "x".repeat(120));
    assert.equal(result.filters.origin, "user_created");
    assert.equal(result.filters.duplicate, "invalid");
    assert.equal(result.filters.revision, "invalid");
    assert.equal(result.filters.confidence, "invalid");
    assert.equal(result.filters.unclassified, false);
    assert.equal(result.filters.search, "x".repeat(200));
    assert.equal(result.filters.sort, "invalid");
    assert.equal(result.pageIndex, 0);
    assert.equal(result.selectedId, null);
    assert.equal(result.previewOpen, false);
});

test("INVENTORY_TERMINAL_STATUSES contains expected statuses", () => {
    const expected = ["complete", "complete_with_warnings", "failed", "timed_out", "cancelled"];
    for (const status of expected) {
        assert.ok(INVENTORY_TERMINAL_STATUSES.has(status), `Expected ${status} to be terminal`);
    }
});

test("export job with mismatched totals generates diagnostics", () => {
    const job = {
        status: "complete",
        stage: "complete",
        exportTargetItems: 100,
        processedCount: 150,
        currentBatch: 10,
        exportTargetBatches: 5,
        batchSize: 50,
        packagedCount: 100,
        downloadPath: "/path/to/archive.zip",
        downloadToken: "token123",
        expiresAt: { toMillis: () => Date.now() + 86400000 }
    };
    const result = exportJobPresentation(job);
    assert.ok(result.diagnostics.length > 0);
    assert.ok(result.diagnostics.some((d) => d.includes("processedArtifacts exceeds totalArtifacts")));
});

test("export job without download in ready state generates diagnostic", () => {
    const job = {
        status: "complete",
        stage: "complete",
        exportTargetItems: 100,
        processedCount: 100,
        currentBatch: 2,
        exportTargetBatches: 2,
        batchSize: 50,
        packagedCount: 100
    };
    const result = exportJobPresentation(job);
    assert.ok(result.diagnostics.some((d) => d.includes("terminal export has no downloadable archive")));
});

test("truncated inventory qualifies the headline", () => {
    const copy = buildInventoryCopy({ total: 2000, truncated: true }, true);
    assert.equal(copy.headline, "SHERLOCK recovered at least 2,000 pieces of work from your archive.");
    assert.ok(copy.subtitle.includes("may not reflect the complete archive"));
    assert.ok(copy.warning.includes("first 2,000"));
    assert.ok(copy.warning.includes("additional items"));
});

test("complete inventory keeps the authoritative headline", () => {
    const copy = buildInventoryCopy({ total: 1961, truncated: false }, true);
    assert.equal(copy.headline, "SHERLOCK recovered 1,961 pieces of work from your archive.");
    assert.equal(copy.subtitle, "Recovered work products linked to their supporting evidence.");
    assert.equal(copy.warning, "");
});

test("no summary returns fallback copy", () => {
    const copy = buildInventoryCopy(null, false);
    assert.equal(copy.headline, "Recovered Artifacts");
    assert.equal(copy.subtitle, "Recovered work products linked to their supporting evidence.");
    assert.equal(copy.warning, "");
});
