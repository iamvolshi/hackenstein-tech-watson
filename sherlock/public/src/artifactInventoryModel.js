export const INVENTORY_TERMINAL_STATUSES = new Set(["complete", "complete_with_warnings", "failed", "timed_out", "cancelled"]);

export function canonicalInventoryMetrics(summary = null) {
  if (!summary) return { available: false, total: 0, categoryTotal: 0, consistent: true, byType: {}, truncated: false };
  const byType = summary.byType && typeof summary.byType === "object" ? summary.byType : {};
  const categoryTotal = Object.values(byType).reduce((sum, value) => sum + Math.max(0, Number(value || 0)), 0);
  const total = Math.max(0, Number(summary.total || 0));
  return { available: true, total, categoryTotal, consistent: total === categoryTotal, byType, truncated: summary.truncated === true };
}

export function recoveryJobPresentation(job = null) {
  if (!job) return null;
  const status = String(job.status || "unknown");
  const updatedMillis = job.updatedAt?.toMillis?.() ?? (job.updatedAt?.seconds ? job.updatedAt.seconds * 1000 : Date.parse(job.updatedAt || 0));
  const heartbeatMillis = job.heartbeatAt?.toMillis?.() ?? (job.heartbeatAt?.seconds ? job.heartbeatAt.seconds * 1000 : Date.parse(job.heartbeatAt || 0));
  const ageMs = Math.max(0, Date.now() - (heartbeatMillis || updatedMillis || Date.now()));
  const stale = status === "running" && ageMs > 4 * 60 * 1000;
  const label = stale ? "Recovery may be stalled" : status === "queued" ? "Recovery continuing" : {
    preparing_recovery: "Preparing recovery",
    examining_archive: "Examining archive records",
    waiting_for_next_batch: "Next batch queued",
    recovery_complete: status === "complete_with_warnings" ? "Recovery complete with warnings" : "Recovery complete",
    failed: "Recovery failed",
    timed_out: "Recovery timed out",
    cancelled: "Recovery cancelled"
  }[job.stage] || status.replaceAll("_", " ");
  return {
    status,
    label,
    recordsExamined: Math.max(0, Number(job.processedCount || 0)),
    totalRecords: Math.max(0, Number(job.totalRecords || 0)),
    currentBatch: Math.max(0, Number(job.currentBatch || 0)),
    totalBatches: Math.max(0, Number(job.totalBatches || 0)),
    skippedRecords: Math.max(0, Number(job.skippedCount || 0)),
    warnings: Math.max(0, Number(job.warningCount || 0)),
    continuation: String(job.continuationState || ""),
    ageMs,
    stale,
    active: (status === "running" || status === "queued") && !stale,
    controlLabel: stale || status === "failed" || status === "timed_out" ? "Retry Recovery" :
      status === "cancelled" || status === "queued" ? "Resume Recovery" :
        status === "running" ? "Recovery running" : null
  };
}

const EXPORT_BATCH_SIZE = 50;

function timestampMillis(value) {
  return value?.toMillis?.() ?? (value?.seconds ? value.seconds * 1000 : Date.parse(value || 0));
}

