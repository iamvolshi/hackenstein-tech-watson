/* ============================================
   SHERLOCK — Shared Workspace Presentation Model
   OCME Modernization (Phase II / Sprint 1.4) — July 2026
   ============================================ */

import { specialistIdentity } from "./specialistIdentity.js";
import { toMillis, isMilestone } from "./investigationTimelineModel.js";

/**
 * Format timestamp into concise relative time string.
 */
export function formatRelativeTime(timestamp, now = Date.now()) {
  const ms = toMillis(timestamp);
  if (!ms) return "—";
  const seconds = Math.floor((now - ms) / 1000);
  if (seconds < 10) return "just now";
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  const months = Math.floor(days / 30);
  return `${months}mo ago`;
}

/**
 * Maps raw investigation object to a canonical status presentation structure.
 */
export function getCaseStatusPresentation(inv) {
  if (!inv || typeof inv !== "object") {
    return {
      key: "NOT_STARTED",
      label: "Not Started",
      variant: "historical",
      icon: "fa-solid fa-circle-notch",
      isTerminal: false,
      isError: false
    };
  }

  const status = (inv.status || "").toLowerCase();
  const phase = (inv.progressivePhase || "").toLowerCase();

  // Failure & Terminal Error states
  if (status === "failed" || phase === "failed") {
    return {
      key: "FAILED",
      label: "Failed",
      variant: "contradiction",
      icon: "fa-solid fa-circle-xmark",
      isTerminal: true,
      isError: true
    };
  }

  if (status === "cancelled" || phase === "cancelled") {
    return {
      key: "CANCELLED",
      label: "Cancelled",
      variant: "contradiction",
      icon: "fa-solid fa-ban",
      isTerminal: true,
      isError: true
    };
  }

  if (status === "timed_out" || phase === "timed_out" || status === "timeout") {
    return {
      key: "TIMED_OUT",
      label: "Timed Out",
      variant: "warning",
      icon: "fa-solid fa-clock-rotate-left",
      isTerminal: true,
      isError: true
    };
  }

  // Completion states
  if (status === "complete" || status === "completed" || phase === "completed") {
    if (inv.hasWarnings || inv.warningCount > 0) {
      return {
        key: "COMPLETE_WITH_WARNINGS",
        label: "Complete with Warnings",
        variant: "warning",
        icon: "fa-solid fa-triangle-exclamation",
        isTerminal: true,
        isError: false
      };
    }
    return {
      key: "COMPLETE",
      label: "Complete",
      variant: "verified",
      icon: "fa-solid fa-circle-check",
      isTerminal: true,
      isError: false
    };
  }

  // Active progressive phases
  const phaseMap = {
    importing: { key: "IMPORTING", label: "Importing evidence", variant: "info", icon: "fa-solid fa-file-import" },
    preparing: { key: "PREPARING", label: "Preparing evidence", variant: "info", icon: "fa-solid fa-gears" },
    queued: { key: "QUEUED", label: "Queued for analysis", variant: "info", icon: "fa-solid fa-list-check" },
    running: { key: "INVESTIGATING", label: "Evidence is being analysed", variant: "active", icon: "fa-solid fa-magnifying-glass" },
    investigating: { key: "INVESTIGATING", label: "Evidence is being analysed", variant: "active", icon: "fa-solid fa-magnifying-glass" },
    synthesizing: { key: "SYNTHESIZING", label: "Synthesising findings", variant: "reasoning", icon: "fa-solid fa-brain" },
    generating_questions: { key: "GENERATING_QUESTIONS", label: "Generating questions", variant: "reasoning", icon: "fa-solid fa-circle-question" },
    refining: { key: "REFINING", label: "Refining results", variant: "active", icon: "fa-solid fa-pen-to-square" },
    generating_report: { key: "GENERATING_REPORT", label: "Generating report", variant: "verified", icon: "fa-solid fa-file-contract" }
  };

  if (phaseMap[phase]) {
    return {
      ...phaseMap[phase],
      isTerminal: false,
      isError: false
    };
  }

  if (status === "active" || status === "approved" || status === "processing") {
    return {
      key: "INVESTIGATING",
      label: "Evidence is being analysed",
      variant: "active",
      icon: "fa-solid fa-magnifying-glass",
      isTerminal: false,
      isError: false
    };
  }

  return {
    key: "NOT_STARTED",
    label: "Not Started",
    variant: "historical",
    icon: "fa-solid fa-circle-notch",
    isTerminal: false,
    isError: false
  };
}

