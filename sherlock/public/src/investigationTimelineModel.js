/* ============================================
   SHERLOCK — Investigation Timeline Model & Utilities
   OCME Modernization (Phase II / Sprint 1.3) — July 2026
   ============================================ */

/**
 * Convert any timestamp value (Firestore Timestamp, ISO string, Date, number)
 * safely into milliseconds. Returns 0 for invalid/missing values.
 */
export function toMillis(value) {
  if (!value) return 0;
  if (typeof value === "number") return Number.isFinite(value) ? value : 0;
  if (typeof value.toMillis === "function") {
    try { return value.toMillis(); } catch (_) { return 0; }
  }
  if (typeof value.toDate === "function") {
    try { return value.toDate().getTime(); } catch (_) { return 0; }
  }
  const dateMs = new Date(value).getTime();
  return Number.isFinite(dateMs) ? dateMs : 0;
}

/**
 * Deterministically classify if an event represents a major milestone.
 * Milestones include lifecycle starts/completes, report updates,
 * critical phase shifts, and terminal status events.
 */
export function isMilestone(event) {
  if (!event || typeof event !== "object") return false;

  const category = (event.category || "").toLowerCase();
  const status = (event.status || "").toLowerCase();
  const title = (event.title || "").toLowerCase();
  const message = (event.message || "").toLowerCase();

  // Milestone triggers
  if (category === "reports" && (status === "complete" || title.includes("report"))) return true;
  if (category === "lifecycle" || title.startsWith("phase:") || title.includes("investigation started")) return true;
  if (["completed", "failed", "cancelled", "started"].includes(status)) return true;
  if (title.includes("completed") || title.includes("started") || title.includes("finished")) return true;
  if (message.includes("all meaningful investigative avenues exhausted") || message.includes("preparing specialist work")) return true;

  return false;
}

/**
 * Determine if an event is eligible for consecutive-event grouping.
 * Excludes: milestones, errors, warnings, phase transitions,
 * specialist assignment/completion, reasoning/trust, report generation.
 */
export function isGroupable(event) {
  if (!event || typeof event !== "object") return false;

  // Never group milestones
  if (isMilestone(event)) return false;

  const category = (event.category || "").toLowerCase();
  const status = (event.status || "").toLowerCase();

  // Exclude errors, warnings, contradictions, failures
  if (category === "errors" || ["error", "failed", "cancelled", "warning", "contradiction", "escalated", "attention"].includes(status)) {
    return false;
  }

  // Exclude lifecycle, reports, trust, reasoning
  if (["lifecycle", "reports", "trust", "reasoning"].includes(category)) {
    return false;
  }

  // Exclude specialist assignment transitions
  if (category === "specialists" && ["assigned", "complete", "failed"].includes(status)) {
    return false;
  }

  return true;
}

/**
 * Sort timeline events chronologically.
 * @param {Array} events - List of timeline events.
 * @param {string} order - "newest" (descending) or "oldest" (ascending).
 * @returns {Array} New sorted array.
 */
export function sortTimelineEvents(events, order = "newest") {
  if (!Array.isArray(events)) return [];
  return [...events].sort((a, b) => {
    const ta = toMillis(a?.timestamp);
    const tb = toMillis(b?.timestamp);
    return order === "newest" ? tb - ta : ta - tb;
  });
}

/**
 * Group consecutive eligible events that share the same title
 * within a max time window (default: 2 minutes = 120,000 ms).
 * @param {Array} events - Sorted timeline events.
 * @param {number} timeWindowMs - Max time delta in ms to group events.
 * @returns {Array} Array of event items (single items or group objects).
 */
export function groupTimelineEvents(events, timeWindowMs = 120000) {
  if (!Array.isArray(events)) return [];

  const result = [];
  let currentGroup = null;

  for (const item of events) {
    if (!isGroupable(item)) {
      if (currentGroup) {
        result.push(currentGroup.events.length > 1 ? currentGroup : currentGroup.events[0]);
        currentGroup = null;
      }
      result.push(item);
      continue;
    }

    const title = item.title || "Event";
    const itemMs = toMillis(item.timestamp);

    if (currentGroup && currentGroup.title === title) {
      const delta = Math.abs(itemMs - currentGroup.lastMs);
      if (delta <= timeWindowMs) {
        currentGroup.events.push(item);
        currentGroup.lastMs = itemMs;
        continue;
      }
    }

    // Flush existing group
    if (currentGroup) {
      result.push(currentGroup.events.length > 1 ? currentGroup : currentGroup.events[0]);
    }

    currentGroup = {
      isGroup: true,
      title,
      category: item.category || "info",
      events: [item],
      lastMs: itemMs
    };
  }

  if (currentGroup) {
    result.push(currentGroup.events.length > 1 ? currentGroup : currentGroup.events[0]);
  }

  return result;
}

/**
 * Find the index/element of the newest event in a sorted list.
 * @param {Array} events - Sorted events.
 * @param {string} order - "newest" or "oldest".
 * @returns {number} Index of newest event.
 */
export function getNewestEventIndex(events, order = "newest") {
  if (!Array.isArray(events) || events.length === 0) return -1;
  return order === "newest" ? 0 : events.length - 1;
}

/**
 * Map event category to semantic badge/icon metadata.
 */
export function getCategoryMeta(category) {
  const meta = {
    lifecycle: { icon: "fa-solid fa-flag", label: "Lifecycle", variant: "info" },
    questions: { icon: "fa-solid fa-circle-question", label: "Questions", variant: "info" },
    evidence: { icon: "fa-solid fa-box-archive", label: "Evidence", variant: "info" },
    findings: { icon: "fa-solid fa-magnifying-glass", label: "Findings", variant: "verified" },
    specialists: { icon: "fa-solid fa-user-gear", label: "Specialists", variant: "investigating" },
    llm: { icon: "fa-solid fa-microchip", label: "LLM", variant: "reasoning" },
    reports: { icon: "fa-solid fa-file-contract", label: "Reports", variant: "verified" },
    reasoning: { icon: "fa-solid fa-brain", label: "Reasoning", variant: "reasoning" },
    trust: { icon: "fa-solid fa-shield", label: "Trust", variant: "verified" },
    errors: { icon: "fa-solid fa-triangle-exclamation", label: "Errors", variant: "contradiction" },
    system: { icon: "fa-solid fa-server", label: "System", variant: "historical" }
  };
  return meta[category] || { icon: "fa-solid fa-circle-info", label: category || "Event", variant: "info" };
}
