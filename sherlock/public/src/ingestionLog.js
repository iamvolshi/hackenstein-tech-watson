const MAX_ENTRIES = 10;

function entry(key, label, detail, tone = "cyan") {
    return { key, label, detail, tone };
}

export function buildIngestionLog(operation) {
    if (!operation) return [];
    const entries = [
        entry("received", "Evidence received", `${operation.fileName} transferred to protected storage.`, "gold")
    ];
    const completed = new Set(operation.completedStages);

    if (completed.has("STORING_SOURCE") || operation.currentStage === "STORING_SOURCE") {
        entries.push(entry("stored", "Source stored securely", "Storage transfer committed and processing job recorded for this case."));
    }
    if (completed.has("EXTRACTING_CONTENT") || operation.currentStage === "EXTRACTING_CONTENT") {
        entries.push(entry("extracting", "Content extraction in progress", "The ingestion worker is recovering inspectable text and structure from your evidence."));
    }
    if (operation.counts.artifacts > 0) {
        entries.push(entry("artifacts", `${operation.counts.artifacts.toLocaleString()} canonical artifacts created`, "Source-scoped evidence records are available for inspection.", "emerald"));
    }
    if (operation.counts.timelineEvents > 0) {
        entries.push(entry("events", `${operation.counts.timelineEvents.toLocaleString()} temporal events identified`, "Time-based relationships have been extracted from your evidence.", "emerald"));
    }
    if (completed.has("BUILDING_CHRONOS") || operation.currentStage === "BUILDING_CHRONOS") {
        const batchInfo = operation.worker?.totalBatches
            ? `Processing batch ${operation.worker.currentBatch || 0} of ${operation.worker.totalBatches}.`
            : "Source-scoped temporal mapping is active.";
        entries.push(entry("chronos", "Chronology generation started", batchInfo));
    }
    if (operation.status === "complete_with_warnings") {
        entries.push(entry("warning", "Chronology completed with warnings", operation.warning || "Some temporal summaries may be incomplete. Your evidence is available.", "amber"));
    } else if (operation.currentStage === "COMPLETE") {
        entries.push(entry("complete", "Investigation ready", "All evidence has been indexed and Chronograph is ready for investigation.", "emerald"));
    } else if (operation.currentStage === "CHRONOS_TIMED_OUT") {
        entries.push(entry("chronos-timeout", "Chronology generation timed out", operation.error?.message || "Your evidence remains fully searchable. You may retry chronology generation.", "rose"));
    } else if (operation.currentStage === "CHRONOS_FAILED") {
        entries.push(entry("chronos-failed", "Chronology generation failed", operation.error?.message || "Your evidence remains fully searchable. You may retry chronology generation.", "rose"));
    } else if (operation.currentStage === "CHRONOS_CANCELLED") {
        entries.push(entry("chronos-cancelled", "Chronology generation cancelled", "Your evidence remains fully searchable. You may retry chronology generation.", "rose"));
    } else if (operation.currentStage === "FAILED") {
        entries.push(entry("failed", "Ingestion failed", operation.error?.message || "The source could not be processed. Please try again.", "rose"));
    }
    return entries.slice(-MAX_ENTRIES);
}

export function containsSensitiveLogContent(entries = []) {
    const text = entries.map(({ label, detail }) => `${label} ${detail}`).join(" ");
    return /users\/[^ ]+\/projects\/|firestore|stack trace|bearer |api[_ -]?key|token=/i.test(text);
}