/**
 * Determine state-aware primary action button configuration for a case card.
 */
export function getPrimaryAction(inv) {
  const statusInfo = getCaseStatusPresentation(inv);

  if (statusInfo.isError) {
    return {
      label: "Inspect Failure",
      targetView: "view-study",
      icon: "fa-solid fa-triangle-exclamation",
      variant: "contradiction"
    };
  }

  if (statusInfo.key === "COMPLETE" || statusInfo.key === "COMPLETE_WITH_WARNINGS") {
    if (inv?.hasReport || inv?.synthesis || inv?.reportId) {
      return {
        label: "View Report",
        targetView: "view-reports",
        icon: "fa-solid fa-file-contract",
        variant: "verified"
      };
    }
    return {
      label: "Review Findings",
      targetView: "view-study",
      icon: "fa-solid fa-magnifying-glass",
      variant: "verified"
    };
  }

  if (!statusInfo.isTerminal && statusInfo.key !== "NOT_STARTED") {
    return {
      label: "View Live Investigation",
      targetView: "view-study",
      icon: "fa-solid fa-eye",
      variant: "active"
    };
  }

  return {
    label: "Open Case",
    targetView: "view-study",
    icon: "fa-solid fa-folder-open",
    variant: "info"
  };
}

/**
 * Returns canonical specialist identity object and current objective.
 */
export function getActiveSpecialistPresentation(inv) {
  const specId = inv?.currentSpecialist || inv?.specialist;
  if (!specId) return null;

  const identity = specialistIdentity(specId);
  const task = inv?.currentQuestion || inv?.activeTask;
  return { identity, task: task || null };
}

/**
 * Extracts the single highest-value latest activity item from case state / event history.
 */
export function getLatestMeaningfulActivity(inv, events = []) {
  if (inv?.failureReason || inv?.status === "failed") {
    return {
      title: "Investigation Halted",
      message: inv.failureReason || inv.message || "An error occurred during analysis.",
      timeAgo: formatRelativeTime(inv.updatedAt || inv.createdAt),
      isMilestone: true,
      variant: "contradiction",
      icon: "fa-solid fa-circle-xmark"
    };
  }

  // Check event list for high-priority items
  if (Array.isArray(events) && events.length > 0) {
    // 1. Check for milestone
    const milestoneEvent = events.find((e) => isMilestone(e));
    if (milestoneEvent) {
      return {
        title: milestoneEvent.title || "Milestone reached",
        message: milestoneEvent.message || "",
        timeAgo: formatRelativeTime(milestoneEvent.timestamp),
        isMilestone: true,
        variant: "verified",
        icon: "fa-solid fa-flag"
      };
    }

    // 2. Fallback to newest event
    const newest = events[0];
    return {
      title: newest.title || "Latest Activity",
      message: newest.message || "",
      timeAgo: formatRelativeTime(newest.timestamp),
      isMilestone: false,
      variant: "info",
      icon: "fa-solid fa-clock"
    };
  }

  // Fallback to case properties
  const statusInfo = getCaseStatusPresentation(inv);
  return {
    title: statusInfo.label,
    message: inv?.currentQuestion || inv?.title || "Case material organized.",
    timeAgo: formatRelativeTime(inv?.updatedAt || inv?.createdAt),
    isMilestone: statusInfo.isTerminal,
    variant: statusInfo.variant,
    icon: statusInfo.icon
  };
}

