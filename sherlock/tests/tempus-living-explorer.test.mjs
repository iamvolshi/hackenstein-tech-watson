import test from "node:test";
import assert from "node:assert/strict";
import {
  buildStorageKey,
  constructionDurationMs,
  monthKey,
  tempusConstructionSchedule
} from "../src/tempusLivingExplorerModel.js";
import { createTempusLivingExplorer } from "../src/tempusLivingExplorer.js";
import { auth } from "./__mocks__/firebase-client.mjs";

const firestoreMock = globalThis.__firestoreMock;
const originalRAF = globalThis.requestAnimationFrame;

function setupDOM() {
  const listeners = {};

  function createMockEl(tag) {
    const el = {
      tag,
      className: "",
      _text: "",
      children: [],
      parentNode: null,
      dataset: {},
      _attributes: {},
      get textContent() {
        return this._text + this.children.map((c) => c.textContent || "").join("");
      },
      set textContent(value) {
        this._text = String(value);
      },
      classList: {
        _classes: [],
        add(c) { if (!el.classList._classes.includes(c)) el.classList._classes.push(c); },
        remove(c) { el.classList._classes = el.classList._classes.filter((x) => x !== c); },
        contains(c) { return el.classList._classes.includes(c); },
        toggle(c) {
          if (el.classList.contains(c)) el.classList.remove(c); else el.classList.add(c);
        }
      },
      setAttribute(name, value) { el._attributes[name] = value; },
      getAttribute(name) { return el._attributes[name] ?? null; },
      remove() {
        if (el.parentNode) el.parentNode.removeChild(el);
      },
      append(...items) {
        for (const item of items) {
          el.children.push(item);
          item.parentNode = el;
        }
      },
      appendChild(child) {
        el.children.push(child);
        child.parentNode = el;
      },
      removeChild(child) {
        el.children = el.children.filter((c) => c !== child);
        if (child.parentNode === el) child.parentNode = null;
      },
      replaceChildren(...newChildren) {
        el.children = [];
        for (const c of newChildren) {
          el.children.push(c);
          c.parentNode = el;
        }
      },
      scrollIntoView() {},
      focus() {},
      style: {}
    };
    return el;
  }

  const sessionStore = new Map();
  const sessionStorage = {
    getItem: (key) => (sessionStore.has(key) ? sessionStore.get(key) : null),
    setItem: (key, value) => sessionStore.set(key, String(value)),
    removeItem: (key) => sessionStore.delete(key),
    clear: () => sessionStore.clear()
  };

  globalThis.document = {
    createElement: (tag) => createMockEl(tag),
    getElementById: () => null,
    body: { appendChild() {}, addEventListener() {} }
  };

  globalThis.window = {
    addEventListener(evt, fn) {
      if (!listeners[evt]) listeners[evt] = [];
      listeners[evt].push(fn);
    },
    removeEventListener() {},
    dispatchEvent(event) {
      const evtName = event && event.type;
      if (listeners[evtName]) {
        for (const fn of listeners[evtName]) fn(event);
      }
    },
    matchMedia: () => ({ matches: false }),
    sessionStorage,
    requestAnimationFrame: originalRAF,
    setTimeout: (...args) => globalThis.setTimeout(...args),
    clearTimeout: (t) => globalThis.clearTimeout(t)
  };

  globalThis.requestAnimationFrame = (cb) => setTimeout(cb, 0);

  return {
    sessionStorage,
    get session() { return sessionStorage; },
    dispatch(evtName, detail) {
      globalThis.window.dispatchEvent({ type: evtName, detail });
    }
  };
}

function teardownDOM() {
  delete globalThis.document;
  delete globalThis.window;
  globalThis.requestAnimationFrame = originalRAF || ((cb) => setTimeout(cb, 0));
}

function findClass(node, className) {
  if (!node) return null;
  if (node.className && String(node.className).split(" ").includes(className)) return node;
  for (const child of node.children || []) {
    const found = findClass(child, className);
    if (found) return found;
  }
  return null;
}