export function exportJobPresentation(job = null, logger = console) {
  if (!job) return null;
  const status = String(job.status || "unknown");
  const stage = String(job.stage || "");
  const batchSize = Math.max(1, Number(job.batchSize || EXPORT_BATCH_SIZE));
  const totalArtifacts = Math.max(0, Number(job.exportTargetItems || job.artifactAllowance || job.totalItems || 0));
  const processedArtifacts = Math.max(0, Number(job.processedCount || job.exportedCount || 0));
  const currentBatch = Math.max(0, Number(job.currentBatch || 0));
  const computedTotalBatches = totalArtifacts ? Math.ceil(totalArtifacts / batchSize) : 0;
  const totalBatches = Math.max(0, Number(job.exportTargetBatches || computedTotalBatches));
  const packagedDocuments = Math.max(0, Number(job.packagedCount || 0));
  const warningCounts = job.warningCounts && typeof job.warningCounts === "object" ? job.warningCounts : {};
  const downloadable = ["complete", "complete_with_warnings"].includes(status) &&
    Boolean(job.downloadPath && job.downloadToken) &&
    (!timestampMillis(job.expiresAt) || timestampMillis(job.expiresAt) > Date.now());
  const diagnostics = [];
  if (processedArtifacts > totalArtifacts) diagnostics.push("processedArtifacts exceeds totalArtifacts");
  if (currentBatch > totalBatches) diagnostics.push("currentBatch exceeds totalBatches");
  if (totalArtifacts > 1 && batchSize > 1 && totalBatches === totalArtifacts) {
    diagnostics.push("batch denominator equals artifact total");
  }
  if (job.totalBatches && Number(job.totalBatches) !== totalBatches) {
    logger?.warn?.("RECOVERY_EXPORT_PROGRESS_NORMALIZED", {
      storedTotalBatches: Number(job.totalBatches),
      totalBatches,
      totalArtifacts,
      batchSize
    });
  }
  if (["complete", "complete_with_warnings"].includes(status) && !downloadable) {
    diagnostics.push("terminal export has no downloadable archive");
  }
  if (downloadable && processedArtifacts < totalArtifacts) {
    diagnostics.push("ready export has incomplete artifact progress");
  }
  diagnostics.forEach((reason) => logger?.warn?.("RECOVERY_EXPORT_PROGRESS_INVALID", { reason }));
  const malformed = diagnostics.length > 0;
  const lifecycle = malformed ? "synchronizing" :
    downloadable ? "ready" :
      ["packaging_archive", "generating_metadata"].includes(stage) ? "packaging" :
        stage === "reconstructing_documents" ? "reconstructing" :
          ["preparing_archive", "waiting_for_next_batch"].includes(stage) || status === "queued" ? "queued" :
            ["failed", "timed_out", "cancelled"].includes(status) ? status :
              status === "running" ? "reconstructing" : "synchronizing";
  const headline = {
    queued: "Preparing recovery…",
    reconstructing: "Reconstructing your archive…",
    packaging: "Packaging Recovery Export…",
    ready: "Your Recovery Export is ready.",
    failed: "Recovery Export failed.",
    timed_out: "Recovery Export timed out.",
    cancelled: "Recovery Export cancelled.",
    synchronizing: "Synchronizing export state…"
  }[lifecycle];
  return {
    lifecycle,
    headline,
    processedArtifacts,
    totalArtifacts,
    currentBatch,
    totalBatches,
    batchSize,
    packagedDocuments,
    warnings: Math.max(0, Number(job.warningCount || 0)),
    duplicateCount: Math.max(0, Number(warningCounts.POSSIBLE_DUPLICATE || 0)),
    fragmentCount: Math.max(0, Number(warningCounts.FRAGMENT_RECONSTRUCTED || 0)),
    lowConfidenceCount: Math.max(0, Number(warningCounts.LOW_CONFIDENCE || 0)),
    archiveBytes: Math.max(0, Number(job.archiveBytes || 0)),
    downloadable,
    diagnostics,
    integrityConflicts: exportIntegrityConflicts(job),
    continuation: String(job.continuationState || ""),
  };
}

export function exportIntegrityConflicts(job = null) {
  if (!job || !["complete", "complete_with_warnings"].includes(String(job.status || ""))) return [];
  const processed = Math.max(0, Number(job.processedCount || 0));
  const skipped = Math.max(0, Number(job.skippedCount || 0));
  const reconstructed = Math.max(0, Number(job.exportedCount || 0));
  const packaged = Math.max(0, Number(job.packagedCount || 0));
  const manifest = Math.max(0, Number(job.manifestCount || 0));
  const conflicts = [];
  if (processed !== reconstructed + skipped) conflicts.push("Processed artifacts do not reconcile with reconstructed and skipped artifacts.");
  if (reconstructed !== packaged) conflicts.push("Reconstructed artifacts do not reconcile with packaged documents.");
  if (packaged !== manifest) conflicts.push("Packaged documents do not reconcile with the manifest.");
  return conflicts;
}

