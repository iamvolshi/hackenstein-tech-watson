/* ============================================
   SHERLOCK — Agent Decision Terminal CTA
   Floating CTA above Ask SHERLOCK that opens a
   compact, read-only operational decision terminal.
   Data source: real investigation decisions, tasks,
   claims, and synthesis records via decisionLedgerModel.
   No chat. No fake decisions.
   ============================================ */

import { collection, doc, onSnapshot, query, orderBy, limit } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { db, auth } from "./firebaseClient.js";
import { normalizeAllEntries, formatTimestamp } from "./decisionLedgerModel.js";
import { loadErieObservability, filterObservability, SOURCE_ERIE, SOURCE_AGENT } from "./erieObservability.js";
import { erieEmptyStateMessage } from "./erieObservabilityModel.js";
import { cognitionStateLabel } from "./caseCognitionModel.js";

let initialized = false;
let mountObserver = null;
let open = false;
let signedIn = false;
let investigationId = null;
let showHistory = false;
let sourceFilter = "ALL";
let erieRecords = [];
let erieLoaded = false;
let erieFailed = false;
let erieCaseId = null;
let erieUnsubscriber = null;
let unsubscribers = [];

const SOURCE_FILTERS = Object.freeze(["ALL", SOURCE_AGENT, SOURCE_ERIE]);

const STREAM_NAMES = ["decisions", "tasks", "claims", "evidence"];
const STREAM_LIMIT = 40;

// Session-scoped persistence for the terminal's drop position, so the panel
// stays where the user placed it for the rest of the session.
const POSITION_STORAGE_KEY = "sherlock:adt:position";

const KEY_DECISION_CODES = new Set([
  "PIPELINE_COMPLETE",
  "SYNTHESIS_COMPLETE",
  "RETRIEVAL_COMPLETE",
  "RECONSTRUCTION_COMPLETE",
  "PARTIAL_RECONSTRUCTION",
  "ACCEPT_EVIDENCE",
  "REJECT_EVIDENCE",
  "FLAG_EVIDENCE",
  "STRUCTURE_IDENTIFIED",
  "STRUCTURE_SUSPECTED",
  "NO_STRUCTURE_FOUND",
  "INSUFFICIENT_DATA",
  "PLAN_REJECTED",
  "GENERATION_FAILED",
  "GENERATION_COMPLETE",
  "ERIE_UNKNOWN_INVESTIGATED",
  // Case-level decisions generated after ingestion completes
  "CASE_EVIDENCE_ACCEPTED",
  "CASE_EVIDENCE_WARNING",
  "CASE_EVIDENCE_FAILED",
  "CASE_STRUCTURE_IDENTIFIED",
  "CASE_STRUCTURE_INCOMPLETE",
  "CASE_READY_FOR_REVIEW",
  "CASE_READY_WITH_WARNINGS",
  "CASE_NEEDS_MORE_EVIDENCE",
  "CASE_NEEDS_ATTENTION"
]);

// Wiggins structure decisions. Presented as artifact-level checks when the
// review scope is tiny, and as case-level analysis only for corpus-scale runs.
const STRUCTURE_CODES = new Set([
  "STRUCTURE_IDENTIFIED",
  "STRUCTURE_SUSPECTED",
  "NO_STRUCTURE_FOUND"
]);

// Case-level Wiggins decisions written by the ingestion pipeline: these are
// case-level by construction and suppress the "not run yet" banner.
const CASE_STRUCTURE_CODES = new Set([
  "CASE_STRUCTURE_IDENTIFIED",
  "CASE_STRUCTURE_INCOMPLETE"
]);

// Case-level decisions generated after ingestion: presentation comes from the
// decision record's own plain-English fields (summary, rationale, action).
const CASE_LEVEL_CODES = new Set([
  "CASE_EVIDENCE_ACCEPTED",
  "CASE_EVIDENCE_WARNING",
  "CASE_EVIDENCE_FAILED",
  "CASE_STRUCTURE_IDENTIFIED",
  "CASE_STRUCTURE_INCOMPLETE",
  "CASE_READY_FOR_REVIEW",
  "CASE_READY_WITH_WARNINGS",
  "CASE_NEEDS_MORE_EVIDENCE",
  "CASE_NEEDS_ATTENTION"
]);

// Case-level decisions are shown first: Mycroft (readiness), then Wiggins
// (structure), then Lestrade (evidence), then any remaining case decisions.
const CASE_AGENT_ORDER = Object.freeze({
  theco: 0,
  sherlock: 0,
  evidence_association_specialist: 1,
  association: 1,
  wiggins: 1,
  smith: 2,
  integrity: 2,
  lestrade: 2
});

// Chat-style evidence packets are capped at 12 windows and 3 sources; a
// review that exceeds those bounds cannot be a per-question check.
const CHAT_PACKET_WINDOW_CAP = 12;
const CHAT_PACKET_SOURCE_CAP = 3;

// Task statuses that mean case-level agent work is actively running or
// pending for the active case right now.
const ACTIVE_TASK_STATUSES = new Set([
  "running", "claimed", "queued", "pending", "requested", "started", "in_progress"
]);

/**
 * Classify a Wiggins structure decision by review scope.
 * Returns "case" for corpus-scale reviews, "artifact" for tiny per-item
 * checks that must never be presented as case-level findings.
 */
function wigginsScopeLevel(entry) {
  const meta = entry.metadata || {};
  const reviewed = Number(meta.evidenceCount) || entry.evidenceCount || 0;
  const sources = Array.isArray(entry.sourceIds) ? entry.sourceIds.length : 0;
  const artifacts = Array.isArray(entry.artifactIds) ? entry.artifactIds.length : 0;
  const structuralSignal = Number(meta.threadCount || 0) > 0 ||
    Number(meta.speakerCount || 0) > 0 ||
    Number(meta.groupCount || 0) > 0 ||
    Number(meta.contradictionCount || 0) > 0 ||
    Number(meta.gapCount || 0) > 0;

  // Beyond chat-packet bounds: definitely corpus-scale.
  if (reviewed > CHAT_PACKET_WINDOW_CAP || artifacts > CHAT_PACKET_WINDOW_CAP || sources > CHAT_PACKET_SOURCE_CAP) {
    return "case";
  }
  // Substantial coverage combined with actual structural signal.
  if (reviewed >= 6 && structuralSignal) return "case";
  return "artifact";
}

function pluralized(count, singular) {
  return `${count} ${singular}${count === 1 ? "" : "s"}`;
}

const AGENT_DISPLAY_NAMES = Object.freeze({
  theco: "Agent Mycroft",
  sherlock: "Agent Mycroft",
  pipeline: "Agent Mycroft",
  synthesis: "Agent Mycroft",
  orchestration: "Agent Mycroft",
  coordinator: "Agent Mycroft",
  evidence_association_specialist: "Agent Wiggins",
  association: "Agent Wiggins",
  wiggins: "Agent Wiggins",
  smith: "Agent Lestrade",
  integrity: "Agent Lestrade",
  claim: "Agent Lestrade",
  artifact_integrity: "Agent Lestrade",
  lestrade: "Agent Lestrade",
  watson: "Agent WATSON",
  reconstruction: "Agent WATSON"
});

