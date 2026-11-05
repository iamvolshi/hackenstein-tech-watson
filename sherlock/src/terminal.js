/* ============================================
   SHERLOCK — Specialist Terminal Surface
   OCME Modernization — July 2026
   ============================================ */

import { specialistIdentity } from "./specialistIdentity.js";
import { buildStudyEvents, filterStudyEvents } from "./studyModel.js";
import { toMillis } from "./investigationTimelineModel.js";
import { formatRelativeTime } from "./workspacePresentationModel.js";
import { getCategoryMeta } from "./investigationTimelineModel.js";

function el(tag, className, text) { const node = document.createElement(tag); if (className) node.className = className; if (text !== undefined && text !== null) node.textContent = text; return node; }

export function createTerminal({ root }) {
  let currentSpecialist = null;
  let currentData = null;

  function open(specialistId, data) {
    currentSpecialist = specialistId;
    currentData = data;
    render();
  }

  function isSherlock() {
    const id = (currentSpecialist || "").toLowerCase();
    return id === "sherlock";
  }

  function getEventCategoryMeta(event) {
    return getCategoryMeta(event.category);
  }

  function formatTimestamp(timestamp) {
    if (!timestamp) return "";
    const ms = toMillis(timestamp);
    if (!ms) return "";
    return new Date(ms).toLocaleString([], {
      month: "short", day: "numeric",
      hour: "2-digit", minute: "2-digit"
    });
  }

  function render() {
    if (!root) return;
    root.replaceChildren();

    const identity = specialistIdentity(currentSpecialist);
    const specColor = identity.color || "#7a8a9e";
    const inv = currentData?.investigation || {};
    const invTitle = inv.title || inv.question || "";
    const allEvents = currentData ? buildStudyEvents(currentData) : [];

    // Filter events for this specialist (or all SHERLOCK/system events for sherlock)
    const specEvents = allEvents.filter((ev) => {
      if (isSherlock()) {
        const a = (ev.specialist || "").toLowerCase();
        return a === "sherlock" || a === "" || !ev.specialist;
      }
      return (ev.specialist || "").toLowerCase() === (currentSpecialist || "").toLowerCase();
    }).sort((a, b) => toMillis(b.timestamp) - toMillis(a.timestamp));

    // Extract specialist-specific findings, contradictions, questions
    const specFindings = (currentData?.findings || []).filter((f) => {
      const fa = (f.agent || "").toLowerCase();
      return fa === (currentSpecialist || "").toLowerCase() || fa === identity.agentId;
    });

    const specAssignments = (currentData?.assignments || []).filter((a) => {
      const aa = (a.agent || "").toLowerCase();
      return aa === (currentSpecialist || "").toLowerCase() || aa === identity.agentId;
    });

    const specQuestions = (currentData?.questions || []).filter((q) => {
      return q.specialist === currentSpecialist || q.agent === currentSpecialist;
    });

    const specDecisions = (currentData?.decisions || []).filter((d) => {
      const da = (d.agent || "").toLowerCase();
      return da === (currentSpecialist || "").toLowerCase() || da === identity.agentId;
    });

    // Contradictions from challenge sessions/queue
    const specContradictions = [
      ...(currentData?.challengeSessions || []),
      ...(currentData?.challengeQueue || [])
    ];

    const view = el("div", "terminal-view");

    // ─── Header ───
    const header = el("div", "terminal-header");
    const headerLeft = el("div", "terminal-header-left");

    const specBadge = el("div", "terminal-spec-badge");
    specBadge.style.setProperty("--spec-color", specColor);
    specBadge.innerHTML = `<i class="${identity.icon}"></i>`;
    headerLeft.append(specBadge);

    const specInfo = el("div", "terminal-spec-info");
    specInfo.append(el("span", "terminal-spec-name", identity.displayName));
    specInfo.append(el("span", "terminal-spec-role", identity.roleTitle));
    headerLeft.append(specInfo);

    const headerRight = el("div", "terminal-header-right");
    if (invTitle) {
      const invLabel = el("span", "terminal-inv-label", invTitle);
      headerRight.append(invLabel);
    }
    if (inv.status || inv.progressivePhase) {
      const phase = inv.progressivePhase || inv.status;
      headerRight.append(el("span", "terminal-inv-phase", phase));
    }
    header.append(headerLeft, headerRight);
    view.append(header);

    // ─── Body ───
    const body = el("div", "terminal-body");

    // Description row
    const descRow = el("div", "terminal-desc-row");
    descRow.append(el("p", "terminal-desc", identity.description));
    if (specEvents.length > 0) {
      descRow.append(el("span", "terminal-event-count", `${specEvents.length} event(s)`));
    }
    body.append(descRow);

    // ─── Assignment Summary ───
    if (specAssignments.length > 0) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Assignments");
      const sectionTitle = el("h3", "terminal-section-title", "Assignments");
      section.append(sectionTitle);

      specAssignments.forEach((a) => {
        const row = el("div", "terminal-assignment-row");
        row.style.setProperty("--spec-color", specColor);
        row.dataset.assignmentId = a.id || a.assignmentId || "";

        const headerInfo = el("div", "terminal-assignment-header");
        headerInfo.append(el("span", "terminal-assignment-type", a.type || a.taskType || "Assignment"));
        if (a.status) {
          headerInfo.append(el("span", "terminal-assignment-status", a.status));
        }
        row.append(headerInfo);

        if (a.createdAt || a.updatedAt) {
          const timeInfo = el("div", "terminal-assignment-time");
          const created = a.createdAt ? formatTimestamp(a.createdAt) : "";
          const updated = a.updatedAt ? formatTimestamp(a.updatedAt) : "";
          if (created) timeInfo.append(el("span", "terminal-meta-item", `Created: ${created}`));
          if (updated) timeInfo.append(el("span", "terminal-meta-item", `Updated: ${updated}`));
          row.append(timeInfo);
        }

        // Duration
        const started = a.startedAt || a.createdAt;
        const completed = a.completedAt || a.updatedAt;
        if (started && completed) {
          const duration = Math.max(0, toMillis(completed) - toMillis(started));
          const durSec = Math.floor(duration / 1000);
          const durStr = durSec >= 60 ? `${Math.floor(durSec / 60)}m ${durSec % 60}s` : `${durSec}s`;
          row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Duration: ${durStr}`)));
        }

        if (a.attempts || a.retryCount) {
          row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Attempts: ${a.attempts || a.retryCount}`)));
        }

        // Evidence links
        const evIds = a.evidenceIds || a.artifactIds || [];
        if (evIds.length > 0) {
          const evRow = el("div", "terminal-evidence-row");
          evIds.slice(0, 5).forEach((eid) => {
            const evBtn = el("button", "terminal-evidence-link");
            evBtn.setAttribute("data-open-evidence-id", eid);
            evBtn.textContent = `Evidence: ${eid.slice(0, 12)}…`;
            evRow.append(evBtn);
          });
          row.append(evRow);
        }
        section.append(row);
      });
      body.append(section);
    } else if (!isSherlock()) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Assignments");
      const sectionTitle = el("h3", "terminal-section-title", "Assignments");
      const empty = el("div", "terminal-empty");
      empty.textContent = "No assignment records available for this specialist.";
      section.append(sectionTitle, empty);
      body.append(section);
    }

    // ─── Operational Record ───
    if (specEvents.length > 0) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Operational record");
      const sectionTitle = el("h3", "terminal-section-title", "Operational Record");
      section.append(sectionTitle);

      const record = el("div", "terminal-record");
      specEvents.slice(0, 50).forEach((ev, idx) => {
        const row = el("div", "terminal-record-row");
        const catMeta = getEventCategoryMeta(ev);
        const time = formatTimestamp(ev.timestamp);

        // Time + type badge
        const rowHeader = el("div", "terminal-record-header");
        rowHeader.append(el("time", "terminal-record-time", time || "—"));
        const typeBadge = el("span", `terminal-record-badge terminal-record-badge--${catMeta.variant}`, ev.category || "event");
        rowHeader.append(typeBadge);
        row.append(rowHeader);

        // Title + message
        const titleEl = el("div", "terminal-record-title", ev.title || "Event");
        row.append(titleEl);
        if (ev.message) {
          row.append(el("div", "terminal-record-msg", ev.message));
        }

        // Status
        if (ev.status) {
          row.append(el("span", `terminal-record-status terminal-record-status--${catMeta.variant}`, ev.status));
        }

        // Evidence links from technical
        if (ev.technical) {
          const evIds = ev.technical.evidenceIds || ev.technical.artifactIds || [];
          if (evIds.length > 0) {
            const evRow = el("div", "terminal-evidence-row");
            evIds.slice(0, 3).forEach((eid) => {
              const evBtn = el("button", "terminal-evidence-link");
              evBtn.setAttribute("data-open-evidence-id", eid);
              evBtn.textContent = `Evidence: ${eid.slice(0, 12)}…`;
              evRow.append(evBtn);
            });
            row.append(evRow);
          }
        }
        record.append(row);
      });
      section.append(record);
      body.append(section);
    }

    // ─── Findings ───
    if (specFindings.length > 0) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Findings");
      const sectionTitle = el("h3", "terminal-section-title", `Findings (${specFindings.length})`);
      section.append(sectionTitle);

      specFindings.forEach((f) => {
        const row = el("div", "terminal-finding-row");
        row.style.setProperty("--spec-color", specColor);
        row.dataset.findingId = f.id || "";

        const text = f.summary || f.statement || f.message || "";
        row.append(el("div", "terminal-finding-text", text));

        const metaRow = el("div", "terminal-meta-row");
        if (f.createdAt) metaRow.append(el("span", "terminal-meta-item", formatTimestamp(f.createdAt)));
        if (f.confidence != null) metaRow.append(el("span", "terminal-meta-item", `Confidence: ${f.confidence}`));
        if (f.status) metaRow.append(el("span", `terminal-record-status terminal-record-status--verified`, f.status));
        if (metaRow.children.length) row.append(metaRow);

        // Evidence links
        const evIds = f.evidenceIds || f.artifactIds || [];
        if (evIds.length > 0) {
          const evRow = el("div", "terminal-evidence-row");
          evIds.slice(0, 5).forEach((eid) => {
            const evBtn = el("button", "terminal-evidence-link");
            evBtn.setAttribute("data-open-evidence-id", eid);
            evBtn.textContent = `Evidence: ${eid.slice(0, 12)}…`;
            evRow.append(evBtn);
          });
          row.append(evRow);
        }
        section.append(row);
      });
      body.append(section);
    }

    // ─── Contradictions ───
    if (specContradictions.length > 0) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Contradictions");
      const sectionTitle = el("h3", "terminal-section-title", `Contradictions (${specContradictions.length})`);
      section.append(sectionTitle);

      specContradictions.forEach((c) => {
        const row = el("div", "terminal-contradiction-row");
        const r = c.result || {};
        const passed = r.passed;

        const statusText = passed ? "Passed" : c.status || c.challengeStatus || "Open";
        const badge = el("span", `terminal-record-status terminal-record-status--${passed ? "verified" : "contradiction"}`, `Challenge: ${statusText}`);
        row.append(badge);

        const statement = c.statement || r.statement || "";
        if (statement) row.append(el("div", "terminal-finding-text", statement));

        const metaRow = el("div", "terminal-meta-row");
        if (c.createdAt) metaRow.append(el("span", "terminal-meta-item", formatTimestamp(c.createdAt)));
        if (r.hypothesisCount != null) metaRow.append(el("span", "terminal-meta-item", `Hypotheses: ${r.hypothesisCount}`));
        if (r.assumptionCount != null) metaRow.append(el("span", "terminal-meta-item", `Assumptions: ${r.assumptionCount}`));
        if (c.priority != null) metaRow.append(el("span", "terminal-meta-item", `Priority: ${c.priority}`));
        if (metaRow.children.length) row.append(metaRow);

        if (c.claimId) {
          row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Claim: ${c.claimId}`)));
        }
        section.append(row);
      });
      body.append(section);
    }

    // ─── Questions ───
    if (specQuestions.length > 0) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Questions");
      const sectionTitle = el("h3", "terminal-section-title", `Questions (${specQuestions.length})`);
      section.append(sectionTitle);

      specQuestions.forEach((q) => {
        const row = el("div", "terminal-question-row");
        const qText = q.question || q.text || "";
        row.append(el("div", "terminal-finding-text", qText));

        const metaRow = el("div", "terminal-meta-row");
        if (q.createdAt) metaRow.append(el("span", "terminal-meta-item", formatTimestamp(q.createdAt)));
        if (q.status) metaRow.append(el("span", `terminal-record-status terminal-record-status--${q.status === "answered" ? "verified" : "info"}`, q.status));
        if (q.depth != null) metaRow.append(el("span", "terminal-meta-item", `Depth: ${q.depth}`));
        if (q.category) metaRow.append(el("span", "terminal-meta-item", `Category: ${q.category}`));
        if (metaRow.children.length) row.append(metaRow);
        section.append(row);
      });
      body.append(section);
    }

    // ─── Decisions ───
    if (specDecisions.length > 0) {
      const section = el("section", "terminal-section");
      section.setAttribute("aria-label", "Decisions");
      const sectionTitle = el("h3", "terminal-section-title", `Decisions (${specDecisions.length})`);
      section.append(sectionTitle);

      specDecisions.forEach((d) => {
        const row = el("div", "terminal-decision-row");
        row.append(el("div", "terminal-finding-text", d.summary || d.decision || ""));

        const metaRow = el("div", "terminal-meta-row");
        if (d.createdAt) metaRow.append(el("span", "terminal-meta-item", formatTimestamp(d.createdAt)));
        if (d.reasonCodes?.length) metaRow.append(el("span", "terminal-meta-item", `Reasons: ${d.reasonCodes.join(", ")}`));
        if (metaRow.children.length) row.append(metaRow);

        const evIds = d.evidenceIds || d.artifactIds || [];
        if (evIds.length > 0) {
          const evRow = el("div", "terminal-evidence-row");
          evIds.slice(0, 3).forEach((eid) => {
            const evBtn = el("button", "terminal-evidence-link");
            evBtn.setAttribute("data-open-evidence-id", eid);
            evBtn.textContent = `Evidence: ${eid.slice(0, 12)}…`;
            evRow.append(evBtn);
          });
          row.append(evRow);
        }
        section.append(row);
      });
      body.append(section);
    }

    // ─── SHERLOCK: Synthesis ───
    if (isSherlock()) {
      const section = el("section", "terminal-section terminal-section--sherlock");
      section.setAttribute("aria-label", "Synthesis");
      const sectionTitle = el("h3", "terminal-section-title", "Synthesis & Conclusion");
      section.append(sectionTitle);

      const synthesis = currentData?.synthesis;
      if (synthesis) {
        const row = el("div", "terminal-synthesis-row");
        if (synthesis.summary) row.append(el("div", "terminal-finding-text", synthesis.summary));
        if (synthesis.status) row.append(el("span", `terminal-record-status terminal-record-status--${synthesis.status === "complete" ? "verified" : "info"}`, synthesis.status));
        if (synthesis.createdAt || synthesis.updatedAt) {
          const synthTime = synthesis.updatedAt || synthesis.createdAt;
          row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Last updated: ${formatTimestamp(synthTime)}`)));
        }
        if (synthesis.provider) row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Provider: ${synthesis.provider}`)));
        if (synthesis.model) row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Model: ${synthesis.model}`)));
        section.append(row);
      }

      // Investigation completion
      if (inv.completedAt && inv.status) {
        const row = el("div", "terminal-synthesis-row");
        row.append(el("div", "terminal-finding-text", inv.status === "complete" ? "Investigation completed." : `Investigation status: ${inv.status}`));
        row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Completed: ${formatTimestamp(inv.completedAt)}`)));
        section.append(row);
      }

      // Unresolved questions across whole investigation
      const unresolved = (currentData?.questions || []).filter((q) => q.status !== "answered");
      if (unresolved.length > 0) {
        section.append(el("div", "terminal-section-subtitle", `Unresolved Questions (${unresolved.length})`));
        unresolved.slice(0, 10).forEach((q) => {
          const row = el("div", "terminal-question-row");
          row.append(el("div", "terminal-finding-text", q.question || q.text || ""));
          if (q.depth != null) row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Depth: ${q.depth}`)));
          section.append(row);
        });
      }

      // Session metrics
      const session = currentData?.session;
      if (session) {
        section.append(el("div", "terminal-section-subtitle", "Investigation Session"));
        const row = el("div", "terminal-synthesis-row");
        row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Findings: ${session.totalFindings || 0}`)));
        row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Claims: ${session.totalClaims || 0}`)));
        if (session.totalCostUsd != null) {
          row.append(el("div", "terminal-meta-row", el("span", "terminal-meta-item", `Cost: $${session.totalCostUsd.toFixed(4)}`)));
        }
        section.append(row);
      }

      if (!synthesis && !inv.completedAt && !session) {
        const empty = el("div", "terminal-empty");
        empty.textContent = "No synthesis available yet for this investigation.";
        section.append(empty);
      }
      body.append(section);
    }

    // ─── Technical Detail ───
    const techSection = el("section", "terminal-section");
    techSection.setAttribute("aria-label", "Technical details");
    const techTitle = el("h3", "terminal-section-title", "Technical Details");
    techSection.append(techTitle);

    const techGrid = el("div", "terminal-tech-grid");
    let hasTech = false;

    // Agent info
    techGrid.append(buildTechRow("Specialist ID", identity.agentId));
    hasTech = true;

    if (specEvents.length > 0) {
      techGrid.append(buildTechRow("Events", String(specEvents.length)));
      hasTech = true;
    }
    if (specFindings.length > 0) {
      techGrid.append(buildTechRow("Findings", String(specFindings.length)));
      hasTech = true;
    }
    if (specAssignments.length > 0) {
      techGrid.append(buildTechRow("Assignments", String(specAssignments.length)));
      hasTech = true;
    }
    if (specContradictions.length > 0) {
      techGrid.append(buildTechRow("Contradictions", String(specContradictions.length)));
      hasTech = true;
    }
    if (specQuestions.length > 0) {
      techGrid.append(buildTechRow("Questions", String(specQuestions.length)));
      hasTech = true;
    }
    if (specDecisions.length > 0) {
      techGrid.append(buildTechRow("Decisions", String(specDecisions.length)));
      hasTech = true;
    }

    // LLM calls count
    const specLlmCalls = (currentData?.llmCalls || []).filter((c) => {
      const sa = (c.specialist || "").toLowerCase();
      return sa === (currentSpecialist || "").toLowerCase() || sa === identity.agentId;
    });
    if (specLlmCalls.length > 0) {
      techGrid.append(buildTechRow("LLM Requests", String(specLlmCalls.length)));
      const totalCost = specLlmCalls.reduce((sum, c) => sum + (c.estimatedCostUsd || 0), 0);
      if (totalCost > 0) techGrid.append(buildTechRow("LLM Cost", `$${totalCost.toFixed(4)}`));
      hasTech = true;
    }

    if (hasTech) techSection.append(techGrid);
    body.append(techSection);

    view.append(body);
    root.append(view);
  }

  function buildTechRow(label, value) {
    const row = el("div", "terminal-tech-row");
    row.append(el("span", "terminal-tech-label", label));
    row.append(el("span", "terminal-tech-value", String(value)));
    return row;
  }

  function close() {
    currentSpecialist = null;
    currentData = null;
    if (root) root.replaceChildren();
  }

  return { open, close };
}
