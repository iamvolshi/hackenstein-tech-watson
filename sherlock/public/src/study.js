/* ============================================
   SHERLOCK — Study (Operational Investigation Activity)
   OCME Modernization — July 2026
   ============================================ */

import { collection, doc, onSnapshot, query, where } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { db } from "./firebaseClient.js";
import { buildStudyEvents, filterStudyEvents } from "./studyModel.js";
import { specialistIdentity } from "./specialistIdentity.js";
import { createCaseReplay } from "./caseReplay.js";
import { EmptyState, LoadingState, ErrorState, SkeletonCard } from "./componentLibrary.js";
import {
  toMillis,
  isMilestone,
  isGroupable,
  sortTimelineEvents,
  groupTimelineEvents,
  getNewestEventIndex,
  getCategoryMeta
} from "./investigationTimelineModel.js";
import {
  progressivePhaseLabel,
  progressivePhaseDescription
} from "./investigationModel.js";
import { getCaseStatusPresentation, formatRelativeTime } from "./workspacePresentationModel.js";

const STREAMS = ["plans", "assignments", "tasks", "evidence", "findings", "decisions", "telemetry", "llmCalls", "questions", "cycleEvents", "claims"];
const INTELLIGENCE_STREAMS = ["priorityQueue", "domainConfidence", "evidenceWeights", "informationGaps"];

function el(tag, className, text) { const node = document.createElement(tag); if (className) node.className = className; if (text !== undefined && text !== null) node.textContent = text; return node; }

