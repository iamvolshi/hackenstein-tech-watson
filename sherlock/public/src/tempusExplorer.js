import {
  collection,
  doc,
  getDoc,
  getDocs,
  limit,
  query,
  where
} from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { auth, db } from "./firebaseClient.js";
import {
  confidenceLabel,
  dayIndicators,
  displaySections,
  isCanonicalSummary,
  orderedSummaries,
  monthCalendarCells,
  monthKey,
  summaryChildren,
  summaryEvidence,
  summaryLabel
} from "./tempusExplorerModel.js";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function timestampText(value) {
  if (!value) return "Not recorded";
  const date = typeof value.toDate === "function" ? value.toDate() : new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

export function createTempusExplorer({ root, getProjectId, openArtifact }) {
  const state = {
    projectId: null,
    roots: [],
    records: new Map(),
    children: new Map(),
    expanded: new Set(),
    selectedId: null,
    path: [],
    evidence: new Map(),
    evidenceLoaded: new Set(),
    branchErrors: new Map(),
    loading: false,
    message: "Open a case to inspect its temporal summaries."
    ,mode: "calendar"
    ,calendarDate: new Date()
    ,calendarDays: new Map()
    ,calendarLoadedKey: null
    ,calendarLoading: false
    ,calendarError: null
  };

  const base = () => collection(db, "users", auth.currentUser.uid, "projects", state.projectId, "temporalSummaries");

  function empty(message) {
    const box = el("div", "tempus-empty");
    box.append(el("i", "fa-regular fa-folder-open"), el("strong", "", message));
    return box;
  }

  function meta(label, value) {
    const item = el("div", "tempus-meta-item");
    item.append(el("span", "tempus-meta-label", label), el("strong", "", String(value)));
    return item;
  }

  function renderDetail(host) {
    const summary = state.records.get(state.selectedId);
    if (!summary) {
      host.append(empty("Select a summary to inspect its stored contents."));
      return;
    }
    const heading = el("div", "tempus-detail-heading");
    heading.append(el("span", "tempus-tier-badge", summary.tier), el("h2", "", summaryLabel(summary)));
    host.append(heading);
    host.append(el("p", "tempus-narrative", summary.narrative || "No narrative is stored for this summary."));

    const grid = el("div", "tempus-meta-grid");
    grid.append(
      meta("Range start", timestampText(summary.periodStart)),
      meta("Range end", timestampText(summary.periodEnd)),
      meta("Confidence", confidenceLabel(summary.confidence)),
      meta("Evidence", summary.evidenceCount ?? "Not recorded"),
      meta("Conversations", summary.conversationCount ?? "Not recorded"),
      meta("Artifacts", summary.artifactCount ?? "Not recorded"),
      meta("Messages", summary.messageCount ?? "Not recorded")
    );
    host.append(grid);

    for (const section of displaySections(summary)) {
      const sectionEl = el("section", "tempus-section");
      sectionEl.append(el("h3", "", section.label));
      const list = el("ul");
      section.values.forEach((value) => list.append(el("li", "", value)));
      sectionEl.append(list);
      host.append(sectionEl);
    }

    if (summary.tier === "day") renderEvidence(host, summary);
  }

  function renderEvidence(host, summary) {
    const ids = summaryEvidence(summary);
    const section = el("section", "tempus-evidence");
    section.append(el("h3", "", `Supporting evidence (${ids.length})`));
    if (state.branchErrors.has(summary.summaryId)) {
      section.append(empty(state.branchErrors.get(summary.summaryId)));
    }
    if (!ids.length) {
      section.append(empty("No evidence IDs are stored for this day."));
      host.append(section);
      return;
    }
    const list = el("div", "tempus-evidence-list");
    for (const id of ids) {
      const artifact = state.evidence.get(id);
      const row = el("div", "tempus-evidence-row");
      const copy = el("div");
      copy.append(el("strong", "", artifact?.title || artifact?.displayTitle || id));
      copy.append(el("code", "", id));
      const provenance = artifact
        ? `Source: ${artifact.sourceId || "not recorded"} · Type: ${artifact.artifactType || artifact.type || "not recorded"}`
        : state.evidenceLoaded.has(summary.summaryId) ? "Artifact record unavailable; evidence ID preserved." : "Evidence metadata loads on demand.";
      copy.append(el("span", "tempus-provenance", provenance));
      const button = el("button", "pane-action-btn", "Open artifact");
      button.type = "button";
      button.disabled = !artifact;
      button.addEventListener("click", () => openArtifact(id));
      row.append(copy, button);
      list.append(row);
    }
    section.append(list);
    host.append(section);
  }

  function renderNode(summary, path) {
    const item = el("li", "tempus-tree-item");
    const row = el("div", `tempus-tree-row${state.selectedId === summary.summaryId ? " selected" : ""}`);
    const children = summaryChildren(summary);
    const evidence = summaryEvidence(summary);
    const expandable = children.length > 0 || evidence.length > 0;
    const toggle = el("button", "tempus-toggle", state.expanded.has(summary.summaryId) ? "−" : "+");
    toggle.type = "button";
    toggle.disabled = !expandable;
    toggle.setAttribute("aria-label", `${state.expanded.has(summary.summaryId) ? "Collapse" : "Expand"} ${summaryLabel(summary)}`);
    toggle.addEventListener("click", async () => {
      if (state.expanded.has(summary.summaryId)) state.expanded.delete(summary.summaryId);
      else {
        state.expanded.add(summary.summaryId);
        if (summary.tier === "day") await loadEvidence(summary);
        else await loadChildren(summary);
      }
      render();
    });
    const select = el("button", "tempus-node-select");
    select.type = "button";
    select.append(el("span", "tempus-node-label", summaryLabel(summary)), el("span", "tempus-node-count", `${summary.evidenceCount ?? 0} evidence`));
    select.addEventListener("click", async () => {
      state.selectedId = summary.summaryId;
      state.path = path;
      if (summary.tier === "day") await loadEvidence(summary);
      render();
    });
    row.append(toggle, select);
    item.append(row);
    if (state.expanded.has(summary.summaryId) && summary.tier !== "day") {
      const childList = el("ul", "tempus-tree-children");
      const loaded = state.children.get(summary.summaryId);
      const branchError = state.branchErrors.get(summary.summaryId);
      if (branchError) childList.append(empty(branchError));
      else if (!loaded) childList.append(empty("Loading child summaries…"));
      else if (!loaded.length) childList.append(empty("Referenced child summaries are missing."));
      else loaded.forEach((child) => childList.append(renderNode(child, [...path, child.summaryId])));
      item.append(childList);
    }
    return item;
  }

  function renderBreadcrumbs(host) {
    const crumbs = el("nav", "tempus-breadcrumbs");
    crumbs.setAttribute("aria-label", "TEMPUS hierarchy path");
    const rootButton = el("button", "", "TEMPUS");
    rootButton.addEventListener("click", () => { state.selectedId = null; state.path = []; render(); });
    crumbs.append(rootButton);
    for (const id of state.path) {
      const summary = state.records.get(id);
      if (!summary) continue;
      crumbs.append(el("span", "", "/"));
      const button = el("button", "", summaryLabel(summary));
      button.addEventListener("click", () => {
        state.selectedId = id;
        state.path = state.path.slice(0, state.path.indexOf(id) + 1);
        render();
      });
      crumbs.append(button);
    }
    host.append(crumbs);
  }

  function renderModeTabs(host) {
    const tabs = el("div", "tempus-mode-tabs");
    for (const mode of ["explorer", "calendar"]) {
      const button = el("button", state.mode === mode ? "active" : "", mode[0].toUpperCase() + mode.slice(1));
      button.type = "button";
      button.setAttribute("aria-pressed", state.mode === mode ? "true" : "false");
      button.addEventListener("click", async () => {
        state.mode = mode;
        if (mode === "calendar") await loadCalendarMonth();
        render();
      });
      tabs.append(button);
    }
    host.append(tabs);
  }

  async function chooseCalendarDay(summary) {
    state.selectedId = summary.summaryId;
    state.records.set(summary.summaryId, summary);
    state.path = [summary.summaryId];
    await loadEvidence(summary);
    state.mode = "explorer";
    render();
  }

  function renderCalendar(host) {
    const calendar = el("section", "tempus-calendar");
    const controls = el("div", "tempus-calendar-controls");
    const previous = el("button", "pane-action-btn", "Previous month");
    const next = el("button", "pane-action-btn", "Next month");
    const today = el("button", "pane-action-btn", "Today");
    const title = el("h2", "", state.calendarDate.toLocaleDateString(undefined, { month: "long", year: "numeric" }));
    const move = async (offset) => {
      state.calendarDate = new Date(state.calendarDate.getFullYear(), state.calendarDate.getMonth() + offset, 1);
      await loadCalendarMonth(); render();
    };
    previous.addEventListener("click", () => move(-1));
    next.addEventListener("click", () => move(1));
    today.addEventListener("click", async () => { state.calendarDate = new Date(); await loadCalendarMonth(); render(); });
    controls.append(previous, title, today, next);
    calendar.append(controls);
    const grid = el("div", "tempus-calendar-grid");
    ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].forEach((day) => grid.append(el("div", "tempus-weekday", day)));
    for (const cell of monthCalendarCells(state.calendarDate.getFullYear(), state.calendarDate.getMonth())) {
      const summary = cell.inMonth ? state.calendarDays.get(cell.dateKey) : null;
      const day = el(summary ? "button" : "div", `tempus-day${cell.inMonth ? "" : " outside"}${summary ? " populated" : ""}`);
      if (summary) { day.type = "button"; day.addEventListener("click", () => chooseCalendarDay(summary)); }
      day.append(el("span", "tempus-day-number", cell.day));
      if (summary) {
        const indicators = el("span", "tempus-day-indicators");
        dayIndicators(summary).forEach((indicator) => indicators.append(el("span", "", indicator)));
        day.append(indicators);
        day.setAttribute("aria-label", `${cell.dateKey}: ${dayIndicators(summary).join(", ") || "TEMPUS summary"}`);
      }
      grid.append(day);
    }
    calendar.append(grid);
    if (state.calendarLoading) calendar.append(empty("Loading this month’s stored summaries…"));
    else if (state.calendarError) calendar.append(empty(state.calendarError));
    host.append(calendar);
  }

  function render() {
    if (!root) return;
    root.replaceChildren();
    renderModeTabs(root);
    if (state.loading) { root.append(empty("Loading TEMPUS years…")); return; }
    if (!state.projectId || !auth.currentUser) { root.append(empty(state.message)); return; }
    if (state.mode === "calendar") { renderCalendar(root); return; }
    if (!state.roots.length) { root.append(empty(state.message)); return; }
    renderBreadcrumbs(root);
    const layout = el("div", "tempus-layout");
    const browser = el("aside", "tempus-browser");
    browser.append(el("h2", "", "Temporal hierarchy"));
    const tree = el("ul", "tempus-tree");
    state.roots.forEach((summary) => tree.append(renderNode(summary, [summary.summaryId])));
    browser.append(tree);
    const detail = el("article", "tempus-detail");
    renderDetail(detail);
    layout.append(browser, detail);
    root.append(layout);
  }

  async function loadChildren(summary) {
    if (state.children.has(summary.summaryId)) return;
    try {
      const ids = summaryChildren(summary);
      const snapshots = await Promise.all(ids.map((id) => getDoc(doc(base(), id))));
      const records = snapshots.filter((snapshot) => snapshot.exists()).map((snapshot) => ({ summaryId: snapshot.id, ...snapshot.data() })).filter(isCanonicalSummary);
      records.forEach((record) => state.records.set(record.summaryId, record));
      state.children.set(summary.summaryId, orderedSummaries(records));
      state.branchErrors.delete(summary.summaryId);
    } catch (error) {
      state.branchErrors.set(summary.summaryId, `Child summaries could not be read: ${error.message}`);
    }
  }

  async function loadEvidence(summary) {
    if (state.evidenceLoaded.has(summary.summaryId)) return;
    try {
      const artifactBase = collection(db, "users", auth.currentUser.uid, "projects", state.projectId, "artifacts");
      const snapshots = await Promise.all(summaryEvidence(summary).map((id) => getDoc(doc(artifactBase, id))));
      snapshots.filter((snapshot) => snapshot.exists()).forEach((snapshot) => state.evidence.set(snapshot.id, snapshot.data()));
      state.evidenceLoaded.add(summary.summaryId);
      state.branchErrors.delete(summary.summaryId);
    } catch (error) {
      state.branchErrors.set(summary.summaryId, `Evidence metadata could not be read: ${error.message}`);
    }
  }

  async function loadCalendarMonth() {
    if (!auth.currentUser || !state.projectId) return;
    const key = monthKey(state.calendarDate);
    if (state.calendarLoadedKey === key) return;
    state.calendarLoading = true;
    state.calendarError = null;
    state.calendarDays.clear();
    render();
    try {
      const monthSnapshot = await getDoc(doc(base(), `month_${key}`));
      if (!monthSnapshot.exists() || !isCanonicalSummary(monthSnapshot.data())) {
        state.calendarLoadedKey = key;
        return;
      }
      const month = { summaryId: monthSnapshot.id, ...monthSnapshot.data() };
      const weekSnapshots = await Promise.all(summaryChildren(month).map((id) => getDoc(doc(base(), id))));
      const weeks = weekSnapshots.filter((item) => item.exists() && isCanonicalSummary(item.data())).map((item) => ({ summaryId: item.id, ...item.data() }));
      const dayIds = [...new Set(weeks.flatMap(summaryChildren))];
      const daySnapshots = await Promise.all(dayIds.map((id) => getDoc(doc(base(), id))));
      daySnapshots.filter((item) => item.exists() && isCanonicalSummary(item.data()) && item.data().tier === "day").forEach((item) => {
        const summary = { summaryId: item.id, ...item.data() };
        state.records.set(summary.summaryId, summary);
        state.calendarDays.set(summary.dateKey, summary);
      });
      state.calendarLoadedKey = key;
    } catch (error) {
      state.calendarError = `This month could not be read: ${error.message}`;
    } finally {
      state.calendarLoading = false;
    }
  }

  async function refresh() {
    const projectId = getProjectId?.();
    if (!auth.currentUser || !projectId) {
      state.projectId = null;
      state.message = auth.currentUser ? "Open a case to inspect its temporal summaries." : "Sign in to inspect TEMPUS summaries.";
      render();
      return;
    }
    if (projectId !== state.projectId) {
      state.records.clear(); state.children.clear(); state.expanded.clear(); state.evidence.clear(); state.evidenceLoaded.clear(); state.branchErrors.clear(); state.calendarDays.clear();
      state.calendarLoadedKey = null;
      state.selectedId = null; state.path = [];
    }
    state.projectId = projectId;
    state.loading = true;
    render();
    try {
      const snapshot = await getDocs(query(base(), where("tier", "==", "year"), limit(100)));
      const allYears = snapshot.docs.map((item) => ({ summaryId: item.id, ...item.data() }));
      state.roots = orderedSummaries(allYears.filter(isCanonicalSummary));
      state.roots.forEach((record) => state.records.set(record.summaryId, record));
      state.message = state.roots.length
        ? ""
        : allYears.length ? "Only legacy or incomplete year summaries were found for this case." : "No TEMPUS summaries exist for this case yet.";
    } catch (error) {
      state.roots = [];
      state.message = `TEMPUS summaries could not be read: ${error.message}`;
    } finally {
      state.loading = false;
      render();
    }
    if (state.mode === "calendar") {
      await loadCalendarMonth();
      render();
    }
  }

  render();
  return { refresh };
}