// Plain-English presentation for known decision codes: what the decision was,
// what it means, and why it matters. Raw codes/ids stay hidden behind Details.
const DECISION_PRESENTATION = Object.freeze({
  ACCEPT_EVIDENCE: {
    title: "Evidence integrity accepted",
    summary: "Checked the imported source package and found no integrity issues. Chain of custody remains intact.",
    why: "The case can rely on this source without further verification.",
    status: "Accepted"
  },
  REJECT_EVIDENCE: {
    title: "Evidence integrity rejected",
    summary: "Found integrity issues in the imported source package, so it was not accepted into the case record.",
    why: "This source must not be treated as evidence until it is re-imported cleanly.",
    status: "Rejected"
  },
  FLAG_EVIDENCE: {
    title: "Evidence flagged for review",
    summary: "Flagged evidence that needs a closer look before it is relied on.",
    why: "The source stays in the record, but conclusions should not lean on it yet.",
    status: "Flagged"
  },
  PIPELINE_COMPLETE: {
    title: "Recovery pipeline completed",
    summary: "The recovery pipeline finished processing the indexed record end to end.",
    why: "The full recovery path ran without a blocking failure.",
    status: "Complete"
  },
  SYNTHESIS_COMPLETE: {
    title: "Investigation synthesis completed",
    summary: "The investigation team combined the recovered evidence into findings.",
    why: "Consolidated findings are ready to review in the report.",
    status: "Complete"
  },
  RETRIEVAL_COMPLETE: {
    title: "Evidence retrieval completed",
    summary: "Retrieval finished pulling the requested evidence into the case record.",
    why: "The requested evidence is now available to the investigation.",
    status: "Complete"
  },
  RECONSTRUCTION_COMPLETE: {
    title: "Project timeline reconstructed",
    summary: "The recovered work was reconstructed into a timeline of project activity.",
    why: "Project history can now be traced day by day.",
    status: "Complete"
  },
  PARTIAL_RECONSTRUCTION: {
    title: "Partial project timeline reconstructed",
    summary: "Only part of the recovered work could be reconstructed into a timeline.",
    why: "Timeline gaps remain that more evidence could close.",
    status: "Partial"
  },
  INSUFFICIENT_DATA: {
    title: "Insufficient data to decide",
    summary: "There was not enough recovered data to reach a decision.",
    why: "The answer depends on more recovered data.",
    status: "Incomplete"
  },
  PLAN_REJECTED: {
    title: "Investigation plan rejected",
    summary: "The proposed investigation plan was rejected and was not executed.",
    why: "The investigation must be replanned before it can proceed.",
    status: "Rejected"
  },
  GENERATION_FAILED: {
    title: "Report generation failed",
    summary: "The requested report could not be generated from the case record.",
    why: "The report needs to be regenerated before it can be used.",
    status: "Failed"
  },
  GENERATION_COMPLETE: {
    title: "Report generation completed",
    summary: "The requested report was generated from the case record.",
    why: "The report is ready to review.",
    status: "Complete"
  },
  // Case-level decisions generated after ingestion completes. Summary and
  // "why it matters" come from the decision record itself where available.
  CASE_EVIDENCE_ACCEPTED: {
    title: "Evidence package accepted",
    summary: "The imported evidence package was accepted for the case.",
    why: "The case can rely on the imported evidence without further verification.",
    status: "Accepted"
  },
  CASE_EVIDENCE_WARNING: {
    title: "Evidence package accepted with warnings",
    summary: "The evidence package was accepted, but some items need review.",
    why: "The flagged items should be reviewed before conclusions rely on them.",
    status: "Warning"
  },
  CASE_EVIDENCE_FAILED: {
    title: "Evidence package failed review",
    summary: "The evidence package failed review due to extraction or integrity issues.",
    why: "Extraction failures must be resolved before the evidence can be relied on.",
    status: "Failed"
  },
  CASE_STRUCTURE_IDENTIFIED: {
    title: "Key evidence threads identified",
    summary: "The case contains recurring project and identity threads across the imported conversations.",
    why: "These recurring threads provide the structure SHERLOCK should use for retrieval, reporting, and follow-up questions.",
    status: "Complete"
  },
  CASE_STRUCTURE_INCOMPLETE: {
    title: "Case structure analysis incomplete",
    summary: "The case has indexed evidence, but Wiggins could not build a reliable relationship map from the current extracted text.",
    why: "Ask Sherlock and Reports may rely on raw retrieval until structure analysis is repaired.",
    status: "Needs attention"
  },
  CASE_READY_FOR_REVIEW: {
    title: "Case ready for review",
    summary: "The case is ready for review: evidence accepted, structure analyzed, and temporal coverage available.",
    why: "Agents can now answer questions and Reports can be produced from the case record.",
    status: "Ready for review"
  },
  CASE_READY_WITH_WARNINGS: {
    title: "Case ready for review with warnings",
    summary: "The case is reviewable, but Wiggins produced only partial structure for the corpus.",
    why: "Retrieval and reporting may rely on raw evidence until structure analysis is repaired.",
    status: "Ready with warnings"
  },
  CASE_NEEDS_MORE_EVIDENCE: {
    title: "Case needs more evidence",
    summary: "The case does not have enough indexed evidence yet.",
    why: "Agent decisions and reports require indexed evidence.",
    status: "Needs evidence"
  },
  CASE_NEEDS_ATTENTION: {
    title: "Case needs attention",
    summary: "Issues in the case record must be resolved before review.",
    why: "Resolve the outstanding issues before relying on the case record.",
    status: "Needs attention"
  }
});

function scopeLabel(entry) {
  const meta = entry.metadata || {};
  const sources = Number(meta.sourceCount) || (Array.isArray(entry.sourceIds) ? entry.sourceIds.length : 0);
  const artifacts = Number(meta.artifactCount) || (Array.isArray(entry.artifactIds) ? entry.artifactIds.length : 0);
  const conversations = Number(meta.conversationCount);
  const messages = Number(meta.messageCount);
  const evidence = Number(meta.evidenceCount) || entry.evidenceCount || (Array.isArray(entry.evidenceIds) ? entry.evidenceIds.length : 0);
  const parts = [];
  if (sources) parts.push(`${sources} source package${sources === 1 ? "" : "s"}`);
  if (artifacts) parts.push(`${artifacts} artifact${artifacts === 1 ? "" : "s"}`);
  if (conversations) parts.push(`${conversations} conversation${conversations === 1 ? "" : "s"}`);
  if (messages) parts.push(`${messages} message${messages === 1 ? "" : "s"}`);
  if (!parts.length && evidence) parts.push(`${evidence} evidence item${evidence === 1 ? "" : "s"}`);
  return parts.length ? parts.join(" · ") : null;
}

function humanizeStatus(status) {
  const s = String(status || "").toLowerCase();
  const statusWords = {
    accepted: "Accepted",
    rejected: "Rejected",
    complete: "Complete",
    completed: "Complete",
    failed: "Failed",
    escalated: "Escalated",
    processing: "Processing",
    generating: "Processing",
    flagged: "Flagged",
    suspected: "Suspected",
    identified: "Identified",
    partial: "Partial",
    recorded: "Recorded",
    pending: "Pending",
    running: "Running",
    queued: "Queued",
    generated: "Complete",
    ready_for_review: "Ready for review",
    ready_with_warnings: "Ready with warnings",
    needs_evidence: "Needs evidence",
    needs_attention: "Needs attention"
  };
  if (statusWords[s]) return statusWords[s];
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : "Recorded";
}