export function createStudy({ root }) {
  const state = {
    user: null, investigations: [], selectedId: null, data: {},
    listUnsubscribe: null, streamUnsubscribers: [],
    category: "all", search: "", message: "Sign in to watch investigations.",
    showReplay: false, loading: false
  };
  let replay = null;
  let timelineOrder = "newest";
  let groupIdCounter = 0;

  function stopStreams() { while (state.streamUnsubscribers.length) state.streamUnsubscribers.pop()?.(); }
  function stop() { stopStreams(); state.listUnsubscribe?.(); state.listUnsubscribe = null; }

  function getSpecialistColor(specialist) {
    const id = specialistIdentity(specialist);
    return id.color || "#7a8a9e";
  }

  function getCategoryVariant(category) {
    const meta = getCategoryMeta(category);
    return meta.variant || "info";
  }

  function formatTimestamp(timestamp) {
    if (!timestamp) return "";
    const ms = toMillis(timestamp);
    if (!ms) return "";
    const d = new Date(ms);
    const now = new Date();
    const isToday = d.toDateString() === now.toDateString();
    const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    if (isToday) return time;
    return `${d.toLocaleDateString([], { month: "short", day: "numeric" })} ${time}`;
  }

  function render() {
    if (!root) return;
    root.replaceChildren();

    const announcer = el("div", "sr-only");
    announcer.id = "timeline-live-announcer";
    announcer.setAttribute("aria-live", "polite");
    announcer.setAttribute("aria-atomic", "true");
    root.append(announcer);

    window.__sherlockCurrentData = state.data;

    if (!state.user || !state.selectedId) {
      root.append(EmptyState({
        title: state.user ? "Select an investigation" : "Sign in required",
        description: state.user ? "Choose an investigation from 'My Cases' to watch its progress unfold." : state.message,
        icon: "fa-solid fa-timeline"
      }));
      return;
    }

    if (state.loading) {
      const loadingWrap = el("div", "study-loading");
      loadingWrap.append(el("p", "study-loading-text", "Loading investigation activity…"));
      loadingWrap.append(SkeletonCard(3));
      root.append(loadingWrap);
      return;
    }

    if (state.showReplay && replay) {
      replay.loadEvents(state.data);
      const replayRoot = el("div", "study-replay");
      replayRoot.setAttribute("data-replay", "");
      root.append(replayRoot);
      return;
    }

    const rawEvents = buildStudyEvents(state.data);
    const events = filterStudyEvents(rawEvents, { category: state.category, search: state.search });
    const inv = state.data.investigation || {};
    const statusPres = getCaseStatusPresentation(inv);
    const invTitle = inv.title || inv.question || "";
    const invPhase = inv.progressivePhase || inv.status || "";

    const view = el("div", "study-view");

    // ─── Toolbar ───
    const toolbar = el("div", "study-toolbar");
    const toolbarLeft = el("div", "study-toolbar-left");
    const title = el("h2", "study-toolbar-title", "Study");
    toolbarLeft.append(title);

    const context = el("div", "study-toolbar-context");
    if (invTitle) {
      context.append(el("span", "study-context-label", invTitle));
    }
    if (invPhase) {
      const phaseLabel = progressivePhaseLabel(invPhase);
      if (context.children.length) context.append(el("span", "study-context-sep", "·"));
      context.append(el("span", "study-context-phase", phaseLabel));
    }
    if (context.children.length) toolbarLeft.append(context);

    const toolbarRight = el("div", "study-toolbar-right");

    const countBadge = el("span", "study-count-badge", `${events.length} event${events.length !== 1 ? "s" : ""}`);
    toolbarRight.append(countBadge);

    const replayBtn = el("button", "study-action-btn", "Replay");
    replayBtn.addEventListener("click", () => {
      state.showReplay = true;
      if (!replay) {
        const replayRoot = el("div", "");
        replayRoot.setAttribute("data-replay", "");
        replay = createCaseReplay({ root: replayRoot });
      }
      render();
    });
    toolbarRight.append(replayBtn);

    if (state.showReplay) {
      const liveBtn = el("button", "study-action-btn study-action-btn--active", "Live");
      liveBtn.addEventListener("click", () => { state.showReplay = false; render(); });
      toolbarRight.prepend(liveBtn);
    }

    toolbar.append(toolbarLeft, toolbarRight);
    view.append(toolbar);

    // ─── Investigation Lifecycle Context ───
    if (inv) {
      const ctx = el("div", "study-inv-context");
      const stateEl = el("span", `study-inv-state study-inv-state--${statusPres.variant}`);
      stateEl.textContent = statusPres.label;
      ctx.append(stateEl);

      if (invPhase) {
        const desc = progressivePhaseDescription(invPhase);
        if (desc) ctx.append(el("span", "study-inv-desc", desc));
      }
      if (inv.updatedAt || inv.completedAt) {
        const time = formatRelativeTime(inv.completedAt || inv.updatedAt);
        ctx.append(el("span", "study-inv-time", time));
      }
      view.append(ctx);
    }

    // ─── Terminal State Banner ───
    if (statusPres.isError || statusPres.key === "COMPLETE_WITH_WARNINGS") {
      const banner = el("div", `study-banner study-banner--${statusPres.isError ? "error" : "warning"}`);
      const bannerIcon = el("i", statusPres.icon || "fa-solid fa-circle-info");
      const bannerText = el("div", "study-banner-text");
      bannerText.append(
        el("span", "study-banner-title", statusPres.label),
        el("span", "study-banner-desc", inv.failureReason || inv.message || statusPres.label)
      );
      banner.append(bannerIcon, bannerText);
      view.append(banner);
    }

    // ─── Controls ───
    const controls = el("div", "study-controls");

    // Filter bar
    const filterBar = el("div", "study-filters");
    const categories = [
      ["all", "All"], ["lifecycle", "Lifecycle"], ["questions", "Questions"],
      ["evidence", "Evidence"], ["findings", "Findings"], ["specialists", "Specialists"],
      ["llm", "LLM"], ["reports", "Reports"], ["reasoning", "Reasoning"],
      ["trust", "Trust"], ["errors", "Errors"]
    ];
    categories.forEach(([value, label]) => {
      const btn = el("button", state.category === value ? "active" : "", label);
      btn.addEventListener("click", () => { state.category = value; render(); });
      filterBar.append(btn);
    });
    controls.append(filterBar);

    // Search and sort
    const searchRow = el("div", "study-search-row");
    const searchInput = el("input", "study-search-input");
    searchInput.type = "search";
    searchInput.placeholder = "Search events, people, findings…";
    searchInput.value = state.search;
    searchInput.addEventListener("input", () => { state.search = searchInput.value; render(); });

    const sortGroup = el("div", "study-sort-group");
    const orderBtn = el("button", "study-sort-btn", timelineOrder === "newest" ? "Newest First ▾" : "Oldest First ▴");
    orderBtn.addEventListener("click", () => {
      timelineOrder = timelineOrder === "newest" ? "oldest" : "newest";
      render();
    });

    const jumpBtn = el("button", "study-sort-btn", "Jump to Newest");
    jumpBtn.addEventListener("click", () => {
      const feedEl = view.querySelector(".study-activity-stream");
      if (feedEl) {
        const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const behavior = prefersReduced ? "auto" : "smooth";
        const targetTop = timelineOrder === "newest" ? 0 : feedEl.scrollHeight;
        feedEl.scrollTo({ top: targetTop, behavior });
      }
    });

    sortGroup.append(orderBtn, jumpBtn);
    searchRow.append(searchInput, sortGroup);
    controls.append(searchRow);
    view.append(controls);

    // ─── Activity Stream ───
    const stream = el("section", "study-activity-stream");
    stream.setAttribute("role", "list");
    stream.setAttribute("aria-label", "Investigation activity");

    if (!events.length) {
      const empty = EmptyState({
        title: state.search || state.category !== "all" ? "No matching events" : "No investigation activity yet",
        description: state.search || state.category !== "all" ? "Try adjusting your search terms or selecting 'All'." : "Investigation activity will appear here when SHERLOCK begins examining the evidence.",
        icon: "~"
      });
      empty.classList.add("study-empty-state");
      stream.append(empty);
      view.append(stream);
      root.append(view);
      return;
    }

    const sortedEvents = sortTimelineEvents(events, timelineOrder);

    const groupedByDate = {};
    sortedEvents.forEach((event) => {
      const dateKey = event.timestamp ? new Date(toMillis(event.timestamp)).toLocaleDateString() : "unknown";
      if (!groupedByDate[dateKey]) groupedByDate[dateKey] = [];
      groupedByDate[dateKey].push(event);
    });

    let idx = 0;
    Object.entries(groupedByDate).forEach(([date, dateEvents]) => {
      const dateHeader = el("div", "study-date-header");
      dateHeader.textContent = date === "unknown" ? "Date unknown" : date;
      stream.append(dateHeader);

      const groupedItems = groupTimelineEvents(dateEvents, 120000);

      groupedItems.forEach((item) => {
        if (item.isGroup) {
          renderEventGroup(stream, item, idx);
          idx += item.events.length;
        } else {
          renderSingleEvent(stream, item, idx);
          idx++;
        }
      });
    });

    // Summary
    const summary = el("div", "study-summary");
    summary.textContent = `${events.length} events · ${Object.keys(groupedByDate).length} day(s)`;
    stream.append(summary);

    view.append(stream);
    root.append(view);
  }

  function renderSingleEvent(container, event, idx) {
    const specialist = event.specialist ? specialistIdentity(event.specialist) : null;
    const specColor = specialist ? specialist.color : "#7a8a9e";
    const catMeta = getCategoryMeta(event.category);
    const timeStr = formatTimestamp(event.timestamp);
    const milestone = isMilestone(event);
    const isError = event.category === "errors" || ["error", "failed", "cancelled", "escalated"].includes(event.status);

    const row = el("div", `study-activity-row${milestone ? " study-activity-row--milestone" : ""}${isError ? " study-activity-row--error" : ""}`);
    row.setAttribute("role", "listitem");
    if (event.id) row.dataset.activityId = event.id;

    // Time
    const timeEl = el("div", "study-activity-time");
    timeEl.textContent = timeStr;
    row.append(timeEl);

    // Rail with colored dot
    const rail = el("div", "study-activity-rail");
    const dot = el("div", "study-activity-dot");
    dot.style.setProperty("--dot-color", specColor);
    if (milestone) dot.classList.add("study-activity-dot--milestone");
    rail.append(dot);
    row.append(rail);

    // Body
    const body = el("div", "study-activity-body");

    // Header row: specialist + type + status
    const header = el("div", "study-activity-header");
    if (specialist) {
      const specEl = el("span", "study-activity-specialist");
      specEl.style.setProperty("--spec-color", specColor);
      specEl.textContent = specialist.displayName;
      header.append(specEl);
      if (specialist.roleTitle) {
        const roleEl = el("span", "study-activity-role", specialist.roleTitle);
        header.append(roleEl);
      }
    }
    if (event.title) {
      const typeEl = el("span", "study-activity-type", event.title);
      header.append(typeEl);
    }
    if (event.status) {
      const statusEl = el("span", `study-activity-status study-activity-status--${getCategoryVariant(event.category)}`, event.status);
      header.append(statusEl);
    }
    body.append(header);

    // Primary text
    if (event.message) {
      const textEl = el("div", "study-activity-text", event.message);
      body.append(textEl);
    }

    // Technical metadata (expandable)
    if (event.technical && Object.keys(event.technical).length > 0) {
      const toggleId = `study-tech-${idx}-${groupIdCounter++}`;
      const techToggle = el("button", "study-tech-toggle");
      techToggle.setAttribute("aria-expanded", "false");
      techToggle.setAttribute("aria-controls", toggleId);
      techToggle.textContent = "Technical details";

      const techPanel = el("div", "study-tech-panel hidden");
      techPanel.id = toggleId;

      // Show key technical fields
      const pubFields = ["evidenceIds", "artifactIds", "taskId", "durationMs", "confidence", "depth", "revision", "score", "priority"];
      pubFields.forEach((field) => {
        const val = event.technical[field];
        if (val !== undefined && val !== null) {
          const display = Array.isArray(val) ? val.join(", ") : String(val);
          const fRow = el("div", "study-tech-row");
          fRow.append(el("span", "study-tech-key", field));
          fRow.append(el("span", "study-tech-val", display));
          techPanel.append(fRow);
        }
      });

      techToggle.addEventListener("click", () => {
        const expanded = techToggle.getAttribute("aria-expanded") === "true";
        techToggle.setAttribute("aria-expanded", (!expanded).toString());
        techPanel.classList.toggle("hidden");
      });

      body.append(techToggle, techPanel);
    }

    // Actions
    if (event.technical) {
      const actions = el("div", "study-activity-actions");
      const evidenceIds = event.technical.evidenceIds || event.technical.artifactIds || [];
      if (Array.isArray(evidenceIds) && evidenceIds.length > 0) {
        evidenceIds.slice(0, 3).forEach((eid) => {
          const evBtn = el("button", "study-action-link");
          evBtn.setAttribute("data-open-evidence-id", eid);
          evBtn.textContent = `Evidence: ${eid.slice(0, 12)}…`;
          actions.append(evBtn);
        });
      }
      if (event.specialist) {
        const termBtn = el("button", "study-action-link", "Open Terminal");
        termBtn.addEventListener("click", () => {
          window.dispatchEvent(new CustomEvent("sherlock:open-terminal", {
            detail: { specialist: event.specialist, investigationId: state.selectedId }
          }));
        });
        actions.append(termBtn);
      }
      if (actions.children.length) body.append(actions);
    }

    row.append(body);
    container.append(row);
  }

  function renderEventGroup(container, group, baseIdx) {
    groupIdCounter++;
    const groupId = `study-group-${groupIdCounter}`;
    const count = group.events.length;
    const first = group.events[0];
    const catMeta = getCategoryMeta(group.category);

    const groupEl = el("div", "study-group");

    const summaryBtn = el("button", "study-group-summary");
    summaryBtn.type = "button";
    summaryBtn.setAttribute("aria-expanded", "false");
    summaryBtn.setAttribute("aria-controls", groupId);

    const left = el("div", "study-group-left");
    left.append(el("i", `${catMeta.icon} study-group-icon`));
    left.append(el("span", "study-group-title", first.title || "Events"));
    left.append(el("span", "study-group-count", `×${count}`));

    const chevron = el("i", "fa-solid fa-chevron-down study-group-chevron");
    summaryBtn.append(left, chevron);

    const details = el("div", "study-group-details hidden");
    details.id = groupId;

    group.events.forEach((ev, i) => {
      renderSingleEvent(details, ev, baseIdx + i);
    });

    summaryBtn.addEventListener("click", () => {
      const expanded = summaryBtn.getAttribute("aria-expanded") === "true";
      summaryBtn.setAttribute("aria-expanded", (!expanded).toString());
      details.classList.toggle("hidden");
      chevron.style.transform = expanded ? "rotate(0deg)" : "rotate(180deg)";
    });

    groupEl.append(summaryBtn, details);
    container.append(groupEl);
  }

  function dispatchInvestigationChange() {
    const inv = state.data?.investigation;
    if (inv) {
      window.dispatchEvent(new CustomEvent("sherlock:investigation-change", { detail: { investigation: inv } }));
    }
  }

  function subscribeInvestigation(id) {
    stopStreams();
    state.selectedId = id;
    state.data = { investigation: state.investigations.find((item) => item.id === id) };
    state.loading = true;
    if (replay) replay.destroy();
    state.showReplay = false;
    dispatchInvestigationChange();
    render();

    const rootRef = doc(db, "investigations", id);
    state.streamUnsubscribers.push(onSnapshot(rootRef, (snapshot) => {
      state.loading = false;
      state.data.investigation = { id: snapshot.id, ...snapshot.data() };
      dispatchInvestigationChange();
      if (!state.showReplay) render();
    }));
    STREAMS.forEach((name) => state.streamUnsubscribers.push(onSnapshot(collection(rootRef, name), (snapshot) => {
      state.data[name] = snapshot.docs.map((item) => ({ id: item.id, ...item.data() }));
      if (!state.showReplay) render();
    })));
    state.streamUnsubscribers.push(onSnapshot(doc(rootRef, "synthesis", "latest"), (snapshot) => {
      state.data.synthesis = snapshot.exists() ? { id: "latest", ...snapshot.data() } : null;
      if (!state.showReplay) render();
    }));

    const intelRef = collection(rootRef, "intelligence");
    state.data.intelligence = {};
    INTELLIGENCE_STREAMS.forEach((name) => {
      state.streamUnsubscribers.push(onSnapshot(doc(intelRef, name), (snapshot) => {
        if (!state.data.intelligence) state.data.intelligence = {};
        state.data.intelligence[name] = snapshot.exists() ? snapshot.data() : null;
        if (!state.showReplay) render();
      }));
    });
  }

  function setSession(user) {
    stop(); state.user = user || null; state.investigations = []; state.selectedId = null; state.data = {};
    if (!user) return render();
    state.listUnsubscribe = onSnapshot(query(collection(db, "investigations"), where("userId", "==", user.uid)), (snapshot) => {
      state.investigations = snapshot.docs.map((item) => ({ id: item.id, ...item.data() })).sort((a, b) => toMillis(b.updatedAt || b.createdAt) - toMillis(a.updatedAt || a.createdAt));
      window.__sherlockInvestigations = state.investigations;
      const requested = new URLSearchParams(location.search).get("investigation");
      const target = requested && state.investigations.some((item) => item.id === requested) ? requested : state.selectedId || state.investigations.find((item) => ["active", "approved", "processing"].includes(item.status))?.id || state.investigations[0]?.id;
      if (target && target !== state.selectedId) subscribeInvestigation(target); else render();
    }, (error) => { state.message = error.message; render(); });
  }

  function selectInvestigation(id) {
    if (id && id !== state.selectedId) subscribeInvestigation(id);
  }

  render();
  return { setSession, subscribeInvestigation: selectInvestigation };
}
