/* ============================================
   SHERLOCK — Report Materialization Model
   OCME Modernization (Phase II / Sprint 1.5) — July 2026
   ============================================ */

import { toMillis } from "./investigationObservatoryModel.js";
import { normalizeFinding, normalizeContradiction, normalizeRecommendation, buildEvidenceCounts, buildProvenanceSummary, isStructuredSynthesis } from "./provenanceModel.js";

export const REPORT_STATES = Object.freeze({
  WAITING: { key: "WAITING", label: "Waiting for Report", variant: "historical", icon: "fa-solid fa-clock" },
  PREPARING: { key: "PREPARING", label: "Preparing Report", variant: "info", icon: "fa-solid fa-gears" },
  BUILDING: { key: "BUILDING", label: "Building Report", variant: "active", icon: "fa-solid fa-pen-to-square" },
  FINAL_REVIEW: { key: "FINAL_REVIEW", label: "Finalizing Report", variant: "reasoning", icon: "fa-solid fa-brain" },
  COMPLETE: { key: "COMPLETE", label: "Report Ready", variant: "verified", icon: "fa-solid fa-file-circle-check" },
  FAILED: { key: "FAILED", label: "Report Generation Failed", variant: "contradiction", icon: "fa-solid fa-triangle-exclamation" }
});

/**
 * Determine canonical report lifecycle state based on investigation and synthesis snapshot data.
 */
export function getReportLifecycleState(investigation, synthesis) {
  if (!investigation) return REPORT_STATES.WAITING;

  const invStatus = (investigation.status || "").toLowerCase();
  const invPhase = (investigation.progressivePhase || "").toLowerCase();
  const synStatus = (synthesis?.status || "").toLowerCase();

  // Explicit failure
  if (synStatus === "failed" || invStatus === "synthesis_failed" || invStatus === "failed" || invStatus === "cancelled") {
    return REPORT_STATES.FAILED;
  }

  // Explicit completion
  if (synStatus === "complete" || synStatus === "completed") {
    return REPORT_STATES.COMPLETE;
  }

  // Active report generation / synthesis phase
  if (invPhase === "synthesizing" || invPhase === "generating_report" || synStatus === "active" || synStatus === "running") {
    if (synthesis?.keyFindings?.length || synthesis?.summary) {
      return REPORT_STATES.FINAL_REVIEW;
    }
    return REPORT_STATES.BUILDING;
  }

  // Fallback to content presence if no explicit status is given
  if (synthesis && (synthesis.summary || synthesis.keyFindings?.length || synthesis.conclusion)) {
    return REPORT_STATES.COMPLETE;
  }

  // Investigation completed, preparing synthesis
  if (invStatus === "complete" || invPhase === "completed") {
    return REPORT_STATES.PREPARING;
  }

  // Default waiting for investigation to finish
  return REPORT_STATES.WAITING;
}

/**
 * Format synthesis evidence quality into a stable user-facing label.
 */
export function formatEvidenceQuality(quality, fallback = "") {
  if (typeof fallback === "string" && fallback.trim()) return fallback.trim();
  if (typeof quality === "string" && quality.trim()) return quality.trim();
  if (!quality || typeof quality !== "object") return "";

  const direct = quality.label || quality.rating || quality.summary || quality.level || quality.tier;
  if (typeof direct === "string" && direct.trim()) return direct.trim();

  const average = Number(quality.average);
  if (Number.isFinite(average)) {
    if (average >= 0.75) return "Strong";
    if (average >= 0.5) return "Moderate";
    if (average > 0) return "Limited";
    return "Not rated";
  }

  return "";
}

/**
 * Returns available sections from synthesis payload in canonical order.
 */