/**
 * Plain-English presentation for Wiggins structure decisions, scaled by the
 * review scope. Tiny per-item checks are labeled as artifact checks; only
 * corpus-scale reviews produce case-level claims (structure analysis,
 * relationship map, gap/contradiction scan).
 */
function structurePresentation(entry) {
  const level = wigginsScopeLevel(entry);
  const meta = entry.metadata || {};
  const reviewed = Number(meta.evidenceCount) || entry.evidenceCount || 0;
  const contradictionCount = Number(meta.contradictionCount || 0);
  const gapCount = Number(meta.gapCount || 0);
  const groupCount = Number(meta.groupCount || 0);
  const speakerCount = Number(meta.speakerCount || 0);
  const threadCount = Number(meta.threadCount || 0);
  const status = humanizeStatus(entry.status);

  if (level === "artifact") {
    const itemLabel = reviewed === 1 ? "item" : "items";
    return {
      title: "Artifact structure check",
      summary: `Reviewed ${reviewed} evidence ${itemLabel} and did not find enough linked entities within it to map a structure. This check covers only what was reviewed — not the whole case.`,
      why: "This is a per-artifact check, not a case-level structure analysis.",
      status,
      scope: pluralized(reviewed, "evidence item")
    };
  }

  const scopeBits = [`case corpus (${pluralized(reviewed, "evidence item")})`];
  if (speakerCount) scopeBits.push(pluralized(speakerCount, "speaker"));
  if (threadCount) scopeBits.push(pluralized(threadCount, "thread"));
  const scope = scopeBits.join(" · ");

  if (entry.decisionCode === "STRUCTURE_IDENTIFIED") {
    return {
      title: groupCount > 0 ? "Relationship map built" : "Case relationship structure identified",
      summary: `Structure was identified across the case corpus: ${pluralized(groupCount, "group")}, ${pluralized(contradictionCount, "contradiction")}, ${pluralized(gapCount, "gap")}.`,
      why: "Provides the relationship map the investigation can build on.",
      status,
      scope
    };
  }

  if (entry.decisionCode === "STRUCTURE_SUSPECTED") {
    if (contradictionCount > 0 || gapCount > 0) {
      return {
        title: "Gap/contradiction scan",
        summary: `Scanned the case corpus and found ${pluralized(contradictionCount, "contradiction")} and ${pluralized(gapCount, "gap")} in the recovered sequence.`,
        why: "The case record contains conflicting or missing sequences that need resolution.",
        status: "Flagged",
        scope
      };
    }
    return {
      title: "Case structure analysis",
      summary: "A relationship structure may exist in the case corpus, but the links between sources are not conclusive.",
      why: "A weak signal exists that more evidence could confirm.",
      status: "Flagged",
      scope
    };
  }

  // NO_STRUCTURE_FOUND at case level — only legitimate after a corpus-scale review.
  return {
    title: "Case structure analysis",
    summary: `Reviewed the case corpus (${pluralized(reviewed, "evidence item")}) and did not find enough linked entities, contradictions, or groups to build a structure map.`,
    why: "Without a structure map, there is no relationship model to investigate.",
    status,
    scope
  };
}

function presentationFor(entry) {
  const code = entry.decisionCode;
  if (code && CASE_LEVEL_CODES.has(code)) {
    // Case-level decisions carry their own plain-English summary, rationale,
    // status, and next action from the record.
    const template = DECISION_PRESENTATION[code] || {};
    return {
      title: template.title || "Agent decision",
      summary: entry.summary || template.summary || "The agent recorded a decision for this case.",
      why: entry.rationale || template.why || "This decision changes what the case can rely on.",
      status: humanizeStatus(entry.status) || template.status,
      threads: Array.isArray(entry.metadata?.threads) ? entry.metadata.threads : null,
      nextAction: entry.action || null,
      caseLevel: true
    };
  }
  if (code && STRUCTURE_CODES.has(code)) return structurePresentation(entry);
  if (code && DECISION_PRESENTATION[code]) return DECISION_PRESENTATION[code];
  const sourceCollection = String(entry.sourceCollection || "").toLowerCase();
  if (sourceCollection === "tasks") {
    const failed = String(entry.status || "").toLowerCase() === "failed";
    return {
      title: failed ? "Task could not complete" : "Task escalated for attention",
      summary: entry.nextAction || entry.summary || "A recovery task did not complete normally.",
      why: "The investigation flow may stay blocked until this task is resolved.",
      status: humanizeStatus(entry.status)
    };
  }
  if (sourceCollection === "synthesis") {
    return {
      title: "Investigation synthesis completed",
      summary: entry.summary || entry.findings || "The investigation team combined the recovered evidence into findings.",
      why: "Consolidated findings are ready to review in the report.",
      status: humanizeStatus(entry.status)
    };
  }
  const label = String(entry.label || "").trim();
  const looksLikeCode = /^[A-Z][A-Z0-9_]{2,}$/.test(label);
  return {
    title: label && !looksLikeCode ? label : "Agent decision recorded",
    summary: entry.summary || entry.findingSummary || entry.nextAction || "The agent recorded a decision for this case.",
    why: "This decision changes what the case can rely on.",
    status: humanizeStatus(entry.status)
  };
}

function agentLabel(agentId) {
  const key = String(agentId || "").trim().toLowerCase();
  return AGENT_DISPLAY_NAMES[key] || "Agent SHERLOCK";
}

function isKeyEntry(entry) {
  if (entry.sourceCollection === "synthesis") return true;
  if (entry.sourceCollection === "tasks") {
    const status = String(entry.status || "").toLowerCase();
    return status === "failed" || status === "escalated";
  }
  if (entry.sourceCollection === "claims") return false;
  return Boolean(entry.decisionCode) && KEY_DECISION_CODES.has(entry.decisionCode);
}

function sortEntries(entries) {
  return entries.slice().sort((a, b) => {
    if (b.timestamp !== a.timestamp) return b.timestamp - a.timestamp;
    return (a._sortSource || 0) - (b._sortSource || 0);
  });
}

// ---------------------------------------------------------------------------
// Active case scoping. The workspace's active case (dashboardSync persists it
// as "sherlock.activeCaseId") is authoritative. The investigation we observe
// must belong to that case — data from any other investigation is stale and
// must never be shown.
// ---------------------------------------------------------------------------

function workspaceActiveCaseId() {
  try {
    return localStorage.getItem("sherlock.activeCaseId") || null;
  } catch (_) {
    return null;
  }
}

function activeInvestigationObject() {
  const current = window.__sherlockCurrentData?.investigation || null;
  const activeCaseId = workspaceActiveCaseId();

  if (activeCaseId) {
    // Current data is only trusted when it belongs to the active case.
    if (current && current.caseId === activeCaseId) return current;
    const invs = window.__sherlockInvestigations || [];
    // Prefer the case's canonical investigation over transient per-question
    // chat investigations, so case-level decisions are what the terminal shows.
    const canonical = invs.find((inv) => inv.caseId === activeCaseId && !String(inv.id).startsWith("chat_"));
    const match = canonical || invs.find((inv) => inv.caseId === activeCaseId);
    if (match) return match;
    // The active case has no investigation yet — honest empty state.
    return null;
  }

  return current || null;
}

function currentInvestigationId() {
  return activeInvestigationObject()?.id || null;
}