export function recoveryTicketActions(entitlement = null, exportView = null) {
  const remainingArtifacts = Math.max(0, Number(entitlement?.remainingArtifacts || 0));
  const availableCapacity = Math.max(0, Number(entitlement?.availableCapacity || 0));
  const nextExportCapacity = Math.min(500, remainingArtifacts);
  const activeExport = ["queued", "reconstructing", "packaging"].includes(exportView?.lifecycle);
  return {
    remainingArtifacts,
    availableCapacity,
    availableTickets: Math.floor(availableCapacity / 500),
    nextExportCapacity,
    showBuy: remainingArtifacts > 0 && availableCapacity < nextExportCapacity,
    showStart: remainingArtifacts > 0 && availableCapacity >= nextExportCapacity && !activeExport,
    showDownload: exportView?.downloadable === true,
    activeExport
  };
}

export function mergeInventoryView(canonical, overlay = null) {
  return {
    ...canonical,
    title: overlay?.displayTitle || canonical.title,
    artifactType: overlay?.chosenCategory || canonical.artifactType,
    projectLabel: overlay?.projectLabel || canonical.projectLabel,
    notes: overlay?.notes || "",
    preferredRevision: overlay?.preferredRevision || null,
    reviewed: overlay?.reviewStatus === "reviewed",
    hidden: overlay?.hidden === true,
    canonicalTitle: canonical.title,
    canonicalArtifactType: canonical.artifactType
  };
}

export function normalizeInventoryPresentationState(value = {}) {
  const filters = value.filters || {};
  return {
    filters: {
      category: String(filters.category || ""),
      projectLabel: String(filters.projectLabel || "").slice(0, 120),
      origin: String(filters.origin || ""),
      duplicate: String(filters.duplicate || "all"),
      revision: String(filters.revision || "all"),
      confidence: String(filters.confidence || "all"),
      unclassified: filters.unclassified === true,
      search: String(filters.search || "").slice(0, 200),
      sort: String(filters.sort || "newest")
    },
    pageIndex: Number.isInteger(value.pageIndex) && value.pageIndex >= 0 ? Math.min(value.pageIndex, 1000) : 0,
    selectedId: /^recovery_[a-f0-9]{24}$/.test(String(value.selectedId || "")) ? value.selectedId : null,
    previewOpen: value.previewOpen === true
  };
}

export function relationshipStatus(item) {
  return {
    duplicate: item?.exactDuplicateOf ? `Exact duplicate of ${item.exactDuplicateOf}` : "Not an exact duplicate",
    revision: item?.revisionGroupId ? `Revision ${Number(item.revisionIndex || 1)} in ${item.revisionGroupId}` : "No revision relationship"
  };
}

export function buildInventoryCopy(canonical, hasSummary = true) {
  if (!hasSummary) {
    return {
      headline: "Recovered Artifacts",
      subtitle: "Recovered work products linked to their supporting evidence.",
      warning: "",
    };
  }

  const total = canonical.total.toLocaleString();

  return {
    headline: canonical.truncated
      ? `SHERLOCK recovered at least ${total} pieces of work from your archive.`
      : `SHERLOCK recovered ${total} pieces of work from your archive.`,
    subtitle: canonical.truncated
      ? "Recovered work products linked to their supporting evidence. This summary may not reflect the complete archive."
      : "Recovered work products linked to their supporting evidence.",
    warning: canonical.truncated
      ? `This summary covers the first ${total} recovered artifacts. The full archive may contain additional items not shown here.`
      : "",
  };
}
