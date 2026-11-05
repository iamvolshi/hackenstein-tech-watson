export const INGESTION_STAGES = Object.freeze([
    "RECEIVING_EVIDENCE",
    "STORING_SOURCE",
    "EXTRACTING_CONTENT",
    "CREATING_ARTIFACTS",
    "BUILDING_CHRONOS",
    "COMPLETE"
]);

export const STAGE_DISPLAY_NAMES = Object.freeze({
    RECEIVING_EVIDENCE: "Evidence Received",
    STORING_SOURCE: "Source Stored",
    EXTRACTING_CONTENT: "Content Extracted",
    CREATING_ARTIFACTS: "Canonical Artifacts",
    BUILDING_CHRONOS: "Temporal Analysis",
    COMPLETE: "Case Ready"
});

export const TERMINAL_STATES = Object.freeze({
    COMPLETED: "completed",
    TIMED_OUT: "timed_out",
    FAILED: "failed",
    CANCELLED: "cancelled",
    RETRY_AVAILABLE: "retry_available"
});

const TERMINAL_JOB_STATUSES = new Set(["complete", "failed"]);
const CHRONOS_FAILURE_COPY = Object.freeze({
    TRIGGER_FAILED: "Chronos could not start. Your evidence remains available.",
    JOB_CREATION_FAILED: "Chronos could not be queued. Your evidence remains available.",
    JOB_START_FAILED: "Chronos could not begin processing. Your evidence remains available.",
    PROVIDER_FAILED: "A Chronos analysis service did not complete. Your evidence remains available.",
    PROVIDER_TIMEOUT: "A Chronos analysis service stopped responding. Your evidence remains available.",
    INVALID_MODEL_RESPONSE: "Chronos received an unusable analysis result. Your evidence remains available.",
    SUMMARY_WRITE_FAILED: "Chronos could not finish its temporal summaries. Your evidence remains available.",
    TEMPORAL_WRITE_FAILED: "Chronos could not finish its temporal index. Your evidence remains available.",
    RELATIONSHIP_VALIDATION_FAILED: "Chronos stopped because the source relationship could not be verified.",
    SOURCE_NOT_READY: "Chronos is waiting for the source to become ready.",
    NO_CANONICAL_ARTIFACTS: "Chronos found no canonical evidence to process.",
    PARTIAL_CHRONOS_FAILURE: "Chronos completed only part of the temporal reconstruction.",
    LEASE_EXPIRED: "Chronos stopped responding before completion. Your evidence remains available.",
    UNKNOWN_INTERNAL_FAILURE: "Chronos encountered an internal failure. Your evidence remains available."
});

const CHRONOS_WARNING_COPY = Object.freeze({
    MISSING_TIMESTAMPS: "Some evidence did not contain a reliable timestamp.",
    AMBIGUOUS_ORDERING: "Some temporal ordering remains ambiguous.",
    PARTIAL_SUMMARY_COVERAGE: "Some temporal summary levels could not be populated.",
    UNSUPPORTED_TEMPORAL_RECORD: "Some records could not participate in the chronology.",
    DERIVED_SUMMARY_SKIPPED: "Some unchanged derived summaries were safely reused.",
    EXISTING_OUTPUTS_RECONCILED: "Existing persisted outputs were reconciled. The source was not reingested."
});

export function timestampToMs(value) {
    if (!value) return 0;
    if (typeof value.toMillis === "function") return value.toMillis();
    if (typeof value.seconds === "number") {
        return (value.seconds * 1000) + Math.floor((value.nanoseconds || 0) / 1e6);
    }
    if (value instanceof Date) return value.getTime();
    if (typeof value === "number") return value;
    return Date.parse(value) || 0;
}

function newest(records) {
    return [...records].sort((a, b) => {
        const aTime = timestampToMs(a.updatedAt || a.completedAt || a.createdAt);
        const bTime = timestampToMs(b.updatedAt || b.completedAt || b.createdAt);
        return bTime - aTime;
    })[0] || null;
}