function investigationStateLabel() {
  // CURRENT STATE is authoritative: the cognition-readiness projection for
  // the ACTIVE case. There is NO other path that may claim readiness.
  //   - projection absent  -> neutral ("Checking case status"), never READY
  //   - projection from another case -> rejected, neutral
  //   - historical decisions / absence of running tasks -> never used
  const activeCaseId = workspaceActiveCaseId();
  const projection = window.__sherlockCaseCognition || null;
  const projectionMatches = Boolean(
    projection && projection.caseId && projection.caseId === activeCaseId && projection.caseCognition
  );
  if (projectionMatches) {
    return cognitionStateLabel(projection.caseCognition);
  }
  return "Checking case status";
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function installStyles() {
  if (document.getElementById("agent-decisions-styles")) return;
  const style = document.createElement("style");
  style.id = "agent-decisions-styles";
  style.textContent = `
    #agent-decisions-launcher {
      position: static;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 9px;
      width: 100%;
      box-sizing: border-box;
      min-height: 44px;
      padding: 8px 12px;
      margin-top: 8px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.32));
      border-radius: 10px;
      background: var(--term-bg, #101815);
      color: var(--term-fg, #d7e3dd);
      font-family: "IBM Plex Mono", monospace;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: .1em;
      cursor: pointer;
      transition: background .18s ease, color .18s ease, border-color .18s ease;
    }
    #agent-decisions-launcher:hover,
    #agent-decisions-launcher:focus-visible {
      background: color-mix(in srgb, var(--term-bg, #101815) 88%, var(--term-green, #8bc6ae));
      outline: none;
    }
    #agent-decisions-launcher.is-hidden {
      display: none !important;
    }
    body.sherlock-landing-active #agent-decisions-launcher,
    body.sherlock-landing-active #agent-decisions-terminal {
      display: none !important;
    }
    #agent-decisions-terminal {
      position: fixed;
      left: auto;
      right: 22px;
      bottom: 144px;
      z-index: 1180;
      width: min(430px, calc(100vw - 44px));
      max-height: min(470px, calc(100vh - 176px));
      display: flex;
      flex-direction: column;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.32));
      border-radius: 12px;
      background: var(--term-bg, #101815);
      color: var(--term-fg, #d7e3dd);
      box-shadow: 0 22px 54px rgba(10, 18, 15, .42);
      overflow: hidden;
      opacity: 0;
      visibility: hidden;
      transform: translateY(10px);
      transition: opacity .2s ease, transform .2s ease, visibility 0s linear .2s;
    }
    body.sherlock-agent-decisions-open #agent-decisions-terminal {
      opacity: 1;
      visibility: visible;
      transform: translateY(0);
      transition: opacity .2s ease, transform .2s ease;
    }
    body.sherlock-agent-decisions-open #agent-decisions-launcher {
      border-color: var(--term-green, #8bc6ae);
    }
    .adt-header {
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 12px 14px;
      border-bottom: 1px solid var(--term-line, rgba(139, 198, 174, 0.22));
      cursor: grab;
      user-select: none;
      -webkit-user-select: none;
      touch-action: none;
    }
    .adt-header:active {
      cursor: grabbing;
    }
    body.adt-dragging {
      cursor: grabbing !important;
      user-select: none !important;
      -webkit-user-select: none !important;
    }
    body.adt-dragging #agent-decisions-terminal {
      transition: none !important;
    }
    .adt-header i {
      color: var(--term-green, #8bc6ae);
      font-size: 15px;
    }
    .adt-title {
      min-width: 0;
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .adt-title strong {
      font-family: "IBM Plex Mono", monospace;
      font-size: 12px;
      letter-spacing: .12em;
      color: var(--term-fg, #d7e3dd);
    }
    .adt-title span {
      font-size: 11px;
      color: var(--term-muted, #8aa79b);
    }
    .adt-close {
      width: 30px;
      height: 30px;
      display: grid;
      place-items: center;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.22));
      border-radius: 6px;
      background: transparent;
      color: var(--term-muted, #8aa79b);
      cursor: pointer;
      font-size: 17px;
      line-height: 1;
    }
    .adt-close:hover,
    .adt-close:focus-visible {
      border-color: var(--term-green, #8bc6ae);
      color: var(--term-fg, #d7e3dd);
      outline: none;
    }
    .adt-body {
      min-height: 0;
      overflow-y: auto;
      padding: 10px 14px 14px;
    }
    .adt-state {
      display: flex;
      align-items: baseline;
      gap: 12px;
      margin-bottom: 12px;
      padding: 8px 11px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.22));
      border-radius: 7px;
      background: rgba(139, 198, 174, 0.07);
    }
    .adt-state-label {
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .14em;
      color: var(--term-muted, #8aa79b);
    }
    .adt-state-value {
      font-family: "IBM Plex Mono", monospace;
      font-size: 12px;
      font-weight: 700;
      color: var(--term-green, #8bc6ae);
    }
    .adt-pending {
      display: flex;
      align-items: baseline;
      gap: 12px;
      margin-bottom: 12px;
      padding: 8px 11px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.22));
      border-radius: 7px;
      background: rgba(211, 160, 97, 0.08);
    }
    .adt-pending-label {
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .14em;
      color: var(--term-amber, #d3a061);
      flex: none;
    }
    .adt-pending-message {
      font-size: 12px;
      line-height: 1.5;
      color: var(--term-muted, #8aa79b);
    }
    .adt-group {
      margin-top: 4px;
    }
    .adt-group-label {
      margin: 0 0 8px;
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .16em;
      color: var(--term-muted, #8aa79b);
    }
    .adt-history {
      margin-top: 16px;
    }
    .adt-history-toggle {
      margin-bottom: 8px;
      padding: 5px 12px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.28));
      border-radius: 999px;
      background: transparent;
      color: var(--term-muted, #8aa79b);
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .1em;
      text-transform: uppercase;
      cursor: pointer;
    }
    .adt-history-toggle:hover,
    .adt-history-toggle:focus-visible {
      border-color: var(--term-green, #8bc6ae);
      color: var(--term-fg, #d7e3dd);
      outline: none;
    }
    .adt-list.is-hidden {
      display: none;
    }
    .adt-empty {
      padding: 22px 8px;
      font-size: 12px;
      line-height: 1.7;
      color: var(--term-muted, #8aa79b);
    }
    .adt-list {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .adt-entry {
      padding: 9px 11px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.18));
      border-left: 3px solid var(--term-green, #8bc6ae);
      border-radius: 7px;
      background: rgba(139, 198, 174, 0.05);
    }
    .adt-entry-head {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 10px;
    }
    .adt-entry-agent {
      font-family: "IBM Plex Mono", monospace;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: .1em;
      color: var(--term-amber, #d3a061);
    }
    .adt-entry-title {
      margin-top: 3px;
      font-family: "IBM Plex Mono", monospace;
      font-size: 11px;
      font-weight: 700;
      color: var(--term-fg, #d7e3dd);
    }
    .adt-entry-summary {
      margin-top: 5px;
      font-size: 12px;
      line-height: 1.55;
      color: var(--term-fg, #d7e3dd);
      word-break: break-word;
    }
    .adt-entry-meta {
      margin-top: 6px;
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      line-height: 1.6;
      color: var(--term-muted, #8aa79b);
      word-break: break-word;
    }
    .adt-entry-meta strong {
      color: var(--term-muted, #8aa79b);
      font-weight: 700;
    }
    .adt-entry-status {
      display: inline-block;
      margin-top: 6px;
      padding: 2px 8px;
      border-radius: 999px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.28));
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .08em;
      text-transform: uppercase;
      color: var(--term-green, #8bc6ae);
    }
    .adt-entry-head .adt-entry-status {
      margin-top: 0;
      flex: none;
    }
    .adt-entry-why {
      margin-top: 6px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--term-muted, #8aa79b);
    }
    .adt-entry-why strong {
      color: var(--term-muted, #8aa79b);
      font-weight: 700;
    }
    .adt-entry-threads {
      margin-top: 6px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--term-fg, #d7e3dd);
      word-break: break-word;
    }
    .adt-entry-threads strong {
      color: var(--term-muted, #8aa79b);
      font-weight: 700;
    }
    .adt-details-toggle {
      margin-top: 8px;
      padding: 4px 10px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.28));
      border-radius: 999px;
      background: transparent;
      color: var(--term-muted, #8aa79b);
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: .1em;
      text-transform: uppercase;
      cursor: pointer;
    }
    .adt-details-toggle:hover,
    .adt-details-toggle:focus-visible {
      border-color: var(--term-green, #8bc6ae);
      color: var(--term-fg, #d7e3dd);
      outline: none;
    }
    .adt-entry-raw {
      margin-top: 8px;
      padding-top: 8px;
      border-top: 1px dashed var(--term-line, rgba(139, 198, 174, 0.22));
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      line-height: 1.6;
      color: var(--term-muted, #8aa79b);
      word-break: break-word;
    }
    .adt-entry-raw.is-hidden {
      display: none;
    }
    .adt-source-filter {
      display: inline-flex;
      gap: 6px;
      margin: 0 0 10px;
    }
    .adt-source-btn {
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      letter-spacing: 0.08em;
      padding: 4px 10px;
      border: 1px solid var(--term-line, rgba(139, 198, 174, 0.22));
      border-radius: 4px;
      background: transparent;
      color: var(--term-muted, #8aa79b);
      cursor: pointer;
      transition: border-color 0.15s, color 0.15s;
    }
    .adt-source-btn:hover,
    .adt-source-btn:focus-visible {
      border-color: var(--term-green, #8bc6ae);
      color: var(--term-fg, #d7e3dd);
      outline: none;
    }
    .adt-source-btn.is-active {
      border-color: var(--term-green, #8bc6ae);
      color: var(--term-green, #8bc6ae);
      background: rgba(139, 198, 174, 0.08);
    }
    .adt-entry-badge {
      font-family: "IBM Plex Mono", monospace;
      font-size: 9px;
      letter-spacing: 0.1em;
      padding: 1px 6px;
      border: 1px solid var(--term-green, #8bc6ae);
      border-radius: 3px;
      color: var(--term-green, #8bc6ae);
    }
    .adt-entry-type {
      font-family: "IBM Plex Mono", monospace;
      font-size: 10px;
      color: var(--term-muted, #8aa79b);
    }
    @media (max-width: 768px) {
      #agent-decisions-launcher {
        min-height: 40px;
      }
      #agent-decisions-terminal {
        left: auto;
        right: 12px;
        bottom: 12px;
        width: calc(100vw - 24px);
      }
    }
    @media (prefers-reduced-motion: reduce) {
      #agent-decisions-launcher,
      #agent-decisions-terminal {
        transition: none;
      }
    }
  `;
  document.head.appendChild(style);
}

function stopStreams() {
  while (unsubscribers.length) {
    const unsub = unsubscribers.pop();
    try { unsub(); } catch (_) {}
  }
  if (erieUnsubscriber) {
    try { erieUnsubscriber(); } catch (_) {}
    erieUnsubscriber = null;
  }
  erieRecords = [];
  erieLoaded = false;
  erieFailed = false;
}

function renderEntry(entry) {
  const row = el("div", "adt-entry");
  const presentation = presentationFor(entry);

  const head = el("div", "adt-entry-head");
  head.append(el("span", "adt-entry-agent", agentLabel(entry.agent)));
  head.append(el("span", "adt-entry-status", presentation.status));
  row.append(head);
  row.append(el("div", "adt-entry-title", presentation.title));

  const summary = String(presentation.summary || "").trim();
  if (summary) row.append(el("div", "adt-entry-summary", summary));

  const why = String(presentation.why || "").trim();
  if (why) {
    const whyLine = el("div", "adt-entry-why");
    whyLine.append(el("strong", "", "Why it matters: "));
    whyLine.append(document.createTextNode(why));
    row.append(whyLine);
  }

  const scope = presentation.scope || scopeLabel(entry);
  const metaBits = [];
  if (scope) metaBits.push(`Scope: ${scope}`);
  if (entry.timestamp) metaBits.push(formatTimestamp(entry.timestamp));
  if (metaBits.length) row.append(el("div", "adt-entry-meta", metaBits.join(" · ")));

  if (Array.isArray(presentation.threads) && presentation.threads.length) {
    const threadsLine = el("div", "adt-entry-threads");
    threadsLine.append(el("strong", "", "Detected threads: "));
    threadsLine.append(document.createTextNode(
      presentation.threads.map((t) => `${t.term}${t.count ? ` (${t.count})` : ""}`).join(" · ")
    ));
    row.append(threadsLine);
  }

  if (presentation.nextAction) {
    const nextLine = el("div", "adt-entry-why");
    nextLine.append(el("strong", "", "Next action: "));
    nextLine.append(document.createTextNode(presentation.nextAction));
    row.append(nextLine);
  }

  // Raw operational details stay hidden behind a per-card Details toggle.
  const rawBits = [];
  if (entry.decisionCode) rawBits.push(`code: ${entry.decisionCode}`);
  if (entry.sourceCollection) rawBits.push(`src: ${entry.sourceCollection}`);
  if (entry.taskId) rawBits.push(`task: ${entry.taskId}`);
  if (entry.planId) rawBits.push(`plan: ${entry.planId}`);
  if (entry.sourceDocument && entry.sourceDocument !== "unknown") rawBits.push(`ref: ${entry.sourceDocument}`);
  if (Array.isArray(entry.artifactIds) && entry.artifactIds.length) {
    rawBits.push(`artifacts: ${entry.artifactIds.slice(0, 8).join(", ")}${entry.artifactIds.length > 8 ? "…" : ""}`);
  }
  if (Array.isArray(entry.evidenceIds) && entry.evidenceIds.length) {
    rawBits.push(`evidence: ${entry.evidenceIds.slice(0, 8).join(", ")}${entry.evidenceIds.length > 8 ? "…" : ""}`);
  }
  if (rawBits.length) {
    const raw = el("div", "adt-entry-raw is-hidden", rawBits.join(" · "));
    const toggle = el("button", "adt-details-toggle", "Details");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", "false");
    toggle.addEventListener("click", () => {
      const nowVisible = raw.classList.toggle("is-hidden") === false;
      toggle.textContent = nowVisible ? "Hide details" : "Details";
      toggle.setAttribute("aria-expanded", String(nowVisible));
    });
    row.append(toggle, raw);
  }

  return row;
}

function renderGroup(label, entries, renderer) {
  const wrap = el("div", "adt-group");
  wrap.append(el("div", "adt-group-label", label));
  const list = el("div", "adt-list");
  const rowRenderer = renderer || renderEntry;
  for (const entry of entries) list.append(rowRenderer(entry));
  wrap.append(list);
  return wrap;
}

// ERIE cognition rows: compact, read-only, honest about provenance.
// No timestamps exist for ERIE records — provenance is canonical refs only.
function renderErieEntry(record) {
  const row = el("div", "adt-entry");
  const head = el("div", "adt-entry-head");
  const badge = el("span", "adt-entry-badge", SOURCE_ERIE);
  badge.setAttribute("title", "Deterministic cognition (ERIE)");
  head.append(badge);
  head.append(el("span", "adt-entry-type", record.type));
  head.append(el("span", "adt-entry-status", record.status));
  row.append(head);
  row.append(el("div", "adt-entry-title", record.label));

  const detail = String(record.detail || "").trim();
  if (detail) row.append(el("div", "adt-entry-summary", detail));

  const refs = Array.isArray(record.evidenceRefs) ? record.evidenceRefs.filter(Boolean) : [];
  const rawBits = [];
  if (record.canonicalRef) rawBits.push(`id: ${record.canonicalRef}`);
  if (refs.length) rawBits.push(`evidence: ${refs.slice(0, 5).join(", ")}`);
  if (rawBits.length) {
    const raw = el("div", "adt-entry-raw is-hidden", rawBits.join(" · "));
    const toggle = el("button", "adt-details-toggle", "Provenance");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", "false");
    toggle.addEventListener("click", () => {
      const nowVisible = raw.classList.toggle("is-hidden") === false;
      toggle.textContent = nowVisible ? "Hide provenance" : "Provenance";
      toggle.setAttribute("aria-expanded", String(nowVisible));
    });
    row.append(toggle, raw);
  }
  return row;
}

function renderSourceFilter() {
  const row = el("div", "adt-source-filter");
  row.setAttribute("role", "group");
  row.setAttribute("aria-label", "Decision source filter");
  for (const source of SOURCE_FILTERS) {
    const label = source === "ALL" ? "ALL" : source.charAt(0) + source.slice(1).toLowerCase();
    const btn = el("button", "adt-source-btn" + (sourceFilter === source ? " is-active" : ""), label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(sourceFilter === source));
    btn.addEventListener("click", () => {
      if (sourceFilter === source) return;
      sourceFilter = source;
      render();
    });
    row.append(btn);
  }
  return row;
}

// Case-level decision order: Mycroft (readiness) → Wiggins (structure) →
// Lestrade (evidence) → other case decisions, newest first within a tier.
function compareCaseDecisions(a, b) {
  const rankA = CASE_AGENT_ORDER[a.agent] ?? 3;
  const rankB = CASE_AGENT_ORDER[b.agent] ?? 3;
  if (rankA !== rankB) return rankA - rankB;
  return (b.timestamp || 0) - (a.timestamp || 0);
}

function render() {
  const panel = document.getElementById("agent-decisions-terminal");
  if (!panel) return;
  const body = panel.querySelector(".adt-body");
  if (!body) return;
  body.replaceChildren();

  const EMPTY_MESSAGE = "No agent decisions yet. Add evidence to this case to begin observation.";

  if (!signedIn) {
    body.append(el("p", "adt-empty", "Sign in to view agent decisions."));
    return;
  }

  // CURRENT STATE is authoritative and renders whenever the readiness
  // projection exists — even before an investigation resolves — so an
  // old persisted decision can never present a stale "ready" case.
  const stateLabel = investigationStateLabel();
  if (stateLabel) {
    const stateRow = el("div", "adt-state");
    stateRow.append(el("span", "adt-state-label", "CURRENT STATE"));
    stateRow.append(el("span", "adt-state-value", stateLabel));
    body.append(stateRow);
  }

  const invId = currentInvestigationId();

  // Source filter: ALL (both sources) / AGENT (operational decisions) /
  // ERIE (deterministic cognition). Filtering is presentation-only — it
  // never recomputes or mutates cognition.
  const agentVisible = sourceFilter !== SOURCE_ERIE;
  const erieVisible = sourceFilter !== SOURCE_AGENT;
  const visibleErie = erieVisible ? filterObservability(erieRecords, sourceFilter) : [];

  body.append(renderSourceFilter());

  // Only data collected for the CURRENT active investigation may be shown.
  // Data still arriving from a previous case is stale and must never render.
  // (A null investigation simply means no operational data is current yet;
  // ERIE cognition is case-scoped and independent of investigation state.)
  const data = window.__adtData;
  const dataIsCurrent = Boolean(data && data.investigationId === invId);
  const entries = dataIsCurrent ? sortEntries(normalizeAllEntries(data)) : [];

  const keyEntries = entries.filter(isKeyEntry);
  const historyEntries = entries.filter((e) => !isKeyEntry(e));

  if (agentVisible && !dataIsCurrent) {
    if (visibleErie.length) {
      body.append(renderGroup("ERIE COGNITION", visibleErie, renderErieEntry));
    } else {
      body.append(el("p", "adt-empty", EMPTY_MESSAGE));
    }
    return;
  }

  if (agentVisible && !entries.length && !visibleErie.length) {
    body.append(el("p", "adt-empty", EMPTY_MESSAGE));
    return;
  }

  if (!agentVisible && !visibleErie.length) {
    // Three honest states — never an infinite "Reading ERIE cognition…":
    //   loading (not finished), successful zero, or explicit read failure.
    // Failure is never presented as zero records.
    body.append(el("p", "adt-empty", erieEmptyStateMessage({ erieLoaded, erieFailed })));
    return;
  }

  if (!agentVisible) {
    body.append(renderGroup("ERIE COGNITION", visibleErie, renderErieEntry));
    return;
  }

  // Honest Wiggins scope: a case-level structure analysis must not be
  // claimed from per-artifact checks. If no corpus-scale review exists for
  // this case, say so instead of overstating tiny task checks.
  const structureDecisions = entries.filter((e) => STRUCTURE_CODES.has(e.decisionCode) || CASE_STRUCTURE_CODES.has(e.decisionCode));
  const hasCaseLevelStructure = structureDecisions.some((e) =>
    CASE_STRUCTURE_CODES.has(e.decisionCode) || wigginsScopeLevel(e) === "case"
  );
  if (!hasCaseLevelStructure) {
    const pending = el("div", "adt-pending");
    pending.append(el("span", "adt-pending-label", "AGENT WIGGINS"));
    pending.append(el("span", "adt-pending-message", "Relationship analysis has not run for this case yet."));
    body.append(pending);
  }

  // Case-level decisions lead: Mycroft readiness, Wiggins structure, Lestrade
  // evidence. Artifact-level checks stay below as a secondary group.
  const caseLevelEntries = keyEntries
    .filter((e) => CASE_LEVEL_CODES.has(e.decisionCode))
    .sort(compareCaseDecisions);
  const checkEntries = keyEntries.filter((e) => !CASE_LEVEL_CODES.has(e.decisionCode));

  if (caseLevelEntries.length) {
    body.append(renderGroup("CASE DECISIONS", caseLevelEntries));
  }

  if (checkEntries.length) {
    body.append(renderGroup("AGENT CHECKS", checkEntries));
  }

  if (visibleErie.length) {
    body.append(renderGroup("ERIE COGNITION", visibleErie, renderErieEntry));
  }

  if (!keyEntries.length) {
    if (historyEntries.length) {
      body.append(el("p", "adt-empty", "Operational history exists, but no key agent decisions are available yet."));
    } else {
      body.append(el("p", "adt-empty", "No key agent decisions have been recorded for this case yet."));
    }
    return;
  }

  if (historyEntries.length) {
    const historyWrap = el("div", "adt-history");
    const toggle = el("button", "adt-history-toggle", showHistory ? "Hide history" : "Show history");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", String(showHistory));
    toggle.addEventListener("click", () => {
      showHistory = !showHistory;
      toggle.textContent = showHistory ? "Hide history" : "Show history";
      toggle.setAttribute("aria-expanded", String(showHistory));
      const historyList = historyWrap.querySelector(".adt-list");
      if (historyList) historyList.classList.toggle("is-hidden", !showHistory);
    });
    const historyList = el("div", "adt-list");
    for (const entry of historyEntries) historyList.append(renderEntry(entry));
    if (!showHistory) historyList.classList.add("is-hidden");
    historyWrap.append(toggle, historyList);
    body.append(historyWrap);
  }
}

function emptyDataFor(invId) {
  return { investigationId: invId, decisions: [], tasks: [], claims: [], evidence: [], synthesis: null };
}

function startStreams() {
  stopStreams();
  const invId = currentInvestigationId();
  investigationId = invId;
  window.__adtData = emptyDataFor(invId);
  // ERIE observability is per-CASE (projects/{caseId}) and independent of any
  // investigation: it must load even when the active case has no
  // investigation yet. It never depends on CURRENT STATE being READY.
  loadErieObservabilityForActiveCase();
  if (!invId) {
    render();
    return;
  }

  for (const name of STREAM_NAMES) {
    try {
      const unsub = onSnapshot(
        query(collection(db, "investigations", invId, name), orderBy("createdAt", "desc"), limit(STREAM_LIMIT)),
        (snapshot) => {
          if (investigationId !== invId) return;
          window.__adtData = window.__adtData || emptyDataFor(invId);
          window.__adtData[name] = snapshot.docs.map((d) => ({ id: d.id, ...d.data() }));
          render();
        },
        () => { if (investigationId === invId) render(); }
      );
      unsubscribers.push(unsub);
    } catch (_) {}
  }

  try {
    const synthUnsub = onSnapshot(
      doc(db, "investigations", invId, "synthesis", "latest"),
      (snapshot) => {
        if (investigationId !== invId) return;
        window.__adtData = window.__adtData || emptyDataFor(invId);
        window.__adtData.synthesis = snapshot.exists() ? { id: snapshot.id, ...snapshot.data() } : null;
        render();
      },
      () => { if (investigationId === invId) render(); }
    );
    unsubscribers.push(synthUnsub);
  } catch (_) {}
}

// ERIE cognition observability: READ-ONLY projection of existing persisted
// state under projects/{activeCaseId}. Bounded reads only — never recomputes
// cognition, never calls models, never mutates. Uses the ACTIVE CASE id (the
// project id where ERIE state lives), NOT the investigation id. Loads even
// when the case has no investigation, and never renders a stale case's ERIE.
function loadErieObservabilityForActiveCase() {
  const uid = auth?.currentUser?.uid || window.__sherlockUid || null;
  const caseId = workspaceActiveCaseId();
  const trace = (event, extra = {}) => {
    try {
      const prev = Array.isArray(window.__sherlockErieTerminalTrace) ? window.__sherlockErieTerminalTrace : [];
      window.__sherlockErieTerminalTrace = prev.concat([{ event, caseId, ...extra, t: Date.now() }]).slice(-50);
    } catch (_) {}
  };
  if (!uid || !caseId) {
    trace("ERIE_READ_SKIP_NO_IDENTITY");
    return;
  }
  erieCaseId = caseId;
  trace("ERIE_READ_START");
  loadErieObservability({
    db,
    uid,
    projectId: caseId,
    onLiveChange: (records) => {
      // Stale-async guard: a late result from another case is ignored.
      if (workspaceActiveCaseId() !== caseId) return;
      erieRecords = records;
      erieLoaded = true;
      erieFailed = false;
      trace("ERIE_RENDER_DONE", { records: records.length });
      render();
    }
  }).then(({ records, unsubscribe }) => {
    if (workspaceActiveCaseId() !== caseId) return;
    erieRecords = records;
    erieLoaded = true;
    erieFailed = false;
    erieUnsubscriber = unsubscribe || null;
    trace("ERIE_NORMALIZE_DONE", { records: records.length });
    trace("ERIE_RENDER_DONE", { records: records.length });
    render();
  }).catch((err) => {
    if (workspaceActiveCaseId() !== caseId) return;
    erieRecords = [];
    erieLoaded = false;
    erieFailed = true;
    trace("ERIE_READ_ERROR", { error: (err && err.message) || String(err) });
    console.error("[sherlock] ERIE observability read failed:", err);
    render();
  });
}

function openPanel() {
  if (open) return;
  open = true;
  document.body.classList.add("sherlock-agent-decisions-open");
  const launcher = document.getElementById("agent-decisions-launcher");
  launcher?.setAttribute("aria-expanded", "true");
  const panel = document.getElementById("agent-decisions-terminal");
  panel?.setAttribute("aria-hidden", "false");
  startStreams();
  // Fetch the authoritative cognition projection for the active case so
  // CURRENT STATE never falls back to a historical inference. The refresh
  // returns a Promise (resolves to the projection, or null on read failure);
  // failures are logged, never fabricated into a state.
  if (typeof window.__sherlockRequestCognitionRefresh === "function") {
    window.__sherlockRequestCognitionRefresh()
      .then(() => { if (open) render(); })
      .catch((err) => console.error("[sherlock] cognition refresh failed", err));
  }
}

function closePanel() {
  if (!open) return;
  open = false;
  document.body.classList.remove("sherlock-agent-decisions-open");
  const launcher = document.getElementById("agent-decisions-launcher");
  launcher?.setAttribute("aria-expanded", "false");
  const panel = document.getElementById("agent-decisions-terminal");
  panel?.setAttribute("aria-hidden", "true");
  stopStreams();
  window.__adtData = null;
}

function syncAuthVisibility() {
  const isSignedIn = window.__sherlockSignedIn === true;
  const launcher = document.getElementById("agent-decisions-launcher");
  if (!launcher) return;
  if (isSignedIn !== signedIn) {
    signedIn = isSignedIn;
    launcher.classList.toggle("is-hidden", !signedIn);
    if (!signedIn) closePanel();
    render();
  }
}

// ---------------------------------------------------------------------------
// Repositionable terminal: drag by header, clamped to the viewport, position
// persisted for the current session.
// ---------------------------------------------------------------------------

function readStoredPosition() {
  try {
    const raw = sessionStorage.getItem(POSITION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (typeof parsed?.left === "string" && typeof parsed?.top === "string") return parsed;
  } catch (_) {}
  return null;
}

function savePanelPosition() {
  const panel = document.getElementById("agent-decisions-terminal");
  if (!panel || panel.style.left === "" || panel.style.top === "") return;
  try {
    sessionStorage.setItem(POSITION_STORAGE_KEY, JSON.stringify({
      left: panel.style.left,
      top: panel.style.top
    }));
  } catch (_) {}
}

function clampPanelPosition() {
  const panel = document.getElementById("agent-decisions-terminal");
  if (!panel || panel.style.left === "" || panel.style.top === "") return;
  const rect = panel.getBoundingClientRect();
  const maxLeft = Math.max(0, window.innerWidth - rect.width);
  const maxTop = Math.max(0, window.innerHeight - rect.height);
  const left = Math.min(Math.max(0, rect.left), maxLeft);
  const top = Math.min(Math.max(0, rect.top), maxTop);
  if (left !== rect.left) panel.style.left = `${left}px`;
  if (top !== rect.top) panel.style.top = `${top}px`;
}

function restorePanelPosition() {
  const panel = document.getElementById("agent-decisions-terminal");
  if (!panel) return;
  const stored = readStoredPosition();
  if (!stored) return;
  panel.style.left = stored.left;
  panel.style.top = stored.top;
  panel.style.right = "auto";
  panel.style.bottom = "auto";
  clampPanelPosition();
}

function makeHeaderDraggable(panel) {
  const header = panel.querySelector(".adt-header");
  if (!header) return;

  let dragState = null;

  header.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    if (event.target.closest(".adt-close")) return;
    const rect = panel.getBoundingClientRect();
    if (panel.style.left === "" || panel.style.top === "") {
      panel.style.left = `${rect.left}px`;
      panel.style.top = `${rect.top}px`;
      panel.style.right = "auto";
      panel.style.bottom = "auto";
    }
    dragState = {
      pointerId: event.pointerId,
      offsetX: event.clientX - rect.left,
      offsetY: event.clientY - rect.top
    };
    document.body.classList.add("adt-dragging");
    try { header.setPointerCapture(event.pointerId); } catch (_) {}
    try { event.preventDefault(); } catch (_) {}
  });

  header.addEventListener("pointermove", (event) => {
    if (!dragState || event.pointerId !== dragState.pointerId) return;
    const maxLeft = Math.max(0, window.innerWidth - panel.offsetWidth);
    const maxTop = Math.max(0, window.innerHeight - panel.offsetHeight);
    const left = Math.min(Math.max(0, event.clientX - dragState.offsetX), maxLeft);
    const top = Math.min(Math.max(0, event.clientY - dragState.offsetY), maxTop);
    panel.style.left = `${left}px`;
    panel.style.top = `${top}px`;
    try { event.preventDefault(); } catch (_) {}
  });

  const endDrag = (event) => {
    if (!dragState || event.pointerId !== dragState.pointerId) return;
    dragState = null;
    document.body.classList.remove("adt-dragging");
    savePanelPosition();
  };

  header.addEventListener("pointerup", endDrag);
  header.addEventListener("pointercancel", endDrag);
}