export function getAvailableReportSections(synthesis) {
  if (!synthesis || typeof synthesis !== "object") {
    return [
      { id: "summary", title: "Executive Summary", available: false, count: 0, items: [], icon: "fa-solid fa-file-lines" },
      { id: "findings", title: "Key Findings", available: false, count: 0, items: [], icon: "fa-solid fa-magnifying-glass" },
      { id: "contradictions", title: "Contradictions & Challenges", available: false, count: 0, items: [], icon: "fa-solid fa-scale-unbalanced" },
      { id: "recommendations", title: "Recommendations", available: false, count: 0, items: [], icon: "fa-solid fa-list-check" },
      { id: "conclusion", title: "Grounded Conclusion", available: false, count: 0, items: [], icon: "fa-solid fa-award" },
      { id: "confidence", title: "Confidence & Evidence Quality", available: false, count: 0, items: [], icon: "fa-solid fa-shield-halved" }
    ];
  }

  const summaryItems = synthesis.summary ? [synthesis.summary] : [];
  const findingsItems = Array.isArray(synthesis.keyFindings) ? synthesis.keyFindings : [];
  const contradictionItems = Array.isArray(synthesis.contradictions) ? synthesis.contradictions : [];
  const recommendationItems = Array.isArray(synthesis.recommendations) ? synthesis.recommendations : [];
  const conclusionItems = synthesis.conclusion ? [synthesis.conclusion] : [];
  const evidenceQuality = formatEvidenceQuality(synthesis.evidenceQuality, synthesis.evidenceQualityLabel);
  const confidenceItems = (synthesis.confidence || evidenceQuality) ? [{ confidence: synthesis.confidence, quality: evidenceQuality }] : [];

  // Build provenance-enriched items for structured synthesis
  const structuredFindings = Array.isArray(synthesis.structuredFindings) ? synthesis.structuredFindings.map(normalizeFinding).filter(Boolean) : [];
  const structuredContradictions = Array.isArray(synthesis.structuredContradictions) ? synthesis.structuredContradictions.map(normalizeContradiction).filter(Boolean) : [];
  const structuredRecommendations = Array.isArray(synthesis.structuredRecommendations) ? synthesis.structuredRecommendations.map(normalizeRecommendation).filter(Boolean) : [];
  const hasStructured = structuredFindings.length > 0;

  return [
    {
      id: "summary",
      title: "Executive Summary",
      available: summaryItems.length > 0,
      count: summaryItems.length,
      items: summaryItems,
      icon: "fa-solid fa-file-lines"
    },
    {
      id: "findings",
      title: "Key Findings",
      available: findingsItems.length > 0,
      count: findingsItems.length,
      items: findingsItems,
      icon: "fa-solid fa-magnifying-glass",
      provenance: hasStructured ? {
        evidenceCount: buildEvidenceCounts(structuredFindings),
        sourceCount: countUniqueSources(structuredFindings),
        summary: buildProvenanceSummary(structuredFindings, structuredContradictions),
        items: structuredFindings
      } : null
    },
    {
      id: "contradictions",
      title: "Contradictions & Challenges",
      available: contradictionItems.length > 0,
      count: contradictionItems.length,
      items: contradictionItems,
      icon: "fa-solid fa-scale-unbalanced",
      provenance: structuredContradictions.length > 0 ? {
        count: structuredContradictions.length,
        unresolved: structuredContradictions.filter(function(c) { return c.status === "unresolved"; }).length
      } : null
    },
    {
      id: "recommendations",
      title: "Recommendations",
      available: recommendationItems.length > 0,
      count: recommendationItems.length,
      items: recommendationItems,
      icon: "fa-solid fa-list-check"
    },
    {
      id: "conclusion",
      title: "Grounded Conclusion",
      available: conclusionItems.length > 0,
      count: conclusionItems.length,
      items: conclusionItems,
      icon: "fa-solid fa-award"
    },
    {
      id: "confidence",
      title: "Confidence & Evidence Quality",
      available: confidenceItems.length > 0,
      count: confidenceItems.length,
      items: confidenceItems,
      icon: "fa-solid fa-shield-halved"
    }
  ];
}

/**
 * Count unique specialist sources from structured findings.
 */
function countUniqueSources(findings) {
  var seen = {};
  for (var i = 0; i < findings.length; i++) {
    var s = findings[i] && findings[i].sourceSpecialist;
    if (s) seen[s] = true;
  }
  return Object.keys(seen).length;
}

/**
 * Format confidence score / tier into human-readable presentation.
 */
export function formatConfidenceSummary(confidence, evidenceQuality) {
  const qualityLabel = formatEvidenceQuality(evidenceQuality);
  if (!confidence && !qualityLabel) return { text: "Confidence Unavailable", level: "faint" };

  const confUpper = String(confidence || "").toUpperCase();
  let level = "info";
  if (confUpper.includes("HIGH") || confUpper.includes("VERY STRONG") || confUpper.includes("STRONG")) {
    level = "verified";
  } else if (confUpper.includes("MODERATE") || confUpper.includes("MEDIUM")) {
    level = "warning";
  } else if (confUpper.includes("LOW") || confUpper.includes("WEAK") || confUpper.includes("UNAVAILABLE")) {
    level = "contradiction";
  }

  const parts = [];
  if (confidence) parts.push(`Confidence: ${confidence}`);
  if (qualityLabel) parts.push(`Evidence Quality: ${qualityLabel}`);

  return {
    text: parts.join(" · "),
    level
  };
}

/**
 * Sanitize and format array of evidence IDs into clean citation links without raw internal noise.
 */
export function formatCitations(evidenceIds = []) {
  if (!Array.isArray(evidenceIds) || !evidenceIds.length) return [];
  return evidenceIds.map((id, index) => {
    const cleanLabel = String(id)
      .replace(/^evidence[:_]/i, "Source ")
      .replace(/^[a-f0-9]{24,}/i, `Source #${index + 1}`);
    return {
      rawId: id,
      label: cleanLabel.length > 30 ? `${cleanLabel.slice(0, 27)}…` : cleanLabel
    };
  });
}