/**
 * Sort array of cases according to selected sort rule.
 */
export function sortCases(cases, orderBy = "recent") {
  if (!Array.isArray(cases)) return [];
  const list = [...cases];

  if (orderBy === "recent") {
    return list.sort((a, b) => toMillis(b.updatedAt || b.createdAt) - toMillis(a.updatedAt || a.createdAt));
  }
  if (orderBy === "oldest") {
    return list.sort((a, b) => toMillis(a.updatedAt || a.createdAt) - toMillis(b.updatedAt || b.createdAt));
  }
  if (orderBy === "name") {
    return list.sort((a, b) => (a.title || a.question || "").localeCompare(b.title || b.question || ""));
  }
  if (orderBy === "status") {
    const priority = { INVESTIGATING: 0, SYNTHESIZING: 1, FAILED: 2, COMPLETE: 3, NOT_STARTED: 4 };
    return list.sort((a, b) => {
      const sa = getCaseStatusPresentation(a).key;
      const sb = getCaseStatusPresentation(b).key;
      return (priority[sa] ?? 99) - (priority[sb] ?? 99);
    });
  }

  return list;
}

/**
 * Filter cases by search query and optional status bucket.
 */
export function filterCases(cases, { search = "", statusFilter = "all" } = {}) {
  if (!Array.isArray(cases)) return [];
  const q = search.trim().toLowerCase();

  return cases.filter((c) => {
    if (q) {
      const matchTitle = (c.title || "").toLowerCase().includes(q);
      const matchQuestion = (c.question || "").toLowerCase().includes(q);
      const matchId = (c.id || "").toLowerCase().includes(q);
      if (!matchTitle && !matchQuestion && !matchId) return false;
    }

    if (statusFilter !== "all") {
      const pres = getCaseStatusPresentation(c);
      if (statusFilter === "active" && pres.isTerminal) return false;
      if (statusFilter === "complete" && pres.key !== "COMPLETE" && pres.key !== "COMPLETE_WITH_WARNINGS") return false;
      if (statusFilter === "failed" && !pres.isError) return false;
    }

    return true;
  });
}

/**
 * Derive aggregate provenance health from structured synthesis data.
 * Returns null if no structured data exists.
 */
export function getProvenanceHealth(investigation, synthesis) {
  if (!synthesis) return null;
  var structuredFindings = Array.isArray(synthesis.structuredFindings) ? synthesis.structuredFindings : null;
  if (!structuredFindings || structuredFindings.length === 0) return null;

  var total = structuredFindings.length;
  var evidenced = 0;
  var contested = 0;
  var unresolved = 0;
  var specialists = {};

  for (var i = 0; i < structuredFindings.length; i++) {
    var f = structuredFindings[i];
    var evIds = Array.isArray(f.evidenceIds) ? f.evidenceIds : [];
    if (evIds.length > 0) evidenced++;
    if (f.agent) specialists[f.agent] = true;
  }

  var structuredContradictions = Array.isArray(synthesis.structuredContradictions) ? synthesis.structuredContradictions : [];
  for (var j = 0; j < structuredContradictions.length; j++) {
    var c = structuredContradictions[j];
    if (c.status === "unresolved" || !c.status) unresolved++;
  }

  return {
    total: total,
    evidenceSupported: evidenced,
    contested: contested,
    unresolved: unresolved,
    specialistCount: Object.keys(specialists).length,
    label: total + " finding" + (total !== 1 ? "s" : "") +
      (evidenced > 0 ? " · " + evidenced + " evidence-supported" : "") +
      (unresolved > 0 ? " · " + unresolved + " unresolved" : "")
  };
}

/**
 * Get display label for evidence sufficiency.
 */
export function sufficiencyLabel(value) {
  var labels = {
    sufficient: "Sufficient evidence",
    insufficient: "Insufficient evidence",
    partial: "Partial evidence",
    unknown: "Evidence sufficiency unknown"
  };
  return labels[value] || value || "Evidence sufficiency unknown";
}