async function flush() {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

const YEAR = new Date().getFullYear();

function makeExplorer(t, opts = {}) {
  const dom = setupDOM();
  const root = globalThis.document.createElement("div");
  t.after(() => {
    teardownDOM();
    firestoreMock.reset();
    auth.currentUser = null;
  });
  auth.currentUser = { uid: "u1" };
  const explorer = createTempusLivingExplorer({
    root,
    getProjectId: () => opts.projectId ?? "proj-1"
  });
  return { dom, root, explorer };
}

function enableTimers(t) {
  t.mock.timers.enable({ apis: ["setTimeout", "setInterval"] });
  t.after(() => t.mock.timers.reset());
}

test("createTempusLivingExplorer exposes refresh and reset", async (t) => {
  enableTimers(t);
  const { explorer } = makeExplorer(t);
  await flush();
  assert.equal(typeof explorer.refresh, "function");
  assert.equal(typeof explorer.reset, "function");
});

test("shows year tree when no project or session", async (t) => {
  const dom = setupDOM();
  t.after(() => {
    teardownDOM();
    firestoreMock.reset();
    auth.currentUser = null;
  });
  const root = globalThis.document.createElement("div");
  auth.currentUser = null;
  createTempusLivingExplorer({ root, getProjectId: () => null });
  assert.ok(findClass(root, "tempus-living-shell"), "living shell should render without a session");
  assert.ok(findClass(root, "tempus-living-tree"), "year tree should render without a session");
});

test("constructs year then months then metadata and ends READY", async (t) => {
  enableTimers(t);
  const { dom, root } = makeExplorer(t);
  await flush();

  let shell = findClass(root, "tempus-living-shell");
  assert.ok(shell, "shell should exist during construction");
  assert.equal(shell.dataset.status, "building");
  assert.equal(findClass(shell, "tempus-living-status").textContent, "TEMPUS INITIALIZING");

  const schedule = tempusConstructionSchedule(YEAR);
  const firstMonthAt = schedule.find((s) => s.type === "month").at;

  await t.mock.timers.tick(firstMonthAt);
  let monthList = findClass(shell, "tempus-living-months");
  assert.equal(monthList.children.length, 1, "first month revealed at its scheduled time");

  const total = constructionDurationMs(schedule);
  await t.mock.timers.tick(total + 100);
  shell = findClass(root, "tempus-living-shell");
  assert.equal(shell.dataset.status, "ready", "construction completes within the schedule window");
  monthList = findClass(shell, "tempus-living-months");
  assert.equal(monthList.children.length, 12, "all 12 months rendered after ready");

  const status = findClass(shell, "tempus-living-status");
  assert.equal(status.textContent, "TEMPUS READY FOR INGESTION");
  assert.ok(findClass(shell, "tempus-meta"), "placeholder metadata rendered after ready");
  assert.ok(findClass(shell, "tempus-living-legend"), "legend rendered");

  const key = buildStorageKey("proj-1", YEAR);
  assert.equal(dom.session.getItem(key), String(YEAR), "replay flag persisted after construction");
});

test("reduced motion renders the ready tree instantly", async (t) => {
  enableTimers(t);
  const dom = setupDOM();
  const root = globalThis.document.createElement("div");
  t.after(() => {
    teardownDOM();
    firestoreMock.reset();
    auth.currentUser = null;
  });
  auth.currentUser = { uid: "u1" };
  globalThis.window.matchMedia = () => ({ matches: true });

  createTempusLivingExplorer({ root, getProjectId: () => "proj-1" });
  await flush();

  const shell = findClass(root, "tempus-living-shell");
  assert.equal(shell.dataset.status, "ready", "reduced motion renders immediately");
  assert.equal(findClass(shell, "tempus-living-months").children.length, 12);
});

test("replay flag skips the animation on revisit", async (t) => {
  enableTimers(t);
  const dom = setupDOM();
  const root = globalThis.document.createElement("div");
  t.after(() => {
    teardownDOM();
    firestoreMock.reset();
    auth.currentUser = null;
  });
  auth.currentUser = { uid: "u1" };

  const first = createTempusLivingExplorer({ root, getProjectId: () => "proj-1" });
  const schedule = tempusConstructionSchedule(YEAR);
  await flush();
  await t.mock.timers.tick(constructionDurationMs(schedule) + 100);
  assert.equal(findClass(root, "tempus-living-shell").dataset.status, "ready");

  const secondRoot = globalThis.document.createElement("div");
  const second = createTempusLivingExplorer({ root: secondRoot, getProjectId: () => "proj-1" });
  await flush();

  const shell = findClass(secondRoot, "tempus-living-shell");
  assert.equal(shell.dataset.status, "ready", "replay should restore instantly without animation");
  assert.equal(findClass(shell, "tempus-living-months").children.length, 12);
  assert.ok(first && second);
});

test("real temporalSummaries skip the animation and render verified states", async (t) => {
  enableTimers(t);
  const yearDocId = `year_${YEAR}`;
  const monthDocIds = [0, 1].map((m) => `month_${YEAR}_${String(m + 1).padStart(2, "0")}`);
  firestoreMock.seedDocs([
    {
      id: yearDocId,
      data: {
        tier: "year",
        dateKey: String(YEAR),
        chronosSummary: true,
        childSummaryIds: monthDocIds
      }
    }
  ]);
  firestoreMock.seedDocById(monthDocIds[0], {
    tier: "month",
    dateKey: monthKey(YEAR, 0),
    chronosSummary: true,
    evidenceCount: 3
  });
  firestoreMock.seedDocById(monthDocIds[1], {
    tier: "month",
    dateKey: monthKey(YEAR, 1),
    chronosSummary: true,
    evidenceCount: 0
  });

  const { root } = makeExplorer(t);
  await flush();

  const shell = findClass(root, "tempus-living-shell");
  assert.equal(shell.dataset.status, "ready", "real data should skip construction animation");
  const months = findClass(shell, "tempus-living-months").children;
  assert.equal(months.length, 12);
  const january = months[0];
  assert.equal(january.dataset.state, "verified");
  assert.ok(january.textContent.includes("3 evidence"));
});

test("chronos-state activates months by job and artifact timestamps", async (t) => {
  enableTimers(t);
  const { dom, root } = makeExplorer(t);
  await flush();

  const currentMonth = monthKey(YEAR, new Date().getMonth());
  dom.dispatch("sherlock:chronos-state", {
    jobs: [{ status: "complete", updatedAt: new Date() }],
    artifacts: [{ createdAt: new Date() }]
  });
  await flush();

  const shell = findClass(root, "tempus-living-shell");
  assert.equal(shell.dataset.status, "ready");
  const months = findClass(shell, "tempus-living-months").children;
  const current = months.find((m) => m.dataset.month === currentMonth);
  assert.ok(current, `current month ${currentMonth} should exist in the tree`);
  assert.equal(current.dataset.state, "verified");
  assert.ok(current.textContent.includes("1 evidence"));

  const key = buildStorageKey("proj-1", YEAR);
  assert.equal(dom.session.getItem(key), String(YEAR), "chronos-state activation persists replay flag");
});

test("sherlock:workspace-reset clears the replay key and rebuilds", async (t) => {
  enableTimers(t);
  const { dom, root } = makeExplorer(t);
  const schedule = tempusConstructionSchedule(YEAR);
  await flush();
  await t.mock.timers.tick(constructionDurationMs(schedule) + 100);
  assert.equal(findClass(root, "tempus-living-shell").dataset.status, "ready");

  const key = buildStorageKey("proj-1", YEAR);
  assert.equal(dom.session.getItem(key), String(YEAR));

  dom.dispatch("sherlock:workspace-reset");
  await flush();

  assert.equal(dom.session.getItem(key), null, "workspace reset should clear the replay flag");
  const shell = findClass(root, "tempus-living-shell");
  assert.equal(shell.dataset.status, "building", "workspace reset should rebuild the construction animation");
});
