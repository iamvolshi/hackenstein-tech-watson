/* ============================================
   SHERLOCK — Investigation Reports & Materialization
   OCME Modernization (Phase II / Sprint 1.5) — July 2026
   ============================================ */

import { collection, doc, getDoc, getDocs, onSnapshot, orderBy, query, where, limit } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { getFunctions, httpsCallable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js";
import { auth, db } from "./firebaseClient.js";
import { completedReports, reportDeepLink, shouldNotify, unreadReportCount } from "./investigationNotificationsModel.js";
import { SkeletonCard, StatusBadge, EmptyState } from "./componentLibrary.js";
import { PREMIUM_CHECKOUT_RETURN_KEY, premiumCheckoutReturnIntent, WATSON_CHECKOUT_RETURN_KEY, watsonCheckoutReturnIntent } from "./checkoutReturnModel.js";
import {
  REPORT_STATES,
  getReportLifecycleState,
  getAvailableReportSections,
  formatConfidenceSummary,
  formatEvidenceQuality,
  formatCitations
} from "./reportMaterializationModel.js";
import { buildInvestigationGraph, resetGraphState } from "./investigationGraph.js";
import { createGraphService } from "./investigationGraphService.js";
import { createTraceCache, buildConclusionTrace, buildFindingTrace, buildContradictionTrace, buildRecommendationTrace, graphHealthToUserSafe } from "./reasoningTraceModel.js";
import { switchToWorkspace, switchToTab } from "./navigation.js";
import { watsonStageLabel, watsonElapsedLabel, watsonLastUpdateLabel, watsonIsStale } from "./watsonGenerationModel.js";
import { saveWatsonPdf } from "./watsonPdfExport.js";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function escapeHtml(str) {
  if (str == null) return "";
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function msToDuration(ms) {
  if (!ms || ms < 0) return null;
  const days = Math.floor(ms / 86400000);
  const hours = Math.floor((ms % 86400000) / 3600000);
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h`;
  return "< 1h";
}

function safeReportId(item) {
  if (!item) return "unknown";
  var raw = item.id || item.label || String(Math.random());
  return String(raw).replace(/[^a-zA-Z0-9_-]/g, "_");
}

function createReportTrace(svc, itemType, itemId) {
  if (itemType === "conclusion") return buildConclusionTrace(svc, itemId || "conclusion:structured");
  if (itemType === "finding") return buildFindingTrace(svc, itemId);
  if (itemType === "contradiction") return buildContradictionTrace(svc, itemId);
  if (itemType === "recommendation") return buildRecommendationTrace(svc, itemId);
  return null;
}

function appendReportTraceRegion(parentEl, svc, itemType, itemId, ariaLabel) {
  var trace = createReportTrace(svc, itemType, itemId);
  var regionId = "report-trace-" + safeReportId({ id: itemId || itemType });
  var btn = el("button", "report-trace-btn");
  btn.type = "button";
  btn.setAttribute("aria-expanded", "false");
  btn.setAttribute("aria-controls", regionId);
  btn.textContent = "Reasoning trace";
  btn.addEventListener("click", function() {
    var expanded = btn.getAttribute("aria-expanded") === "true";
    btn.setAttribute("aria-expanded", String(!expanded));
    region.hidden = expanded;
  });
  var region = el("div", "report-trace-region");
  region.id = regionId;
  region.setAttribute("role", "region");
  region.setAttribute("aria-label", ariaLabel || "Reasoning trace");
  region.hidden = true;
  if (!trace || !trace.pathAvailable) {
    region.append(el("p", "report-trace-unavailable", "Reasoning path unavailable."));
    if (trace && trace.subject && trace.subject.label && trace.subject.label.indexOf("Legacy") !== -1) {
      region.append(el("p", "report-trace-fallback", "Preserved from an earlier synthesis format."));
    }
    parentEl.append(btn, region);
    return;
  }
  var rows = buildReportTraceRows(trace, svc);
  rows.forEach(function(r) { region.append(r); });
  parentEl.append(btn, region);
}

function buildReportTraceRows(trace, svc) {
  var rows = [];
  if (trace.findings && trace.findings.length > 0) {
    rows.push(makeTraceRow("Derived from", trace.findings.length + " finding" + (trace.findings.length !== 1 ? "s" : "")));
  }
  if (trace.supportingEvidence && trace.supportingEvidence.length > 0) {
    var items = trace.supportingEvidence.map(function(ev) {
      var label = ev.label || ev.id || "Evidence";
      return el("span", "report-trace-ev-item", label.slice(0, 60));
    });
    var wrapper = el("div", "report-trace-ev-list");
    items.forEach(function(item) { wrapper.append(item); });
    rows.push(makeTraceRow("Supporting evidence", null, wrapper));
  }
  if (trace.conflictingEvidence && trace.conflictingEvidence.length > 0) {
    var citems = trace.conflictingEvidence.map(function(ev) {
      var label = ev.label || ev.id || "Evidence";
      return el("span", "report-trace-ev-item report-trace-ev-item--conflict", label.slice(0, 60));
    });
    var cwrapper = el("div", "report-trace-ev-list");
    citems.forEach(function(item) { cwrapper.append(item); });
    rows.push(makeTraceRow("Challenged by", null, cwrapper));
  }
  if (trace.specialists && trace.specialists.length > 0) {
    var specNames = trace.specialists.map(function(s) { return s.label || s.id; }).join(", ");
    rows.push(makeTraceRow("Produced by", specNames));
  }
  if (trace.specialist) {
    rows.push(makeTraceRow("Produced by", trace.specialist.label || trace.specialist.id));
  }
  if (trace.recommendations && trace.recommendations.length > 0) {
    rows.push(makeTraceRow("Related recommendations", trace.recommendations.length + " recommendation" + (trace.recommendations.length !== 1 ? "s" : "")));
  }
  if (trace.unresolvedQuestions && trace.unresolvedQuestions.length > 0) {
    rows.push(makeTraceRow("Open questions", trace.unresolvedQuestions.length + " question" + (trace.unresolvedQuestions.length !== 1 ? "s" : "")));
  }
  if (trace.basis && trace.basis !== "unknown") {
    rows.push(makeTraceRow("Based on", trace.basis.charAt(0).toUpperCase() + trace.basis.slice(1)));
  }
  return rows;
}

function makeTraceRow(label, value, contentEl) {
  var row = el("div", "report-trace-row");
  var labelEl = el("span", "report-trace-label", label);
  row.append(labelEl);
  if (contentEl) {
    row.append(contentEl);
  } else {
    row.append(el("span", "report-trace-value", String(value || "")));
  }
  return row;
}

export function createInvestigationNotifications({ root, navButton, activateReports, openEvidence, getCaseId, getProjectId }) {
  const state = {
    user: null,
    reports: [],
    preferences: { browserEnabled: false, emailEnabled: false },
    seenEvents: new Set(),
    initialized: false,
    unsubscribe: null,
    selectedId: null,
    message: "Sign in to view reports.",
    tier: "free",
    premiumCheckoutInProgress: false,
    tierUnsubscribe: null,
    watsonEntitlement: null,
    watsonCheckoutInProgress: false,
    watsonEntitlementUnsubscribe: null,
    watsonGeneration: null,
    watsonGenerationUnsubscribe: null,
    watsonExport: null,
    watsonExportUnsubscribe: null,
    watsonReport: null,
    watsonReportError: null
  };

  const call = (name, data = {}) => httpsCallable(getFunctions(), name)(data);
  let reportUnsubscribe = null;

  function updateBadge() {
    if (!navButton) return;
    let badge = navButton.querySelector(".reports-badge");
    const count = unreadReportCount(state.reports);
    if (!badge) { badge = el("span", "reports-badge"); navButton.append(badge); }
    badge.textContent = count ? String(count) : "";
    badge.classList.toggle("hidden", count === 0);
    navButton.setAttribute("aria-label", count ? `Reports, ${count} new` : "Reports");
  }

  async function openReport(id) {
    state.selectedId = id;
    activateReports?.();
    await call("markInvestigationReportViewed", { investigationId: id }).catch(() => {});
    render();
    window.dispatchEvent(new CustomEvent("sherlock:reports-updated", { detail: { reports: state.reports } }));
  }

  async function notifyForeground(report) {
    if (!shouldNotify({ previousEventIds: state.seenEvents, report, browserEnabled: state.preferences.browserEnabled, permission: window.Notification?.permission })) return;
    state.seenEvents.add(report.completionNotification.eventId);
    const notification = new Notification("SHERLOCK Investigation Complete", { body: `${report.title || report.question || "Your report"} is ready.`, tag: report.completionNotification.eventId });
    notification.onclick = () => { window.focus(); openReport(report.id); notification.close(); };
  }

  async function renderReport(host, report) {
    host.replaceChildren();

    const loadSkeleton = el("div", "dossier-loading");
    loadSkeleton.append(el("p", "dossier-loading-text", "Retrieving report synthesis from investigation vault\u2026"));
    loadSkeleton.append(SkeletonCard(3));
    host.append(loadSkeleton);

    const synthesisSnapshot = await getDoc(doc(db, "investigations", report.id, "synthesis", "latest"));
    if (state.selectedId !== report.id) return;

    host.replaceChildren();
    const synthesis = synthesisSnapshot.exists() ? synthesisSnapshot.data() : null;
    const lifecycle = getReportLifecycleState(report, synthesis);
    const sections = getAvailableReportSections(synthesis);
    const evidenceQuality = formatEvidenceQuality(synthesis?.evidenceQuality, synthesis?.evidenceQualityLabel);
    const confidenceInfo = formatConfidenceSummary(synthesis?.confidence, evidenceQuality);

    // Build graph service once for trace construction
    var reportSvc = null;
    if (synthesis) {
      resetGraphState();
      var graph = buildInvestigationGraph(synthesis, []);
      reportSvc = createGraphService(graph);
    }

    // Container
    const dossier = el("div", "dossier");

    // Top bar (back + actions)
    const toolbar = el("div", "dossier-toolbar");
    const backBtn = el("button", "dossier-back-btn");
    backBtn.type = "button";
    backBtn.innerHTML = `<i class="fa-solid fa-arrow-left"></i> All Reports`;
    backBtn.addEventListener("click", () => { state.selectedId = null; render(); });
    const toolbarActions = el("div", "dossier-toolbar-actions");
    const obsLink = el("a", "dossier-toolbar-link");
    obsLink.href = `/app?view=observatory&investigation=${encodeURIComponent(report.id)}`;
    obsLink.innerHTML = `<i class="fa-solid fa-chart-line"></i> Open in Observatory`;
    toolbarActions.append(obsLink);
    toolbar.append(backBtn, toolbarActions);
    dossier.append(toolbar);

    // Header
    const header = el("header", "dossier-header");
    const headerPrimary = el("div", "dossier-header-primary");
    const invTitle = el("h1", "dossier-title", report.title || report.question || "Investigation Report");
    const statusBadge = el("span", `dossier-badge dossier-badge--${lifecycle.variant}`);
    statusBadge.innerHTML = `<i class="${lifecycle.icon}"></i> ${lifecycle.label}`;
    headerPrimary.append(invTitle, statusBadge);
    header.append(headerPrimary);

    const headerMeta = el("div", "dossier-header-meta");
    if (synthesis?.createdAt || report.completedAt) {
      const ts = synthesis?.createdAt || report.completedAt;
      const d = new Date(typeof ts.toMillis === "function" ? ts.toMillis() : ts);
      const dateItem = el("span", "dossier-meta-item");
      dateItem.innerHTML = `<i class="fa-regular fa-calendar"></i> Completed ${d.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}`;
      headerMeta.append(dateItem);
      const duration = report.createdAt ? msToDuration(d - new Date(typeof report.createdAt.toMillis === "function" ? report.createdAt.toMillis() : report.createdAt)) : null;
      if (duration) {
        const durItem = el("span", "dossier-meta-item");
        durItem.innerHTML = `<i class="fa-regular fa-clock"></i> ${duration}`;
        headerMeta.append(durItem);
      }
    }
    if (confidenceInfo.text !== "Unrated") {
      headerMeta.append(el("span", `dossier-meta-item dossier-confidence dossier-confidence--${confidenceInfo.level}`, confidenceInfo.text));
    }
    header.append(headerMeta);
    dossier.append(header);

    // Body (TOC + sections)
    const body = el("div", "dossier-body");

    // TOC
    const toc = el("nav", "dossier-toc");
    toc.append(el("h3", "dossier-toc-title", "Contents"));
    const tocList = el("div", "dossier-toc-list");
    sections.forEach((sec) => {
      const item = el(sec.available ? "a" : "span", `dossier-toc-item${sec.available ? "" : " dossier-toc-item--pending"}`);
      if (sec.available) { item.href = `#sec-${sec.id}`; item.setAttribute("role", "link"); }
      item.innerHTML = `<i class="${sec.icon}"></i> ${sec.title} <span class="dossier-toc-count">${sec.available ? sec.count : "Pending"}</span>`;
      tocList.append(item);
    });
    toc.append(tocList);
    body.append(toc);

    // Sections feed
    const feed = el("div", "dossier-feed");

    if (!synthesis) {
      feed.append(EmptyState({ title: "Synthesis in Progress", description: "SHERLOCK has finished compiling evidence and is currently synthesizing the final report sections.", icon: "fa-solid fa-brain" }));
      body.append(feed);
      dossier.append(body);
      host.append(dossier);
      return;
    }

    // Render each section
    sections.forEach((sec, idx) => {
      if (!sec.available) return;

      const article = el("article", `dossier-sec dossier-sec--${sec.id}`);
      article.id = `sec-${sec.id}`;

      const secHeader = el("header", "dossier-sec-header");
      secHeader.innerHTML = `<i class="${sec.icon}"></i> <h2 class="dossier-sec-title">${sec.title}</h2>`;
      article.append(secHeader);

      if (sec.id === "summary") {
        const bodyEl = el("div", "dossier-sec-body dossier-summary-body");
        bodyEl.append(el("p", "dossier-summary-text", sec.items[0]));
        article.append(bodyEl);
      } else if (sec.id === "conclusion") {
        const conclusionBox = el("div", "dossier-conclusion-box");
        const pill = el("span", "dossier-conclusion-pill", "Grounded Conclusion");
        const p = el("p", "dossier-conclusion-text", sec.items[0]);
        conclusionBox.append(pill, p);
        article.append(conclusionBox);
        if (reportSvc) {
          appendReportTraceRegion(article, reportSvc, "conclusion", "conclusion:structured", "Reasoning trace for conclusion");
        }
      } else if (sec.id === "confidence") {
        const cBox = el("div", `dossier-confidence-box dossier-confidence-box--${confidenceInfo.level}`);
        cBox.innerHTML = `<span class="dossier-confidence-label">${confidenceInfo.text}</span>`;
        article.append(cBox);
      } else {
        const list = el("div", "dossier-item-list");
        sec.items.forEach((itemText, itemIdx) => {
          const itemEl = el("div", `dossier-item${sec.id === "contradictions" ? " dossier-item--contradiction" : ""}`);
          var provenanceFooter = '';
          var structuredItemId = null;
          if (sec.provenance && sec.id === "findings") {
            var structuredIdx = sec.provenance.items && sec.provenance.items[itemIdx];
            if (structuredIdx) {
              structuredItemId = structuredIdx.id || null;
              var counts = sec.provenance.evidenceCount ? sec.provenance.evidenceCount : null;
              if (counts) {
                var footerParts = [];
                if (counts.supporting) footerParts.push(counts.supporting + ' supporting');
                if (counts.conflicting) footerParts.push(counts.conflicting + ' conflicting');
                if (sec.provenance.sourceCount) footerParts.push(sec.provenance.sourceCount + ' specialist(s)');
                if (footerParts.length) provenanceFooter = ' <span class="dossier-provenance">' + footerParts.join(' · ') + '</span>';
              }
            }
          }
          if (sec.provenance && sec.id === "contradictions") {
            if (sec.provenance.unresolved > 0) provenanceFooter = ' <span class="dossier-provenance dossier-provenance--unresolved">' + sec.provenance.unresolved + ' unresolved</span>';
          }
          itemEl.innerHTML = '<i class="' + (sec.id === "contradictions" ? "fa-solid fa-circle-exclamation" : "fa-solid fa-chevron-right") + '"></i> <span>' + escapeHtml(String(itemText)) + '</span>' + provenanceFooter;
          list.append(itemEl);
          if (reportSvc && (sec.id === "findings" || sec.id === "contradictions" || sec.id === "recommendations")) {
            var traceId = structuredItemId || (sec.id === "findings" ? "finding:structured:" + itemIdx : sec.id === "contradictions" ? "contradiction:structured:" + itemIdx : "recommendation:structured:" + itemIdx);
            appendReportTraceRegion(list, reportSvc, sec.id === "findings" ? "finding" : sec.id === "contradictions" ? "contradiction" : "recommendation", traceId, "Reasoning trace for " + sec.id.slice(0, -1));
          }
        });
        article.append(list);
      }

      feed.append(article);
    });

    // Investigation Timeline (derived from existing data)
    const timelineSec = el("article", "dossier-sec dossier-sec--timeline");
    timelineSec.id = "sec-timeline";
    timelineSec.innerHTML = `<header class="dossier-sec-header"><i class="fa-solid fa-timeline"></i> <h2 class="dossier-sec-title">Investigation Timeline</h2></header>`;
    const timelineBody = el("div", "dossier-timeline");
    const reportCreated = report.createdAt ? new Date(typeof report.createdAt.toMillis === "function" ? report.createdAt.toMillis() : report.createdAt) : null;
    const reportCompleted = report.completedAt ? new Date(typeof report.completedAt.toMillis === "function" ? report.completedAt.toMillis() : report.completedAt) : null;
    const synCreated = synthesis?.createdAt ? new Date(typeof synthesis.createdAt.toMillis === "function" ? synthesis.createdAt.toMillis() : synthesis.createdAt) : null;
    const tlEvents = [];
    if (reportCreated) tlEvents.push({ date: reportCreated, label: "Investigation Started", icon: "fa-solid fa-play", variant: "start" });
    if (synCreated && reportCreated && synCreated > reportCreated) tlEvents.push({ date: synCreated, label: "Synthesis Generated", icon: "fa-solid fa-brain", variant: "synthesis" });
    if (reportCompleted) tlEvents.push({ date: reportCompleted, label: "Investigation Complete", icon: "fa-solid fa-flag-checkered", variant: "complete" });
    tlEvents.forEach((ev, i) => {
      const node = el("div", `dossier-tl-node dossier-tl-node--${ev.variant}`);
      const dot = el("div", "dossier-tl-dot");
      const content = el("div", "dossier-tl-content");
      content.innerHTML = `<time class="dossier-tl-time">${ev.date.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" })}</time><span class="dossier-tl-label">${ev.label}</span>`;
      node.append(dot, content);
      timelineBody.append(node);
      if (i < tlEvents.length - 1) timelineBody.append(el("div", "dossier-tl-connector"));
    });
    if (tlEvents.length > 0) { timelineSec.append(timelineBody); feed.append(timelineSec); }

    // Appendix
    const appendixSec = el("article", "dossier-sec dossier-sec--appendix");
    appendixSec.id = "sec-appendix";
    appendixSec.innerHTML = `<header class="dossier-sec-header"><i class="fa-solid fa-paperclip"></i> <h2 class="dossier-sec-title">Appendix</h2></header>`;
    const appendixBody = el("div", "dossier-appendix");
    const metaFields = [
      { label: "Investigation ID", value: report.id },
      { label: "Case", value: report.title || "—" },
      { label: "Question", value: report.question || "—" },
      { label: "Status", value: report.status || "—" },
      { label: "Phase", value: report.progressivePhase || "—" },
      { label: "Synthesis Status", value: synthesis?.status || "—" },
      { label: "Completion Time", value: reportCompleted ? reportCompleted.toLocaleString() : "—" },
      { label: "Confidence", value: synthesis?.confidence || "—" },
      { label: "Evidence Quality", value: evidenceQuality || "—" },
      { label: "Report Version", value: synthesis?.id ? synthesis.id.slice(0, 8) : "—" }
    ];
    metaFields.forEach((f) => {
      const row = el("div", "dossier-appendix-row");
      row.innerHTML = `<dt>${f.label}</dt><dd>${escapeHtml(f.value)}</dd>`;
      appendixBody.append(row);
    });
    appendixSec.append(appendixBody);
    feed.append(appendixSec);

    // Premium sections (locked for free tier, unlocked for premium/admin)
    const premiumContent = buildPremiumContent(synthesis, report);
    if (premiumContent) premiumContent.forEach((el) => feed.append(el));

    body.append(feed);
    dossier.append(body);
    host.append(dossier);
  }

  function buildPremiumContent(synthesis, report) {
    if (!synthesis) return null;
    const isLocked = state.tier === "free";
    const parts = [];

    // Preview divider
    const divider = el("div", "preview-divider");
    divider.innerHTML = '<span class="preview-divider-line"></span><span class="preview-divider-label">End of Preview</span><span class="preview-divider-line"></span>';
    parts.push(divider);

    // Dynamic metrics from real investigation data
    const findings = synthesis.structuredFindings || [];
    const contradictions = synthesis.structuredContradictions || [];
    const recommendations = synthesis.structuredRecommendations || [];
    const keyFindings = synthesis.keyFindings || [];
    const metricDefs = [
      { label: "Artifacts Analyzed", value: synthesis.artifactCount || (findings.length > 0 ? findings.length : null) },
      { label: "Timeline Events", value: synthesis.timelineEventCount || null },
      { label: "Communication Threads", value: synthesis.communicationThreadCount || null },
      { label: "Key Findings", value: keyFindings.length > 0 ? keyFindings.length : (findings.length > 0 ? findings.length : null) },
      { label: "Contradictions Identified", value: contradictions.length > 0 ? contradictions.length : null },
      { label: "Evidence Relationships", value: synthesis.evidenceRelationshipCount || null },
      { label: "Provenance Citations", value: findings.reduce(function (sum, f) { return sum + (f.supportingEvidence ? f.supportingEvidence.length : 0) + (f.conflictingEvidence ? f.conflictingEvidence.length : 0); }, 0) || null }
    ];
    var validMetrics = metricDefs.filter(function (m) { return m.value !== null && m.value > 0; });
    if (validMetrics.length > 0) {
      var grid = el("div", "premium-metrics");
      validMetrics.forEach(function (m) {
        var card = el("div", "premium-metric");
        card.innerHTML = "<span class=\"premium-metric-value\">" + m.value + "</span><span class=\"premium-metric-label\">" + m.label + "</span>";
        grid.append(card);
      });
      parts.push(grid);
    }

    // Premium locked sections
    var lockedItems = [
      { id: "evidence", icon: "fa-solid fa-magnifying-glass", title: "Complete Evidence Analysis", desc: "Every artifact examined. Cross-source corroboration. Evidence confidence." },
      { id: "communication", icon: "fa-solid fa-comments", title: "Communication Analysis", desc: "Conversation flow. Participant behavior. Communication clusters. Relationship changes." },
      { id: "temporal", icon: "fa-solid fa-clock-rotate-left", title: "Temporal Reconstruction", desc: "Complete chronological reconstruction. Recovered sequences. Gap analysis." },
      { id: "contradictions", icon: "fa-solid fa-circle-exclamation", title: "Contradictions", desc: "Conflicting evidence. Inconsistencies. Alternative interpretations." },
      { id: "relationships", icon: "fa-solid fa-link", title: "Hidden Relationships", desc: "Connections discovered across sources. Previously unseen associations." },
      { id: "reasoning", icon: "fa-solid fa-microchip", title: "Investigative Reasoning", desc: "How SHERLOCK reached every conclusion. Supporting evidence chain. Reasoning replay." },
      { id: "questions", icon: "fa-solid fa-circle-question", title: "Outstanding Questions", desc: "Evidence gaps. Unknowns. Suggested next investigative steps." },
      { id: "export", icon: "fa-solid fa-download", title: "Professional Export Package", desc: "PDF. Evidence archive. Structured data. Replay package." }
    ];
    lockedItems.forEach(function (item) {
      var article = el("article", "dossier-sec" + (isLocked ? " dossier-sec--locked" : ""));
      article.id = "sec-premium-" + item.id;
      var header = el("header", "dossier-sec-header");
      var lockIcon = isLocked ? "<i class=\"fa-solid fa-lock\" style=\"margin-right:6px;font-size:9px;opacity:0.6\"></i>" : "";
      header.innerHTML = "<i class=\"" + item.icon + "\"></i><h2 class=\"dossier-sec-title\">" + lockIcon + item.title + "</h2>";
      article.append(header);
      var body = el("div", "dossier-sec-body");
      var p = el("p", "premium-locked-desc", isLocked ? "Premium feature. " + item.desc : item.desc);
      body.append(p);
      article.append(body);
      parts.push(article);
    });

    // Premium summary CTA card
    var cta = el("div", "premium-cta-card");
    cta.innerHTML = "<div class=\"premium-cta-icon\"><i class=\"fa-solid fa-crown\"></i></div><h3 class=\"premium-cta-title\">Continue the Investigation</h3><p class=\"premium-cta-desc\">The preview above represents the full free summary. The complete investigation contains substantially more evidence, reasoning, and supporting analysis than shown here.</p><ul class=\"premium-cta-features\"><li><i class=\"fa-solid fa-check\"></i> Complete evidence analysis</li><li><i class=\"fa-solid fa-check\"></i> Full communication reconstruction</li><li><i class=\"fa-solid fa-check\"></i> Hidden relationships</li><li><i class=\"fa-solid fa-check\"></i> Temporal reconstruction</li><li><i class=\"fa-solid fa-check\"></i> Contradiction analysis</li><li><i class=\"fa-solid fa-check\"></i> Complete reasoning chain</li><li><i class=\"fa-solid fa-check\"></i> Professional export package</li></ul>";
    var unlockBtn = el("button", "premium-cta-btn" + (state.premiumCheckoutInProgress ? " premium-cta-btn--busy" : ""), state.premiumCheckoutInProgress ? "Verifying payment\u2026" : "Unlock Full Investigation");
    if (state.premiumCheckoutInProgress) unlockBtn.disabled = true;
    unlockBtn.addEventListener("click", async function () {
      if (state.premiumCheckoutInProgress) return;
      state.premiumCheckoutInProgress = true;
      render();
      try {
        var fn = httpsCallable(getFunctions(), "createPremiumUnlockCheckout");
        var result = await fn({});
        var url = result.data.url;
        if (!url) throw new Error("No checkout URL returned.");
        sessionStorage.setItem(PREMIUM_CHECKOUT_RETURN_KEY, JSON.stringify({ sessionId: result.data.sessionId || "pending", initiatedAt: Date.now() }));
        window.location.href = url;
      } catch (error) {
        state.premiumCheckoutInProgress = false;
        render();
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "Checkout Failed", message: error.message || "Could not initiate premium unlock. Please try again.", duration: 6000 } }));
      }
    });
    cta.append(unlockBtn);
    parts.push(cta);

    return parts;
  }

  function renderWatsonUpsell(host) {
    const entitled = state.watsonEntitlement?.status === "paid";
    const genStatus = state.watsonGeneration?.status || "none";
    const ACTIVE = new Set(["requested", "queued", "generating", "writing_export"]);
    const generating = ACTIVE.has(genStatus);
    const complete = genStatus === "complete";
    const failed = genStatus === "failed";
    const card = el("section", "watson-terminal");
    const header = el("div", "watson-terminal-header");
    header.append(el("span", "watson-terminal-kicker", "WATSON REPORT"));

    let statusText = "STATUS: NOT ACTIVATED";
    let statusVariant = "";
    if (entitled && generating) { statusText = `STATUS: ${watsonStageLabel(genStatus)}`; statusVariant = " watson-terminal-status--generating"; }
    else if (entitled && complete) { statusText = `STATUS: ${watsonStageLabel(genStatus)}`; statusVariant = " watson-terminal-status--complete"; }
    else if (entitled && failed) { statusText = `STATUS: ${watsonStageLabel(genStatus)}`; statusVariant = " watson-terminal-status--failed"; }
    else if (entitled) { statusText = "STATUS: READY"; statusVariant = " watson-terminal-status--ready"; }

    header.append(el("span", "watson-terminal-status" + statusVariant, statusText));
    card.append(header);

    if (entitled) {
      const ownerName = watsonReportOwnerName();
      const timestamp = watsonReportTimestamp(state.watsonReport, state.watsonGeneration, state.watsonExport);

      const meta = el("dl", "watson-terminal-meta");
      const row = (key, value) => {
        const dl = el("div", "watson-terminal-meta-row");
        dl.append(el("dt", "watson-terminal-meta-key", key));
        dl.append(el("dd", "watson-terminal-meta-value", value));
        return dl;
      };
      meta.append(row("ENTITLEMENT", "ACTIVE"));
      meta.append(row("REPORT", watsonReportDisplayName(ownerName, timestamp)));
      if (failed) meta.append(row("GENERATION", "FAILED"));
      meta.append(row("CASE", watsonCaseLabel()));
      meta.append(row("SCOPE", "DEEP RECONSTRUCTION"));
      card.append(meta);
      ensureWatsonCaseLabel().then((changed) => { if (changed) render(); });

      if (generating) {
        const gen = state.watsonGeneration || {};
        const startedAt = gen.startedAt || gen.requestedAt || gen.createdAt;
        const elapsed = watsonElapsedLabel(startedAt);
        const lastUpdate = watsonLastUpdateLabel(gen.updatedAt);
        const stale = watsonIsStale(gen.updatedAt);
        card.append(el("p", "watson-terminal-lede",
          stale
            ? `Still waiting for WATSON. Last progress update: ${lastUpdate}.`
            : "WATSON report generation has been requested. SHERLOCK has prepared the indexed evidence. WATSON is now staged to build the deeper report."
        ));
        const progress = el("dl", "watson-terminal-meta");
        const row = (key, value) => {
          const dl = el("div", "watson-terminal-meta-row");
          dl.append(el("dt", "watson-terminal-meta-key", key));
          dl.append(el("dd", "watson-terminal-meta-value", value));
          return dl;
        };
        progress.append(row("STAGE", watsonStageLabel(genStatus)));
        progress.append(row("ELAPSED", elapsed));
        progress.append(row("LAST UPDATE", lastUpdate));
        card.append(progress);
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("div", "watson-terminal-section-label", "OUTPUT DESTINATION"));
        const destList = el("ol", "watson-terminal-list");
        const destItem = el("li", "watson-terminal-item");
        destItem.append(el("span", "watson-terminal-num", "01"));
        destItem.append(el("span", "watson-terminal-text", "Exports"));
        destList.append(destItem);
        card.append(destList);
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("p", "watson-terminal-note",
          "When complete, the WATSON report will appear in Exports."
        ));
      } else if (complete) {
        card.append(el("p", "watson-terminal-lede",
          "WATSON report generation has completed for this case."
        ));
        card.append(el("div", "watson-terminal-divider"));
        const actions = el("div", "watson-terminal-actions");
        const runAgainBtn = el("button", "watson-terminal-btn watson-terminal-btn--primary", "RUN WATSON AGAIN");
        runAgainBtn.type = "button";
        runAgainBtn.addEventListener("click", () => {
          window.dispatchEvent(new CustomEvent("sherlock:watson-generate"));
        });
        const viewExportsBtn = el("button", "watson-terminal-btn", "VIEW EXPORTS");
        viewExportsBtn.type = "button";
        viewExportsBtn.addEventListener("click", () => {
          switchToWorkspace("exports");
          switchToTab("exports", "exp-export");
        });
        actions.append(runAgainBtn, viewExportsBtn);
        card.append(actions);
        card.append(el("p", "watson-terminal-note",
          "A new run creates an additional immutable report. Previous reports remain available in Exports and Reports."
        ));
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("div", "watson-terminal-section-label", "REPORT HISTORY"));
        const historyList = el("ul", "watson-terminal-history");
        historyList.append(el("li", "watson-terminal-history-note", "Loading report history…"));
        card.append(historyList);
        loadWatsonReportHistory(historyList);
      } else if (failed) {
        card.append(el("p", "watson-terminal-lede",
          "WATSON could not complete the report. Your paid entitlement remains active for this case."
        ));
        card.append(el("div", "watson-terminal-divider"));
        const failureCode = state.watsonGeneration?.failureCode || state.watsonGeneration?.lastFailure?.code || "";
        const failureMessage = state.watsonGeneration?.failureMessage || state.watsonGeneration?.lastFailure?.message || "";
        card.append(el("div", "watson-terminal-section-label", "REASON"));
        card.append(el("p", "watson-terminal-reason", failureCode || "No failure detail was recorded."));
        if (failureMessage) {
          card.append(el("div", "watson-terminal-section-label", "DETAILS"));
          card.append(el("p", "watson-terminal-note", failureMessage));
        }
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("p", "watson-terminal-note", "No completed report has been exported yet."));
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("div", "watson-terminal-section-label", "NEXT STEP"));
        const retryActions = el("div", "watson-terminal-actions");
        const retryBtn = el("button", "watson-terminal-btn watson-terminal-btn--primary", "RUN WATSON AGAIN");
        retryBtn.type = "button";
        retryBtn.addEventListener("click", () => {
          window.dispatchEvent(new CustomEvent("sherlock:watson-generate"));
        });
        retryActions.append(retryBtn);
        card.append(retryActions);
        card.append(el("p", "watson-terminal-note", "Retrying starts a new run; any previous completed report remains available."));
      } else {
        card.append(el("p", "watson-terminal-lede",
          "SHERLOCK has indexed the evidence package. WATSON is unlocked for this case."
        ));
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("div", "watson-terminal-section-label", "READY FOR"));
        const list = el("ol", "watson-terminal-list");
        ["Reconstruction", "Findings", "Evidence-supported conclusions", "Narrative case report", "Exportable WATSON report artifact"].forEach((label, idx) => {
          const li = el("li", "watson-terminal-item");
          li.append(el("span", "watson-terminal-num", String(idx + 1).padStart(2, "0")));
          li.append(el("span", "watson-terminal-text", label));
          list.append(li);
        });
        card.append(list);
        card.append(el("div", "watson-terminal-divider"));
        card.append(el("p", "watson-terminal-note",
          "When complete, the WATSON report will be available from Exports."
        ));
        card.append(el("div", "watson-terminal-divider"));
        const startActions = el("div", "watson-terminal-actions");
        const startBtn = el("button", "watson-terminal-btn watson-terminal-btn--primary", "RUN WATSON");
        startBtn.type = "button";
        startBtn.addEventListener("click", () => {
          window.dispatchEvent(new CustomEvent("sherlock:watson-generate"));
        });
        startActions.append(startBtn);
        card.append(startActions);
      }
    } else {
      const lede = el("p", "watson-terminal-lede",
        "SHERLOCK has indexed the evidence. WATSON turns that evidence into a deeper reconstruction."
      );
      card.append(lede);

      card.append(el("div", "watson-terminal-divider"));

      card.append(el("div", "watson-terminal-section-label", "CAPABILITIES"));

      const list = el("ol", "watson-terminal-list");
      ["What happened?", "What matters?", "What is connected?", "What evidence supports the conclusion?", "What should be reviewed next?"].forEach((label, idx) => {
        const li = el("li", "watson-terminal-item");
        li.append(el("span", "watson-terminal-num", String(idx + 1).padStart(2, "0")));
        li.append(el("span", "watson-terminal-text", label));
        list.append(li);
      });
      card.append(list);
    }

    host.append(card);
  }

  function isSafeWatsonReportPath(path) {
    return typeof path === "string" &&
      /^users\/[^/]+\/watsonReports\/[^/]+\/reports\/[^/]+$/.test(path) &&
      !/projects\//.test(path);
  }

  async function loadWatsonReport(exportRecord) {
    const uid = state.user?.uid;
    const reportPath = exportRecord?.reportPath;
    if (!reportPath) {
      state.watsonReport = null;
      state.watsonReportError = "WATSON report export is incomplete. Report path is missing.";
      renderWatsonExport(document.getElementById("tab-exp-export"));
      return;
    }
    if (!isSafeWatsonReportPath(reportPath)) {
      state.watsonReport = null;
      state.watsonReportError = "WATSON report could not be loaded.";
      renderWatsonExport(document.getElementById("tab-exp-export"));
      return;
    }
    const segments = reportPath.split("/");
    if (uid && segments[1] !== uid) {
      state.watsonReport = null;
      state.watsonReportError = "WATSON report could not be loaded.";
      renderWatsonExport(document.getElementById("tab-exp-export"));
      return;
    }
    try {
      const snapshot = await getDoc(doc(db, ...segments));
      if (!snapshot.exists()) {
        state.watsonReport = null;
        state.watsonReportError = "WATSON report could not be loaded.";
      } else {
        state.watsonReport = snapshot.data();
        state.watsonReportError = null;
      }
    } catch (error) {
      state.watsonReport = null;
      state.watsonReportError = "WATSON report could not be loaded.";
    }
    const exportHost = document.getElementById("tab-exp-export");
    if (exportHost) renderWatsonExport(exportHost);
  }

  const watsonCaseLabelCache = {};

  function watsonReportOwnerName() {
    const u = state.user;
    if (u?.displayName && String(u.displayName).trim()) return String(u.displayName).trim();
    if (u?.email && String(u.email).includes("@")) {
      const prefix = String(u.email).split("@")[0].trim();
      if (prefix) return prefix;
    }
    return "User";
  }

  function watsonReportTimestamp(report, generation, exportRecord) {
    const raw = report?.completedAt || report?.createdAt || generation?.completedAt || exportRecord?.createdAt;
    const ms = typeof raw?.toMillis === "function"
      ? raw.toMillis()
      : raw instanceof Date
        ? raw.getTime()
        : typeof raw === "number"
          ? raw
          : typeof raw === "string"
            ? Date.parse(raw)
            : NaN;
    if (!Number.isFinite(ms)) return { display: "Generation date pending", file: "undated", pending: true };
    const d = new Date(ms);
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    const hh = d.getHours();
    const h12 = hh % 12 || 12;
    const min = String(d.getMinutes()).padStart(2, "0");
    return {
      display: `${yyyy}-${mm}-${dd} ${h12}:${min} ${hh >= 12 ? "PM" : "AM"}`,
      file: `${yyyy}-${mm}-${dd}-${String(hh).padStart(2, "0")}${min}`,
      pending: false
    };
  }

  function watsonReportDisplayName(ownerName, timestamp) {
    return timestamp.pending
      ? `${ownerName} — WATSON Report`
      : `${ownerName} — WATSON Report — ${timestamp.display}`;
  }

  function watsonReportFilename(ownerName, timestamp) {
    const slug = String(ownerName).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "watson-report";
    return `${slug}-watson-report-${timestamp.file}.md`;
  }

  function watsonCaseLabel() {
    const caseId = state.watsonReport?.caseId || state.watsonExport?.caseId || state.watsonEntitlement?.caseId || getCaseId?.() || "";
    if (caseId && watsonCaseLabelCache[caseId]) return watsonCaseLabelCache[caseId];
    let lsId = null;
    let lsName = null;
    try { lsId = localStorage.getItem("sherlock.activeCaseId"); lsName = localStorage.getItem("sherlock.activeCaseName"); } catch (_) {}
    if (caseId && lsId === caseId && lsName) {
      watsonCaseLabelCache[caseId] = lsName;
      return lsName;
    }
    return "Imported evidence package";
  }

  async function ensureWatsonCaseLabel() {
    const uid = state.user?.uid;
    const caseId = state.watsonReport?.caseId || state.watsonExport?.caseId || state.watsonEntitlement?.caseId || getCaseId?.() || "";
    if (!uid || !caseId || watsonCaseLabelCache[caseId]) return false;
    try {
      const snap = await getDoc(doc(db, "users", uid, "cases", caseId));
      if (snap.exists()) {
        const name = String(snap.data()?.name || "").trim();
        if (name && watsonCaseLabelCache[caseId] !== name) {
          watsonCaseLabelCache[caseId] = name;
          return true;
        }
      }
    } catch (_) {}
    return false;
  }

  function loadWatsonReportHistory(historyList) {
    const uid = state.user?.uid;
    const caseId = getCaseId?.();
    if (!uid || !caseId || !historyList) return;
    getDocs(query(collection(db, "users", uid, "watsonReports", caseId, "reports"), orderBy("completedAt", "desc"), limit(10))).then((snapshot) => {
      historyList.replaceChildren();
      const docs = (snapshot.docs || []).filter((d) => d.exists());
      if (!docs.length) {
        historyList.append(el("li", "watson-terminal-history-note", "No preserved WATSON reports yet."));
        return;
      }
      const latestReportId = state.watsonEntitlement?.latestReportId || state.watsonExport?.generationId || null;
      docs.forEach((docSnap) => {
        const data = docSnap.data();
        const item = el("li", "watson-terminal-history-item");
        const stamp = watsonReportTimestamp(data, null, null);
        const viewBtn = el("button", "watson-terminal-history-btn", `View — ${stamp.display}`);
        viewBtn.type = "button";
        const isLatest = latestReportId && (data.generationId === latestReportId || docSnap.id === latestReportId);
        viewBtn.addEventListener("click", () => {
          loadWatsonReport({ reportPath: `users/${uid}/watsonReports/${caseId}/reports/${docSnap.id}` });
          switchToWorkspace("exports");
          switchToTab("exports", "exp-export");
        });
        const meta = el("span", "watson-terminal-history-meta",
          `${stamp.display}${isLatest ? " · Latest" : ""}`
        );
        item.append(meta, viewBtn);
        historyList.append(item);
      });
    }).catch(() => {
      historyList.replaceChildren();
      historyList.append(el("li", "watson-terminal-history-note", "Report history could not be loaded."));
    });
  }

  function renderWatsonExport(host) {
    const exportRecord = state.watsonExport;
    const status = exportRecord?.reportStatus || exportRecord?.status || "none";
    const ready = status === "complete" || status === "ready";
    const existingEmpty = host.querySelector(".workspace-empty-state");
    if (existingEmpty) existingEmpty.classList.toggle("hidden", Boolean(exportRecord));
    host.querySelectorAll(".watson-export-item, .watson-export-viewer").forEach((n) => n.remove());

    if (!exportRecord) {
      return;
    }

    const ownerName = watsonReportOwnerName();
    const timestamp = watsonReportTimestamp(state.watsonReport, state.watsonGeneration, exportRecord);
    const item = el("div", "watson-export-item");
    const itemIcon = el("div", "watson-export-icon");
    itemIcon.innerHTML = '<i class="fa-solid fa-file-lines" aria-hidden="true"></i>';
    const itemBody = el("div", "watson-export-body");
    itemBody.append(el("strong", "watson-export-title", "WATSON Premium Report"));
    itemBody.append(el("div", "watson-export-meta", watsonReportDisplayName(ownerName, timestamp)));
    itemBody.append(el("div", "watson-export-meta", `Source: ${watsonCaseLabel()}`));
    if (ready) {
      itemBody.append(el("span", "watson-export-badge watson-export-badge--ready", "Report Ready"));
      itemBody.append(el("div", "watson-export-note", "Download packaging is pending. The report can be viewed here now."));
      const viewBtn = el("button", "watson-export-action", "View Report");
      viewBtn.type = "button";
      viewBtn.addEventListener("click", () => { loadWatsonReport(exportRecord); });
      itemBody.append(viewBtn);
    } else {
      itemBody.append(el("span", "watson-export-badge watson-export-badge--pending", "Generation Pending"));
    }
    item.append(itemIcon, itemBody);
    host.append(item);

    if (state.watsonReport || state.watsonReportError) {
      host.append(renderWatsonReportViewer());
    }
    ensureWatsonCaseLabel().then((changed) => {
      if (changed && host.isConnected) renderWatsonExport(host);
    });
  }

  function exportWatsonReport() {
    const report = state.watsonReport;
    if (!report) {
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "warning", title: "WATSON Report", message: "No report is loaded to export.", duration: 5000 } }));
      return;
    }
    const caseId = report.caseId || getCaseId?.() || "";
    saveWatsonPdf(report, caseId).then(() => {
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "success", title: "WATSON Report", message: "WATSON report exported as PDF.", duration: 5000 } }));
    }).catch(() => {
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "WATSON Report", message: "Could not export the WATSON report as PDF. Try again.", duration: 5000 } }));
    });
  }

  function renderWatsonReportViewer() {
    const viewer = el("section", "watson-export-viewer");
    if (state.watsonReportError) {
      viewer.append(el("div", "watson-report-status watson-report-status--error", state.watsonReportError));
      return viewer;
    }
    const report = state.watsonReport;
    if (!report) {
      viewer.append(el("div", "watson-report-status watson-report-status--muted", "WATSON report could not be loaded."));
      return viewer;
    }
    const ownerName = watsonReportOwnerName();
    const timestamp = watsonReportTimestamp(report, state.watsonGeneration, state.watsonExport);
    const reportName = watsonReportDisplayName(ownerName, timestamp);
    const docEl = el("article", "watson-report-doc");
    const docHeader = el("div", "watson-report-header");
    docHeader.append(el("h2", "watson-report-title", reportName));
    const headerRight = el("div", "watson-report-header-actions");
    headerRight.append(el("span", "watson-report-badge", "Status: Complete"));
    const exportBtn = el("button", "watson-export-action watson-export-action--export", "Export Report");
    exportBtn.type = "button";
    exportBtn.innerHTML = '<i class="fa-solid fa-download" aria-hidden="true"></i><span>Export Report</span>';
    exportBtn.addEventListener("click", exportWatsonReport);
    headerRight.append(exportBtn);
    docHeader.append(headerRight);
    docEl.append(docHeader);

    const meta = el("dl", "watson-report-meta");
    const metaRow = (key, value) => {
      const row = el("div", "watson-report-meta-row");
      row.append(el("dt", "", key));
      row.append(el("dd", "", value));
      return row;
    };
    meta.append(metaRow("Report", reportName));
    meta.append(metaRow("Source", watsonCaseLabel()));
    const counts = report.evidenceCounts || {};
    meta.append(metaRow("Artifacts reviewed", String(counts.artifacts ?? "0")));
    meta.append(metaRow("Sources reviewed", String(counts.sources ?? "0")));
    meta.append(metaRow("Timeline events reviewed", String(counts.timelineEvents ?? "0")));
    meta.append(metaRow("Recovery artifacts reviewed", String(counts.recoveryArtifacts ?? "0")));
    docEl.append(meta);

    if (report.summary) {
      docEl.append(el("h3", "watson-report-section-label", "Summary"));
      docEl.append(el("p", "watson-report-summary", report.summary));
    }

    if (Array.isArray(report.sections) && report.sections.length) {
      docEl.append(el("h3", "watson-report-section-label", "Report Sections"));
      const sectionsWrap = el("div", "watson-report-sections");
      report.sections.forEach((section) => {
        const block = el("div", "watson-report-section");
        block.append(el("h4", "watson-report-section-heading", section.heading || "Section"));
        block.append(el("div", "watson-report-section-body", section.body || ""));
        sectionsWrap.append(block);
      });
      docEl.append(sectionsWrap);
    }

    const refSources = Array.isArray(report.sourceIds) ? report.sourceIds : [];
    const refArtifacts = Array.isArray(report.artifactIds) ? report.artifactIds : [];
    const refTimeline = Array.isArray(report.timelineEventIds) ? report.timelineEventIds : [];
    if (refSources.length || refArtifacts.length || refTimeline.length) {
      docEl.append(el("h3", "watson-report-section-label", "Evidence References"));
      const refWrap = el("div", "watson-report-refs");
      const refBlock = (label, ids) => {
        if (!ids.length) return;
        const wrap = el("div", "watson-report-ref-group");
        wrap.append(el("strong", "watson-report-ref-label", label));
        const preview = el("div", "watson-report-ref-preview");
        preview.textContent = ids.slice(0, 5).join(" · ");
        if (ids.length > 5) preview.textContent += ` · +${ids.length - 5} more`;
        wrap.append(preview);
        refWrap.append(wrap);
      };
      refBlock("Sources", refSources);
      refBlock("Artifacts", refArtifacts);
      refBlock("Timeline events", refTimeline);
      docEl.append(refWrap);
    }

    if (report.limitations || report.nextReviewSteps) {
      docEl.append(el("h3", "watson-report-section-label", "Notes"));
      if (report.limitations) docEl.append(el("p", "watson-report-note", report.limitations));
      if (report.nextReviewSteps) docEl.append(el("p", "watson-report-note", report.nextReviewSteps));
    }

    docEl.append(el("p", "watson-report-footer", "Export report as Markdown. Full download packaging is pending."));
    viewer.append(docEl);
    return viewer;
  }

  function ensureWatsonExportSubscription() {
    const uid = state.user?.uid;
    const caseId = getCaseId?.();
    if (!uid || !caseId) {
      state.watsonExportUnsubscribe?.();
      state.watsonExportUnsubscribe = null;
      state._watsonExportRefId = null;
      state.watsonExport = null;
      state.watsonReport = null;
      state.watsonReportError = null;
      return;
    }
    // Pointer-resolved: the newest export (latestReportId) when one exists,
    // otherwise the legacy case-keyed singleton. Historical exports are listed
    // separately; each remains independently viewable and downloadable.
    const refId = state.watsonEntitlement?.latestReportId || caseId;
    if (state._watsonExportRefId === refId && state.watsonExportUnsubscribe) return;
    state.watsonExportUnsubscribe?.();
    state._watsonExportRefId = refId;
    state.watsonExport = null;
    state.watsonReport = null;
    state.watsonReportError = null;
    state.watsonExportUnsubscribe = onSnapshot(doc(db, "users", uid, "watsonExports", refId), (snap) => {
      state.watsonExport = snap.exists() ? snap.data() : null;
      if (!state.watsonExport) {
        state.watsonReport = null;
        state.watsonReportError = null;
      }
      const exportHost = document.getElementById("tab-exp-export");
      if (exportHost) renderWatsonExport(exportHost);
    }, () => {
      state.watsonExport = null;
      const exportHost = document.getElementById("tab-exp-export");
      if (exportHost) renderWatsonExport(exportHost);
    });
  }

  function render() {
    if (!root) return;
    root.replaceChildren();

    if (!state.user) {
      root.append(el("p", "report-muted text-xs text-faint p-4", state.message));
      return;
    }

    const selected = state.reports.find((report) => report.id === state.selectedId);
    if (selected) {
      const detail = el("article", "report-detail space-y-4");
      root.append(detail);
      renderReport(detail, selected);
      return;
    }

    const list = el("section", "reports-list space-y-3");
    renderWatsonUpsell(list);

    root.append(list);
    if (state.message) root.append(el("p", "report-muted text-xs text-faint mt-2", state.message));
  }

  function startPremiumTierPoll(user) {
    state.tierUnsubscribe?.();
    var saved, urlIntent;
    try { saved = JSON.parse(sessionStorage.getItem(PREMIUM_CHECKOUT_RETURN_KEY) || "null"); } catch (_) {}
    urlIntent = premiumCheckoutReturnIntent({ search: window.location.search, saved: null });
    if (urlIntent?.checkout === "cancelled") {
      sessionStorage.removeItem(PREMIUM_CHECKOUT_RETURN_KEY);
      return;
    }
    if (!saved && !urlIntent) return;
    sessionStorage.removeItem(PREMIUM_CHECKOUT_RETURN_KEY);
    state.premiumCheckoutInProgress = true;
    render();
    var pollTimeout = setTimeout(function () {
      state.tierUnsubscribe?.();
      state.tierUnsubscribe = null;
      state.premiumCheckoutInProgress = false;
      render();
    }, 120000);
    state.tierUnsubscribe = onSnapshot(doc(db, "users", user.uid), function (snap) {
      if (!snap.exists()) return;
      var data = snap.data();
      var storedTier = String(data.tier || "").trim().toLowerCase();
      if (storedTier === "premium" || storedTier === "admin") {
        clearTimeout(pollTimeout);
        state.tierUnsubscribe?.();
        state.tierUnsubscribe = null;
        state.premiumCheckoutInProgress = false;
        state.tier = storedTier;
        window.dispatchEvent(new CustomEvent("sherlock:tier-changed", { detail: { tier: storedTier } }));
        render();
      }
    }, function () {
      clearTimeout(pollTimeout);
      state.tierUnsubscribe = null;
      state.premiumCheckoutInProgress = false;
      render();
    });
  }

  function setTier(tier) {
    state.tier = tier || "free";
    if (state.selectedId) render();
  }

  function ensureWatsonEntitlementSubscription() {
    const uid = state.user?.uid;
    const caseId = getCaseId?.();
    if (!uid || !caseId) {
      state.watsonEntitlementUnsubscribe?.();
      state.watsonEntitlementUnsubscribe = null;
      state.watsonEntitlement = null;
      window.__sherlockWatsonEntitlement = false;
      window.dispatchEvent(new CustomEvent("sherlock:watson-entitlement", { detail: { paid: false } }));
      return;
    }
    if (state._watsonEntitlementCaseId === caseId && state.watsonEntitlementUnsubscribe) return;
    state.watsonEntitlementUnsubscribe?.();
    state._watsonEntitlementCaseId = caseId;
    state.watsonEntitlementUnsubscribe = onSnapshot(doc(db, "users", uid, "watsonReports", caseId), (snap) => {
      const data = snap.exists() ? snap.data() : null;
      state.watsonEntitlement = data?.status === "paid" ? data : null;
      window.__sherlockWatsonEntitlement = Boolean(state.watsonEntitlement);
      window.dispatchEvent(new CustomEvent("sherlock:watson-entitlement", { detail: { paid: Boolean(state.watsonEntitlement) } }));
      // Pointer moved (new run requested / completed): re-resolve which run's
      // generation and export docs are live. Reports themselves never move.
      ensureWatsonGenerationSubscription();
      ensureWatsonExportSubscription();
      render();
    }, () => {
      state.watsonEntitlement = null;
      window.__sherlockWatsonEntitlement = false;
      window.dispatchEvent(new CustomEvent("sherlock:watson-entitlement", { detail: { paid: false } }));
      ensureWatsonGenerationSubscription();
      ensureWatsonExportSubscription();
      render();
    });
  }

  function ensureWatsonGenerationSubscription() {
    const uid = state.user?.uid;
    const caseId = getCaseId?.();
    if (!uid || !caseId) {
      state.watsonGenerationUnsubscribe?.();
      state.watsonGenerationUnsubscribe = null;
      state.watsonGeneration = null;
      window.__sherlockWatsonGenerating = false;
      window.__sherlockWatsonGenerationStatus = "none";
      window.dispatchEvent(new CustomEvent("sherlock:watson-generation", { detail: { generating: false, status: "none" } }));
      return;
    }
    // Pointer-resolved: the newest run (latestGenerationId) when one exists,
    // otherwise the legacy case-keyed singleton. A new run is its own doc.
    const refId = state.watsonEntitlement?.latestGenerationId || caseId;
    if (state._watsonGenerationRefId === refId && state.watsonGenerationUnsubscribe) return;
    state.watsonGenerationUnsubscribe?.();
    state._watsonGenerationRefId = refId;
    state.watsonGenerationUnsubscribe = onSnapshot(doc(db, "users", uid, "watsonReportGenerations", refId), (snap) => {
      const data = snap.exists() ? snap.data() : null;
      state.watsonGeneration = data || null;
      const status = data?.status || "none";
      const generating = status === "requested" || status === "generating";
      window.__sherlockWatsonGenerating = generating;
      window.__sherlockWatsonGenerationStatus = status;
      window.dispatchEvent(new CustomEvent("sherlock:watson-generation", { detail: { generating, status } }));
      render();
    }, () => {
      state.watsonGeneration = null;
      window.__sherlockWatsonGenerating = false;
      window.__sherlockWatsonGenerationStatus = "none";
      window.dispatchEvent(new CustomEvent("sherlock:watson-generation", { detail: { generating: false, status: "none" } }));
      render();
    });
  }

  async function startWatsonGeneration() {
    const uid = state.user?.uid;
    const caseId = getCaseId?.();
    const projectId = getProjectId?.();
    if (!uid || !caseId || !projectId) {
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "warning", title: "WATSON Report", message: "Open a case before requesting a WATSON report.", duration: 5000 } }));
      return;
    }
    const current = state.watsonGeneration?.status;
    if (current === "requested" || current === "queued" || current === "generating" || current === "writing_export") {
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "info", title: "WATSON Report", message: "WATSON report generation is already in progress for this case.", duration: 5000 } }));
      return;
    }
    try {
      const response = await call("createWatsonReportGeneration", { caseId, projectId });
      const status = response.data?.status || "requested";
      state.watsonGeneration = { ...(state.watsonGeneration || {}), status, caseId };
      window.__sherlockWatsonGenerating = status === "requested" || status === "generating";
      window.__sherlockWatsonGenerationStatus = status;
      window.dispatchEvent(new CustomEvent("sherlock:watson-generation", { detail: { generating: window.__sherlockWatsonGenerating, status } }));
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "success", title: "WATSON Report", message: "WATSON report generation has been requested. When complete, it will appear in Exports.", duration: 6000 } }));
      render();
    } catch (error) {
      const code = error?.code || "";
      const message = code.includes("ENTITLEMENT_REQUIRED")
        ? "A paid WATSON entitlement is required to generate this report."
        : (error?.message || "Could not start WATSON report generation. Please try again.");
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "WATSON Report", message, duration: 6000 } }));
    }
  }

  function clearWatsonCheckoutReturn() {
    try { sessionStorage.removeItem(WATSON_CHECKOUT_RETURN_KEY); } catch (_) {}
  }

  async function startWatsonCheckout() {
    if (state.watsonCheckoutInProgress) return;
    const uid = state.user?.uid;
    const caseId = getCaseId?.();
    const projectId = getProjectId?.();
    if (!uid || !caseId || !projectId) {
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "warning", title: "WATSON Report", message: "Open a case before requesting a WATSON report.", duration: 5000 } }));
      return;
    }
    state.watsonCheckoutInProgress = true;
    render();
    try {
      const response = await call("createWatsonReportCheckout", { caseId, projectId });
      const url = new URL(response.data.url);
      if (url.protocol !== "https:" || url.hostname !== "checkout.stripe.com") {
        throw new Error("Secure Checkout returned an invalid destination.");
      }
      sessionStorage.setItem(WATSON_CHECKOUT_RETURN_KEY, JSON.stringify({
        view: "reports",
        checkout: "started",
        caseId,
        sessionId: response.data.sessionId
      }));
      window.location.assign(url.href);
    } catch (error) {
      state.watsonCheckoutInProgress = false;
      render();
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "Checkout Failed", message: error.message || "Could not initiate WATSON Report checkout. Please try again.", duration: 6000 } }));
    }
  }

  function startWatsonCheckoutPoll(user) {
    var saved, urlIntent;
    try { saved = JSON.parse(sessionStorage.getItem(WATSON_CHECKOUT_RETURN_KEY) || "null"); } catch (_) {}
    urlIntent = watsonCheckoutReturnIntent({ search: window.location.search, saved: null });
    if (urlIntent?.checkout === "cancelled") {
      clearWatsonCheckoutReturn();
      window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "info", title: "Checkout cancelled", message: "You have not been charged.", duration: 5000 } }));
      return;
    }
    if (!saved && !urlIntent) return;
    clearWatsonCheckoutReturn();
    state.watsonCheckoutInProgress = true;
    render();
    var pollTimeout = setTimeout(function () {
      state.watsonCheckoutInProgress = false;
      render();
    }, 120000);
    const caseId = saved?.caseId || urlIntent?.caseId;
    if (!caseId) return;
    const entitlementRef = doc(db, "users", user.uid, "watsonReports", caseId);
    const watcher = onSnapshot(entitlementRef, (snap) => {
      const data = snap.exists() ? snap.data() : null;
      if (data?.status === "paid") {
        clearTimeout(pollTimeout);
        watcher();
        state.watsonCheckoutInProgress = false;
        state.watsonEntitlement = data;
        window.__sherlockWatsonEntitlement = true;
        window.dispatchEvent(new CustomEvent("sherlock:watson-entitlement", { detail: { paid: true } }));
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "success", title: "WATSON Report unlocked", message: "WATSON is ready for this case.", duration: 6000 } }));
        render();
      }
    }, () => {
      clearTimeout(pollTimeout);
      state.watsonCheckoutInProgress = false;
      render();
    });
  }

  /* ─── WATSON generation wait modal ───
     Shown once per session per case when WATSON report generation is
     requested or generating. Closing the modal never cancels generation;
     the generation watcher continues to render the GENERATING state. */
  const WATSON_WAIT_GUARD_PREFIX = "watson-generation-modal-shown";
  const WATSON_WAIT_STYLES_ID = "watson-wait-modal-styles";
  let watsonWaitTimer = null;

  function installWatsonWaitStyles() {
    if (document.getElementById(WATSON_WAIT_STYLES_ID)) return;
    const style = document.createElement("style");
    style.id = WATSON_WAIT_STYLES_ID;
    style.textContent = `
      .watson-wait-modal { z-index: 1200; }
      .watson-wait-dialog { max-width: 420px; }
      .watson-wait-clock {
        display: flex; align-items: center; justify-content: center; gap: 0.6rem;
        padding: 0.6rem 0 0.2rem; color: var(--watson, #8bc6ae);
      }
      .watson-wait-clock i { font-size: 1.6rem; }
      .watson-wait-timer {
        font-family: "IBM Plex Mono", monospace; font-size: 1.5rem; font-weight: 700;
        letter-spacing: 0.06em; color: var(--sherlock-primary, #d7e3dd);
        min-width: 5ch; text-align: center;
      }
      .watson-wait-body { gap: 0.4rem; }
      .watson-wait-line { font-size: 0.95rem; color: var(--sherlock-secondary, #d7e3dd); line-height: 1.5; }
      .watson-wait-actions { display: flex; gap: 0.6rem; justify-content: flex-end; margin-top: 1rem; }
    `;
    document.head.appendChild(style);
  }

  function closeWatsonWaitModal(overlay) {
    if (watsonWaitTimer) { clearInterval(watsonWaitTimer); watsonWaitTimer = null; }
    if (overlay && overlay.parentNode) overlay.parentNode.removeChild(overlay);
  }

  function showWatsonGenerationWaitModal(caseId) {
    if (!caseId) return;
    const guardKey = `${WATSON_WAIT_GUARD_PREFIX}:${caseId}`;
    try {
      if (sessionStorage.getItem(guardKey)) return;
      sessionStorage.setItem(guardKey, "1");
    } catch (_) {}
    if (document.querySelector(".watson-wait-dialog")) return;

    installWatsonWaitStyles();

    const overlay = el("div", "modal-overlay watson-wait-modal");
    const dialog = el("div", "modal-dialog watson-wait-dialog");

    const header = el("div", "modal-header");
    header.append(el("div", "modal-title", "WATSON REPORT REQUESTED"));
    dialog.append(header);

    const clock = el("div", "watson-wait-clock");
    clock.append(el("i", "fa-solid fa-clock"));
    const timer = el("span", "watson-wait-timer", "00:00");
    clock.append(timer);
    dialog.append(clock);

    const body = el("div", "modal-body watson-wait-body");
    body.append(el("p", "watson-wait-line", "This can take some time."));
    body.append(el("p", "watson-wait-line", "WATSON is building your report now."));
    const stageLine = el("p", "watson-wait-line watson-wait-stage", "");
    const elapsedLine = el("p", "watson-wait-line watson-wait-elapsed", "");
    body.append(stageLine, elapsedLine);
    dialog.append(body);

    const actions = el("div", "watson-wait-actions");
    const okBtn = el("button", "modal-btn modal-btn--ghost", "OK");
    okBtn.type = "button";
    const exportsBtn = el("button", "modal-btn modal-btn--primary", "Go to Exports");
    exportsBtn.type = "button";
    actions.append(okBtn, exportsBtn);
    dialog.append(actions);

    overlay.append(dialog);
    document.body.append(overlay);

    const updateProgress = () => {
      const gen = state.watsonGeneration || {};
      const startedAt = gen.startedAt || gen.requestedAt || gen.createdAt;
      timer.textContent = watsonElapsedLabel(startedAt);
      elapsedLine.textContent = `Elapsed: ${watsonElapsedLabel(startedAt)}`;
      stageLine.textContent = `Stage: ${watsonStageLabel(gen.status || "requested")}`;
    };
    updateProgress();
    watsonWaitTimer = setInterval(updateProgress, 1000);

    const dismiss = () => closeWatsonWaitModal(overlay);
    okBtn.addEventListener("click", dismiss);
    exportsBtn.addEventListener("click", () => {
      dismiss();
      switchToWorkspace("exports");
      switchToTab("exports", "exp-export");
    });
    overlay.addEventListener("click", (event) => { if (event.target === overlay) dismiss(); });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") dismiss();
    });
    okBtn.focus();
  }

  function maybeShowWatsonGenerationWaitModal(caseId, status) {
    if (!caseId) return;
    if (status === "requested" || status === "generating") showWatsonGenerationWaitModal(caseId);
  }

  async function setSession(user, tierInfo) {
    state.tier = tierInfo?.tier || "free";
    state.tierUnsubscribe?.(); state.tierUnsubscribe = null;
    state.unsubscribe?.(); state.unsubscribe = null; state.user = user || null; state.reports = []; state.selectedId = null; state.seenEvents.clear(); state.initialized = false; state.message = ""; state.premiumCheckoutInProgress = false; state.watsonCheckoutInProgress = false;
    if (!user) {
      state.watsonEntitlementUnsubscribe?.(); state.watsonEntitlementUnsubscribe = null; state._watsonEntitlementCaseId = null; state.watsonEntitlement = null;
      state.watsonGenerationUnsubscribe?.(); state.watsonGenerationUnsubscribe = null; state._watsonGenerationRefId = null; state.watsonGeneration = null;
      state.watsonExportUnsubscribe?.(); state.watsonExportUnsubscribe = null; state._watsonExportRefId = null; state.watsonExport = null; state.watsonReport = null; state.watsonReportError = null;
      window.__sherlockWatsonEntitlement = false;
      window.__sherlockWatsonGenerating = false;
      window.__sherlockWatsonGenerationStatus = "none";
      state.message = "Sign in to view reports."; updateBadge(); render(); return;
    }
    try { state.preferences = (await call("getInvestigationNotificationPreferences")).data; } catch (_) {}
    state.unsubscribe = onSnapshot(query(collection(db, "investigations"), where("userId", "==", user.uid)), (snapshot) => {
      const reports = completedReports(snapshot.docs.map((item) => ({ id: item.id, ...item.data() })));
      const initializing = !state.initialized;
      state.reports = reports;
      if (initializing) reports.forEach((report) => state.seenEvents.add(report.completionNotification.eventId));
      else reports.forEach(notifyForeground);
      state.initialized = true;
      updateBadge();
      window.dispatchEvent(new CustomEvent("sherlock:reports-updated", { detail: { reports } }));
      const requested = new URLSearchParams(window.location.search).get("report");
      if (requested && reports.some((report) => report.id === requested)) openReport(requested);
      else render();
    }, (error) => { state.message = `Reports could not be read: ${error.message}`; render(); });
    render();
    ensureWatsonEntitlementSubscription();
    ensureWatsonGenerationSubscription();
    ensureWatsonExportSubscription();
    startPremiumTierPoll(user);
    startWatsonCheckoutPoll(user);
  }

  function getReports() { return state.reports.slice(); }

  window.addEventListener("sherlock:watson-checkout", () => { startWatsonCheckout(); });
  window.addEventListener("sherlock:watson-generate", () => { startWatsonGeneration(); });
  window.addEventListener("sherlock:watson-generation", (event) => {
    maybeShowWatsonGenerationWaitModal(getCaseId?.(), event.detail?.status);
  });
  window.addEventListener("sherlock:context-change", () => {
    ensureWatsonEntitlementSubscription();
    ensureWatsonGenerationSubscription();
    ensureWatsonExportSubscription();
  });

  render();
  return { setSession, openReport, getReports, setTier, refreshWatsonEntitlement: ensureWatsonEntitlementSubscription, refreshWatsonGeneration: ensureWatsonGenerationSubscription };
}