function mount() {
  if (document.getElementById("agent-decisions-launcher") || document.getElementById("agent-decisions-terminal")) return true;
  installStyles();

  const launcher = document.createElement("button");
  launcher.id = "agent-decisions-launcher";
  launcher.type = "button";
  launcher.className = "is-hidden";
  launcher.setAttribute("aria-controls", "agent-decisions-terminal");
  launcher.setAttribute("aria-expanded", "false");
  launcher.setAttribute("aria-label", "Agent Decision Terminal");
  launcher.innerHTML = '<i class="fa-solid fa-terminal" aria-hidden="true"></i><span>AGENT DECISIONS</span>';

  const panel = document.createElement("aside");
  panel.id = "agent-decisions-terminal";
  panel.setAttribute("aria-hidden", "true");
  panel.setAttribute("aria-label", "Agent Decision Terminal");
  panel.innerHTML = `
    <div class="adt-header">
      <i class="fa-solid fa-terminal" aria-hidden="true"></i>
      <div class="adt-title">
        <strong>AGENT DECISION TERMINAL</strong>
        <span>Operational decisions observed for this case.</span>
      </div>
      <button type="button" class="adt-close" aria-label="Close Agent Decision Terminal">×</button>
    </div>
    <div class="adt-body"></div>
  `;

  launcher.addEventListener("click", () => {
    if (open) closePanel();
    else openPanel();
  });
  panel.querySelector(".adt-close")?.addEventListener("click", closePanel);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && open) closePanel();
  });
  // Re-scope the terminal to the active case whenever the workspace context
  // may have changed. Stale state from a previous case is cleared immediately
  // and streams are re-armed only for the active investigation.
  const resyncScope = () => {
    const invId = currentInvestigationId();
    const caseId = workspaceActiveCaseId();
    const changed = invId !== investigationId;
    // ERIE is case-scoped, not investigation-scoped: a case switch that
    // happens before an investigation exists must still clear stale ERIE
    // records and reload for the active case. A late result from the
    // previous case is ignored by the load's own stale guard.
    const caseChanged = Boolean(caseId) && caseId !== erieCaseId;
    if (changed || caseChanged) {
      stopStreams();
      investigationId = invId;
      window.__adtData = null;
    }
    if (open && (changed || caseChanged || !window.__adtData)) startStreams();
    if (open && (changed || caseChanged) && typeof window.__sherlockRequestCognitionRefresh === "function") {
      // Case switch: refetch the authoritative projection for the new case so
      // a stale previous-case projection can never drive CURRENT STATE. The
      // readiness module itself ignores stale async results from another case.
      window.__sherlockRequestCognitionRefresh()
        .then(() => { if (open) render(); })
        .catch((err) => console.error("[sherlock] cognition refresh failed", err));
    }
    else render();
  };

  window.addEventListener("sherlock:workspace-reset", () => {
    closePanel();
    investigationId = null;
    window.__adtData = null;
  });
  window.addEventListener("sherlock:investigation-change", () => {
    syncAuthVisibility();
    resyncScope();
  });
  window.addEventListener("sherlock:cognition-readiness", () => {
    // CURRENT STATE follows the authoritative readiness projection live —
    // no reopening required when cognition transitions BUILDING -> READY.
    render();
  });
  window.addEventListener("sherlock:context-change", () => {
    syncAuthVisibility();
    resyncScope();
  });
  document.addEventListener("click", (event) => {
    if (!open) return;
    // A click target that was detached mid-interaction (e.g. a filter button
    // removed by its own re-render) was inside the panel — never an outside
    // click that should close it.
    if (!event.target.isConnected) return;
    if (event.target.closest("#agent-decisions-terminal, #agent-decisions-launcher")) return;
    if (event.target.closest("#global-sherlock-dock, #global-sherlock-launcher")) return;
    closePanel();
  });

  const bodyObserver = new MutationObserver(syncAuthVisibility);
  bodyObserver.observe(document.body, { attributes: true, attributeFilter: ["class"] });

  const sidebar = document.getElementById("sherlock-nav");
  const ingest = document.getElementById("nav-ingest");
  if (sidebar && ingest && ingest.nextSibling) {
    sidebar.insertBefore(launcher, ingest.nextSibling);
  } else {
    document.body.append(launcher);
  }
  document.body.append(panel);
  restorePanelPosition();
  makeHeaderDraggable(panel);
  window.addEventListener("resize", clampPanelPosition);
  syncAuthVisibility();
  return true;
}

export function initAgentDecisionTerminal() {
  if (initialized) return;
  initialized = true;
  if (mount()) return;
  mountObserver = new MutationObserver(() => {
    mountObserver?.disconnect();
    mountObserver = null;
    mount();
  });
  mountObserver.observe(document.body, { childList: true, subtree: true });
}
