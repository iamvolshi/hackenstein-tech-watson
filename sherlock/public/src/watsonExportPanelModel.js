/* ============================================
   WATSON export panel model (pure).
   Derives the Exports right-rail panel state from
   the canonical WATSON export + generation docs.
   ============================================ */

import { watsonStageLabel, watsonActiveStatus, watsonLastUpdateLabel } from "./watsonGenerationModel.js";

function toMillis(value) {
  if (!value) return null;
  if (typeof value === "number") return value;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.getTime === "function") return value.getTime();
  const parsed = Date.parse(String(value));
  return Number.isFinite(parsed) ? parsed : null;
}

/**
 * Derive the panel state from the canonical documents.
 *   ready   -> export doc exists with status ready
 *   active  -> generation doc is in an active stage (requested/queued/generating/writing_export)
 *   failed  -> generation doc status failed
 *   empty   -> nothing ever requested for this case
 */
export function watsonExportPanelState({ exportDoc = null, generationDoc = null, caseId = null } = {}) {
  const exportStatus = String(exportDoc?.status || "").toLowerCase();
  const reportStatus = String(exportDoc?.reportStatus || "").toLowerCase();
  const genStatus = String(generationDoc?.status || "").toLowerCase();

  if (exportStatus === "ready" && (reportStatus === "complete" || reportStatus === "ready")) {
    return {
      kind: "ready",
      stageLabel: watsonStageLabel("complete"),
      reportLabel: String(exportDoc.label || "WATSON Premium Report").slice(0, 120),
      caseId: caseId || exportDoc.caseId || null,
      generatedAtMs: toMillis(exportDoc.completedAt || exportDoc.updatedAt || exportDoc.createdAt),
      reportPath: exportDoc.reportPath || null,
      reportId: exportDoc.generationId || exportDoc.reportId || null
    };
  }
  if (watsonActiveStatus(genStatus)) {
    return {
      kind: "active",
      stageLabel: watsonStageLabel(genStatus),
      lastUpdateLabel: watsonLastUpdateLabel(generationDoc.updatedAt),
      caseId: caseId || generationDoc.caseId || null
    };
  }
  if (genStatus === "failed") {
    return {
      kind: "failed",
      stageLabel: watsonStageLabel("failed"),
      failureCode: String(generationDoc.failureCode || "").slice(0, 80) || null,
      failureMessage: String(generationDoc.failureMessage || "").slice(0, 300) || null,
      caseId: caseId || generationDoc.caseId || null
    };
  }
  return { kind: "empty", caseId: caseId || null };
}

export function watsonExportGeneratedLabel(generatedAtMs) {
  if (!generatedAtMs) return null;
  const d = new Date(generatedAtMs);
  if (Number.isNaN(d.getTime())) return null;
  const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return `${d.toLocaleDateString([], { year: "numeric", month: "short", day: "numeric" })} ${time}`;
}

/**
 * Normalize the per-report export history for a case. Each entry maps to ONE
 * immutable report; the newest completed report is listed first. Never collapses
 * reports into a single entry.
 */
export function watsonExportHistory(entries = []) {
  return entries
    .map((entry) => {
      const data = entry?.data || entry || {};
      const id = String(entry?.id || data.generationId || data.reportId || "").trim();
      if (!id) return null;
      const status = String(data.status || "").toLowerCase();
      const reportStatus = String(data.reportStatus || "").toLowerCase();
      const ready = status === "ready" && (reportStatus === "complete" || reportStatus === "ready");
      return {
        id,
        reportPath: data.reportPath || null,
        reportId: data.generationId || data.reportId || id,
        label: String(data.label || "WATSON Premium Report").slice(0, 120),
        generatedAtMs: toMillis(data.completedAt || data.updatedAt || data.createdAt),
        ready
      };
    })
    .filter(Boolean)
    .sort((a, b) => (b.generatedAtMs || 0) - (a.generatedAtMs || 0));
}