function warningFrom(job, source) {
    const value = job?.warning || source?.warning || job?.warnings || source?.warnings;
    if (!value || (Array.isArray(value) && value.length === 0)) return null;
    if (Array.isArray(value)) return value.map(String).join("; ");
    if (typeof value === "object") return String(value.message || value.code || "Completed with warnings.");
    return String(value);
}

function publicError(job) {
    const error = job?.error;
    if (!error?.message && !error?.code) return null;
    return {
        code: String(error.code || "ingestion_failed"),
        message: String(error.message || "The ingestion worker could not process this source.")
    };
}

function countFor(records, sourceId) {
    return records.reduce((total, record) => total + (record?.sourceId === sourceId ? 1 : 0), 0);
}

function extensionFromName(name = "") {
    const clean = String(name || "").toLowerCase().split(/[?#]/)[0];
    const match = clean.match(/\.([a-z0-9]{1,8})$/);
    return match ? match[1] : "";
}

function classifyEvidenceCategory(record = {}, fallbackName = "") {
    const name = [
        record.fileName,
        record.name,
        record.title,
        record.path,
        record.sourceName,
        fallbackName
    ].filter(Boolean).join(" ").toLowerCase();
    const mime = String(record.mimeType || record.contentType || record.mediaType || "").toLowerCase();
    const declared = String(record.type || record.kind || record.category || "").toLowerCase();
    const ext = String(record.extension || extensionFromName(name)).toLowerCase();

    if (/image\//.test(mime) || ["image", "screenshot", "photo"].some((token) => declared.includes(token)) || ["png", "jpg", "jpeg", "gif", "webp", "bmp", "tif", "tiff", "svg", "heic"].includes(ext)) {
        return "images";
    }
    if (/audio\//.test(mime) || /video\//.test(mime) || ["audio", "video", "recording", "transcript_media"].some((token) => declared.includes(token)) || ["mp3", "wav", "m4a", "aac", "ogg", "mp4", "mov", "avi", "mkv", "webm"].includes(ext)) {
        return "media";
    }
    if (["zip", "rar", "7z", "tar", "gz", "tgz"].includes(ext) || declared.includes("archive") || mime.includes("zip") || mime.includes("compressed")) {
        return "archives";
    }
    if (["txt", "md", "json", "csv", "tsv", "log", "xml", "html", "htm", "rtf"].includes(ext) || ["conversation", "message", "text", "transcript", "email"].some((token) => declared.includes(token)) || /^text\//.test(mime) || mime.includes("json") || mime.includes("csv")) {
        return "text";
    }
    if (["pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "pages", "key", "numbers", "odt", "ods", "odp"].includes(ext) || ["document", "invoice", "spreadsheet", "presentation"].some((token) => declared.includes(token)) || mime.includes("pdf") || mime.includes("word") || mime.includes("excel") || mime.includes("powerpoint") || mime.includes("officedocument")) {
        return "docs";
    }
    return "other";
}

function emptyComposition() {
    return { evidenceTotal: 0, docs: 0, images: 0, text: 0, media: 0, archives: 0, other: 0 };
}

function totalsForArtifacts(records, sourceId) {
    return records.reduce((totals, artifact) => {
        if (artifact?.sourceId !== sourceId) return totals;
        totals.artifacts += 1;
        totals.evidenceTotal += 1;
        totals.messages += Number(artifact.messageCount || 0);
        totals.characters += Number(artifact.charCount || 0);
        if (artifact.type === "conversation") totals.conversations += 1;
        const category = classifyEvidenceCategory(artifact);
        totals[category] = Number(totals[category] || 0) + 1;
        return totals;
    }, { artifacts: 0, conversations: 0, messages: 0, characters: 0, ...emptyComposition() });
}

function completedBefore(stage) {
    const index = INGESTION_STAGES.indexOf(stage);
    if (index < 0) return [];
    return INGESTION_STAGES.slice(0, index);
}

function deriveStage({ job, source, sourceSignal, counts, upload }) {
    const jobStatus = String(job?.status || "").toLowerCase();
    const signalStatus = String(sourceSignal?.chronosStatus || sourceSignal?.status || "").toLowerCase();
    if (jobStatus === "failed") return "FAILED";
    if (signalStatus === "failed") return "CHRONOS_FAILED";
    if (signalStatus === "timed_out") return "CHRONOS_TIMED_OUT";
    if (signalStatus === "cancelled") return "CHRONOS_CANCELLED";
    if (signalStatus === "complete_with_warnings") return "COMPLETE_WITH_WARNINGS";
    if (signalStatus === "complete" || (signalStatus === "mapped" && jobStatus === "complete")) return "COMPLETE";
    if (source?.status === "text_extracted" || ["queued", "building", "building_chronos", "mapped"].includes(signalStatus)) {
        return "BUILDING_CHRONOS";
    }
    if (counts.artifacts > 0) return "CREATING_ARTIFACTS";
    if (jobStatus === "processing") return "EXTRACTING_CONTENT";
    if (job || source) return "STORING_SOURCE";
    if (upload) return "RECEIVING_EVIDENCE";
    return null;
}

export function deriveIngestionOperation({
    job = null,
    source = null,
    sourceSignal = null,
    artifacts = [],
    timelineEvents = [],
    upload = null,
    projectId = null,
    now = Date.now()
} = {}) {
    const sourceId = job?.sourceId || source?.id || sourceSignal?.sourceId || upload?.sourceId || null;
    const operationId = job?.id || upload?.jobId || (sourceId ? `source:${sourceId}` : null);
    if (!sourceId || !operationId) return null;

    const artifactTotals = totalsForArtifacts(artifacts, sourceId);
    const sourceFileName = source?.fileName || job?.fileInfo?.name || upload?.fileName || "";
    const sourceComposition = emptyComposition();
    if (artifactTotals.evidenceTotal === 0 && sourceFileName) {
        sourceComposition.evidenceTotal = 1;
        sourceComposition[classifyEvidenceCategory({ ...source, ...job?.fileInfo }, sourceFileName)] = 1;
    }
    const counts = {
        ...artifactTotals,
        evidenceTotal: artifactTotals.evidenceTotal || sourceComposition.evidenceTotal,
        docs: artifactTotals.docs || sourceComposition.docs,
        images: artifactTotals.images || sourceComposition.images,
        text: artifactTotals.text || sourceComposition.text,
        media: artifactTotals.media || sourceComposition.media,
        archives: artifactTotals.archives || sourceComposition.archives,
        other: artifactTotals.other || sourceComposition.other,
        timelineEvents: countFor(timelineEvents, sourceId),
        temporalBuckets: sourceSignal?.bucketId ? 1 : 0
    };
    const currentStage = deriveStage({ job, source, sourceSignal, counts, upload });
    if (!currentStage) return null;
    const jobStatus = String(job?.status || "").toLowerCase();

    const startedAt = timestampToMs(job?.createdAt || source?.uploadedAt || upload?.startedAt) || now;
    const updatedAt = timestampToMs(
        sourceSignal?.chronosUpdatedAt
        || sourceSignal?.chronosCompletedAt
        || sourceSignal?.chronosFailedAt
        || sourceSignal?.chronosTimedOutAt
        || sourceSignal?.completedAt
        || sourceSignal?.updatedAt
        || sourceSignal?.mappedAt
        || source?.updatedAt
        || job?.updatedAt
        || job?.createdAt
    ) || startedAt;
    const chronosErrorCategory = sourceSignal?.chronosErrorCategory || null;
    const isChronosFailure = ["CHRONOS_FAILED", "CHRONOS_TIMED_OUT", "CHRONOS_CANCELLED"].includes(currentStage);
    const error = currentStage === "FAILED"
        ? publicError(job)
        : isChronosFailure ? {
            code: chronosErrorCategory || (currentStage === "CHRONOS_TIMED_OUT" ? "LEASE_EXPIRED" : "UNKNOWN_INTERNAL_FAILURE"),
            message: CHRONOS_FAILURE_COPY[chronosErrorCategory] || CHRONOS_FAILURE_COPY.UNKNOWN_INTERNAL_FAILURE
        } : null;
    const warningCategories = Array.isArray(sourceSignal?.chronosWarningCategories)
        ? sourceSignal.chronosWarningCategories.filter((category) => CHRONOS_WARNING_COPY[category]).slice(0, 10)
        : [];
    const warning = warningCategories.map((category) => CHRONOS_WARNING_COPY[category]).join(" ")
        || warningFrom(job, source);
    const terminal = ["COMPLETE", "COMPLETE_WITH_WARNINGS", "FAILED", "CHRONOS_FAILED", "CHRONOS_TIMED_OUT", "CHRONOS_CANCELLED"].includes(currentStage);
    const terminalAt = timestampToMs(
        sourceSignal?.chronosCompletedAt
        || sourceSignal?.chronosFailedAt
        || sourceSignal?.chronosTimedOutAt
        || sourceSignal?.completedAt
        || job?.completedAt
    ) || (terminal ? updatedAt : 0);
    const evidenceReady = counts.artifacts > 0 && (jobStatus === "complete" || source?.status === "text_extracted");
    const completedStages = isChronosFailure
        ? INGESTION_STAGES.slice(0, INGESTION_STAGES.indexOf("BUILDING_CHRONOS"))
        : currentStage === "COMPLETE_WITH_WARNINGS" ? completedBefore("COMPLETE") : currentStage === "FAILED"
            ? completedBefore(deriveStage({ job: { ...job, status: "processing" }, source, sourceSignal: null, counts, upload }))
            : completedBefore(currentStage);

    const terminalState = (() => {
        if (currentStage === "COMPLETE" || currentStage === "COMPLETE_WITH_WARNINGS") return TERMINAL_STATES.COMPLETED;
        if (currentStage === "CHRONOS_TIMED_OUT") return TERMINAL_STATES.TIMED_OUT;
        if (currentStage === "FAILED") return TERMINAL_STATES.FAILED;
        if (currentStage === "CHRONOS_CANCELLED") return TERMINAL_STATES.CANCELLED;
        if (currentStage === "CHRONOS_FAILED" && sourceSignal?.chronosRetryable) return TERMINAL_STATES.RETRY_AVAILABLE;
        return null;
    })();

    const retryCount = Math.max(0, Number(sourceSignal?.chronosAttempt || 0) - 1);

    const statusCards = {
        evidence: { ready: counts.artifacts > 0 || jobStatus === "complete" || source?.status === "text_extracted", label: "Ready" },
        artifacts: { ready: counts.artifacts > 0, count: counts.artifacts, label: counts.artifacts > 0 ? counts.artifacts.toLocaleString() : "Not Available" },
        messages: { ready: counts.messages > 0, count: counts.messages, label: counts.messages > 0 ? counts.messages.toLocaleString() : "Not Available" },
        temporalEvents: { ready: counts.timelineEvents > 0, count: counts.timelineEvents, label: counts.timelineEvents > 0 ? counts.timelineEvents.toLocaleString() : "Not Available" },
        chronology: { ready: ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(currentStage), label: ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(currentStage) ? "Ready" : "Not Available" },
        search: { ready: evidenceReady, label: evidenceReady ? "Ready" : "Not Available" },
        investigation: { ready: ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(currentStage) && evidenceReady, label: ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(currentStage) && evidenceReady ? "Ready" : "Not Available" }
    };

    return {
        operationId,
        sourceId,
        caseId: source?.caseId || upload?.caseId || projectId || upload?.projectId,
        projectId: projectId || upload?.projectId,
        fileName: source?.fileName || job?.fileInfo?.name || upload?.fileName || "Evidence source",
        status: currentStage === "FAILED" ? "failed"
            : currentStage === "CHRONOS_FAILED" ? "evidence_ready_chronos_failed"
                : currentStage === "CHRONOS_TIMED_OUT" ? "evidence_ready_chronos_timed_out"
                    : currentStage === "CHRONOS_CANCELLED" ? "evidence_ready_chronos_cancelled"
                        : ["COMPLETE", "COMPLETE_WITH_WARNINGS"].includes(currentStage) ? (warning ? "complete_with_warnings" : "complete") : "active",
        currentStage,
        completedStages,
        startedAt,
        updatedAt,
        elapsedMs: Math.max(0, (terminalAt || now) - startedAt),
        counts,
        upload: upload && Number.isFinite(upload.bytesTransferred) && Number.isFinite(upload.totalBytes)
            ? {
                bytesTransferred: upload.bytesTransferred,
                totalBytes: upload.totalBytes,
                percentage: upload.totalBytes > 0
                    ? Math.min(100, Math.round((upload.bytesTransferred / upload.totalBytes) * 100))
                    : null
            }
            : null,
        warning,
        warningCategories,
        error,
        evidenceReady,
        chronosStatus: String(sourceSignal?.chronosStatus || sourceSignal?.status || "not_requested").toLowerCase(),
        chronosAttempt: Number(sourceSignal?.chronosAttempt || 0),
        chronosRetryable: sourceSignal?.chronosRetryable === true,
        terminal,
        terminalAt,
        terminalState,
        worker: {
            retryCount,
            currentOperation: deriveCurrentOperation(currentStage, counts)
        },
        statusCards
    };
}

function deriveCurrentOperation(stage, counts) {
    switch (stage) {
        case "RECEIVING_EVIDENCE":
            return "Transferring evidence to storage";
        case "STORING_SOURCE":
            return "Recording source and processing job";
        case "EXTRACTING_CONTENT":
            return "Recovering text and structure from source";
        case "CREATING_ARTIFACTS":
            return counts.artifacts > 0 ? `Building canonical artifacts (${counts.artifacts} created)` : "Building canonical artifacts";
        case "BUILDING_CHRONOS":
            return "Building temporal relationships";
        case "COMPLETE":
            return "Case ready";
        case "COMPLETE_WITH_WARNINGS":
            return "Case ready with warnings";
        case "CHRONOS_FAILED":
            return "Chronology generation failed";
        case "CHRONOS_TIMED_OUT":
            return "Chronology generation timed out";
        case "CHRONOS_CANCELLED":
            return "Chronology generation cancelled";
        case "FAILED":
            return "Ingestion failed";
        default:
            return "Processing";
    }
}

export function deriveIngestionOperations(payload = {}, localUploads = []) {
    const jobs = payload.jobs || [];
    const sources = payload.sources || [];
    const sourceSignals = payload.sourceSignals || [];
    const artifacts = payload.artifacts || [];
    const timelineEvents = payload.timelineEvents || [];
    const projectId = payload.projectId || null;
    const sourceIds = new Set([
        ...jobs.map((job) => job.sourceId),
        ...sources.map((source) => source.id),
        ...sourceSignals.map((signal) => signal.sourceId || signal.id),
        ...localUploads.map((upload) => upload.sourceId)
    ].filter(Boolean));

    const operations = [];
    for (const sourceId of sourceIds) {
        const job = newest(jobs.filter((record) => record.sourceId === sourceId));
        const source = newest(sources.filter((record) => record.id === sourceId));
        const sourceSignal = newest(sourceSignals.filter((record) => (record.sourceId || record.id) === sourceId));
        const upload = newest(localUploads.filter((record) => record.sourceId === sourceId));
        const operation = deriveIngestionOperation({
            job,
            source,
            sourceSignal,
            artifacts,
            timelineEvents,
            upload,
            projectId
        });
        if (operation) operations.push(operation);
    }
    return operations.sort((a, b) => b.updatedAt - a.updatedAt);
}

export function selectRestorableOperation(operations, dismissed = new Set()) {
    const available = operations.filter((operation) => !dismissed.has(operation.operationId));
    return available.find((operation) => !operation.terminal)
        || available.find((operation) => operation.terminal && operation.terminalAt > 0)
        || null;
}

export function isAuthoritativeTerminalJob(job) {
    return TERMINAL_JOB_STATUSES.has(String(job?.status || "").toLowerCase());
}
