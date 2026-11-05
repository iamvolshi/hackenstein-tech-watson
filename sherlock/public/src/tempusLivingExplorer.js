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
  buildStorageKey,
  deriveMonthFolderState,
  deriveMetaStatus,
  deriveYearFolderState,
  emptyMonthStates,
  monthIndexFromKey,
  monthKeyFromDate,
  tempusConstructionSchedule,
  TEMPUS_MONTH_META_FILES,
  TEMPUS_YEAR_META_FILES
} from "./tempusLivingExplorerModel.js";
import {
  isCanonicalSummary,
  summaryChildren
} from "./tempusExplorerModel.js";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

const STATE_GLYPH = { empty: "○", processing: "◐", populated: "●", verified: "✓", warning: "!" };

const LANDING_BUILT_KEY = "tempusLandingBuilt";

function storageGet(key) {
  try { return window.sessionStorage.getItem(key); } catch (_) { return null; }
}

function storageSet(key, value) {
  try { window.sessionStorage.setItem(key, value); } catch (_) {}
}

function storageDelete(key) {
  try { window.sessionStorage.removeItem(key); } catch (_) {}
}

function prefersReducedMotion() {
  return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

export function createTempusLivingExplorer({ root, getProjectId }) {
  const state = {
    projectId: null,
    year: null,
    months: [],
    message: "TEMPUS READY FOR INGESTION",
    submessage: "No evidence has been ingested yet.",
    constructing: false,
    constructedKey: null,
    timers: []
  };

  const base = () => collection(db, "users", auth.currentUser.uid, "projects", state.projectId, "temporalSummaries");

  function clearTimers() {
    for (const timer of state.timers) window.clearTimeout(timer);
    state.timers = [];
  }

  function renderStatus(text) {
    return el("div", "tempus-living-status", text);
  }

  function buildLegend() {
    const legend = el("div", "tempus-living-legend");
    legend.setAttribute("aria-label", "TEMPUS folder state legend");
    for (const [stateName, glyph] of Object.entries(STATE_GLYPH)) {
      if (stateName === "warning") continue;
      const item = el("span", "tempus-legend-item");
      item.dataset.state = stateName;
      item.append(el("span", "tempus-legend-glyph", glyph), el("span", "", stateName[0].toUpperCase() + stateName.slice(1)));
      legend.append(item);
    }
    return legend;
  }

  function renderEmpty(message) {
    const box = el("div", "tempus-empty");
    box.append(el("i", "fa-regular fa-clock"), el("strong", "", message));
    return box;
  }

  function metaFiles(monthState, expanded) {
    const files = monthState ? TEMPUS_MONTH_META_FILES : TEMPUS_YEAR_META_FILES;
    const status = deriveMetaStatus(monthState ? monthState.state : deriveYearFolderState(state.months.map((m) => m.state)));
    const wrapper = el("div", `tempus-meta${expanded ? " is-expanded" : ""}`);
    const title = el("span", "tempus-meta-title", monthState ? `${monthState.label} placeholder metadata` : "Year placeholder metadata");
    wrapper.append(title);
    const list = el("div", "tempus-meta-files");
    for (const file of files) {
      const chip = el("span", "tempus-meta-file");
      chip.append(el("code", "", file), el("span", `tempus-meta-status is-${status.toLowerCase()}`, status));
      list.append(chip);
    }
    wrapper.append(list);
    return wrapper;
  }

  function renderMonthRow(monthState, expanded) {
    const li = el("li", "tempus-living-month");
    li.dataset.month = monthState.key;
    li.dataset.state = monthState.state;
    const row = el("div", "tempus-month-row");
    row.append(el("span", `tempus-state-glyph is-${monthState.state}`, STATE_GLYPH[monthState.state] || STATE_GLYPH.empty));
    const label = el("span", "tempus-month-label", monthState.label);
    const count = el("span", "tempus-month-count", `${monthState.count} evidence`);
    const status = el("span", `tempus-month-status is-${deriveMetaStatus(monthState.state).toLowerCase()}`, deriveMetaStatus(monthState.state));
    row.append(label, count, status);
    li.append(row);
    li.append(metaFiles(monthState, expanded));
    return li;
  }

  function renderTree(year) {
    const yearState = deriveYearFolderState(state.months.map((m) => m.state));
    const li = el("li", "tempus-living-year");
    li.dataset.year = year;
    li.dataset.state = yearState;
    const row = el("div", "tempus-year-row");
    row.append(el("span", "tempus-year-icon", "▸"));
    row.append(el("span", "tempus-year-label", String(year)));
    row.append(el("span", "tempus-year-count", `${state.months.reduce((sum, m) => sum + m.count, 0)} evidence`));
    row.append(el("span", `tempus-year-status is-${deriveMetaStatus(yearState).toLowerCase()}`, deriveMetaStatus(yearState)));
    li.append(row);
    li.append(metaFiles(null, false));
    const list = el("ul", "tempus-living-months");
    state.months.forEach((monthState) => list.append(renderMonthRow(monthState, false)));
    li.append(list);
    return li;
  }

  function buildCompletedDom(message) {
    const shell = el("div", "tempus-living-shell");
    shell.dataset.status = "ready";
    shell.append(renderStatus(message || "TEMPUS READY FOR INGESTION"));
    shell.append(buildLegend());
    const tree = el("ul", "tempus-living-tree");
    tree.append(renderTree(state.year));
    shell.append(tree);
    if (deriveYearFolderState(state.months.map((m) => m.state)) === "empty") {
      shell.append(el("div", "tempus-living-submessage", "No evidence has been ingested yet."));
    }
    return shell;
  }

  function renderFinished() {
    if (!root) return;
    root.replaceChildren(buildCompletedDom("TEMPUS READY FOR INGESTION"));
  }

  function stepConstruction(schedule) {
    clearTimers();
    if (!root) return;
    const shell = el("div", "tempus-living-shell");
    shell.dataset.status = "building";
    shell.append(renderStatus("TEMPUS INITIALIZING"));
    shell.append(buildLegend());
    const tree = el("ul", "tempus-living-tree");
    const yearLi = el("li", "tempus-living-year");
    yearLi.dataset.year = state.year;
    const yearRow = el("div", "tempus-year-row");
    yearRow.append(el("span", "tempus-year-icon", "▸"));
    yearRow.append(el("span", "tempus-year-label", String(state.year)));
    yearRow.append(el("span", "tempus-year-count", "0 evidence"));
    yearRow.append(el("span", "tempus-year-status is-pending", "PENDING"));
    yearLi.append(yearRow);
    const monthList = el("ul", "tempus-living-months");
    yearLi.append(monthList);
    tree.append(yearLi);
    shell.append(tree);
    root.replaceChildren(shell);

    for (const step of schedule) {
      if (step.type === "month") {
        const index = step.index;
        const timer = window.setTimeout(() => {
          const monthState = state.months[index];
          const li = renderMonthRow(monthState, false);
          monthList.append(li);
          li.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
        }, step.at);
        state.timers.push(timer);
      }
      if (step.type === "metadata") {
        const timer = window.setTimeout(() => {
          shell.append(metaFiles(null, false));
        }, step.at);
        state.timers.push(timer);
      }
      if (step.type === "ready") {
        const timer = window.setTimeout(() => {
          state.constructing = false;
          if (state.constructedKey) storageSet(state.constructedKey, String(state.year));
          renderFinished();
        }, step.at);
        state.timers.push(timer);
      }
    }
  }

  async function loadRealMonthStates() {
    if (!auth.currentUser || !state.projectId) return false;
    try {
      const snapshot = await getDocs(query(base(), where("tier", "==", "year"), limit(100)));
      const yearSummary = snapshot.docs
        .map((item) => ({ summaryId: item.id, ...item.data() }))
        .filter(isCanonicalSummary)
        .find((summary) => summary.dateKey === String(state.year) || summary.summaryId === `year_${state.year}`);
      if (!yearSummary) return false;
      const monthIds = summaryChildren(yearSummary);
      const monthSnapshots = await Promise.all(monthIds.map((id) => getDoc(doc(base(), id))));
      monthSnapshots
        .filter((item) => item.exists() && isCanonicalSummary(item.data()))
        .forEach((item) => {
          const summary = { summaryId: item.id, ...item.data() };
          const index = monthIndexFromKey(summary.dateKey);
          if (index >= 0 && index < state.months.length) {
            const current = state.months[index];
            current.state = deriveMonthFolderState(summary, "complete");
            current.count = Number(summary.evidenceCount || 0);
          }
        });
      return true;
    } catch (_) {
      return false;
    }
  }

   async function startConstruction() {
    if (!root) return;
    state.constructing = true;
    const hasRealData = await loadRealMonthStates();
    if (hasRealData) {
      state.constructing = false;
      renderFinished();
      return;
    }
    const schedule = tempusConstructionSchedule(state.year);
    stepConstruction(schedule);
  }

  function buildYear(replay) {
    state.year = new Date().getFullYear();
    state.months = emptyMonthStates(state.year);
    state.constructedKey = state.projectId ? buildStorageKey(state.projectId, state.year) : null;
    state.landingKey = LANDING_BUILT_KEY;
    const alreadyBuilt = state.constructedKey && storageGet(state.constructedKey) === String(state.year);
    const landingBuilt = storageGet(state.landingKey) === "true";
    if (prefersReducedMotion()) {
      state.constructing = false;
      if (state.constructedKey) storageSet(state.constructedKey, String(state.year));
      storageSet(state.landingKey, "true");
      renderFinished();
      loadRealMonthStates();
      return;
    }
    if (!replay && alreadyBuilt) {
      state.constructing = false;
      storageSet(state.landingKey, "true");
      renderFinished();
      loadRealMonthStates();
      return;
    }
    if (!replay && landingBuilt) {
      state.constructing = false;
      renderFinished();
      loadRealMonthStates();
      return;
    }
    startConstruction();
  }

  function handleChronosState(detail) {
    if (!state.projectId || !state.year) return;
    const { jobs = [], artifacts = [], sources = [] } = detail || {};
    const byMonth = new Map();
    for (const job of jobs) {
      const key = monthKeyFromDate(job?.updatedAt || job?.createdAt || job?.startedAt);
      if (!key || !key.startsWith(`${state.year}-`)) continue;
      const index = monthIndexFromKey(key);
      if (index < 0 || index >= state.months.length) continue;
      const current = byMonth.get(index) || {};
      const status = String(job?.status || "").toLowerCase();
      if (status === "complete") current.jobState = "verified";
      else if (status === "failed" || status === "error") current.jobState = "warning";
      else if (status === "queued" || status === "processing" || status === "running") current.jobState = "processing";
      byMonth.set(index, current);
    }
    for (const artifact of artifacts) {
      const key = monthKeyFromDate(artifact?.createdAt || artifact?.updatedAt);
      if (!key || !key.startsWith(`${state.year}-`)) continue;
      const index = monthIndexFromKey(key);
      if (index < 0 || index >= state.months.length) continue;
      const current = byMonth.get(index) || {};
      current.count = (current.count || 0) + 1;
      if (!current.jobState && current.count > 0) current.jobState = "populated";
      byMonth.set(index, current);
    }
    for (const source of sources) {
      const key = monthKeyFromDate(source?.updatedAt || source?.createdAt || source?.uploadedAt);
      if (!key || !key.startsWith(`${state.year}-`)) continue;
      const index = monthIndexFromKey(key);
      if (index < 0 || index >= state.months.length) continue;
      const current = byMonth.get(index) || {};
      if (!current.jobState) current.jobState = "processing";
      byMonth.set(index, current);
    }
    let changed = false;
    for (const [index, update] of byMonth) {
      const month = state.months[index];
      if (update.jobState) {
        month.state = update.jobState;
        changed = true;
      }
      if (typeof update.count === "number") {
        month.count = update.count;
        changed = true;
      }
    }
    if (changed) {
      if (state.constructing) {
        clearTimers();
        state.constructing = false;
        if (state.constructedKey) storageSet(state.constructedKey, String(state.year));
      }
      renderFinished();
    }
  }

  function reset() {
    clearTimers();
    if (state.constructedKey) storageDelete(state.constructedKey);
    if (state.landingKey) storageDelete(state.landingKey);
    state.constructing = false;
    state.months = [];
    const projectId = getProjectId?.();
    state.projectId = projectId || null;
    buildYear(true);
  }

  function refresh() {
    if (!root) return;
    const projectId = getProjectId?.();
    if (!auth.currentUser || !projectId) {
      clearTimers();
      state.projectId = null;
      state.constructing = false;
      if (!state.year || !state.months.length) {
        state.year = new Date().getFullYear();
        state.months = emptyMonthStates(state.year);
        state.constructedKey = null;
        state.landingKey = LANDING_BUILT_KEY;
      }
      renderFinished();
      return;
    }
    const projectChanged = state.projectId !== projectId;
    state.projectId = projectId;
    if (projectChanged || !state.year || !state.months.length) buildYear(false);
  }

  window.addEventListener("sherlock:chronos-state", (event) => {
    handleChronosState(event.detail || {});
  });
  window.addEventListener("sherlock:workspace-reset", () => {
    reset();
  });

  refresh();
  return { refresh, reset };
}
