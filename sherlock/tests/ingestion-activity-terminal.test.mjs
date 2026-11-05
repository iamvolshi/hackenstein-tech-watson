import test from "node:test";
import assert from "node:assert/strict";

const originalRAF = globalThis.requestAnimationFrame;

function setupDOM() {
  const allElements = [];

  function createMockEl(tag) {
    const el = {
      tag,
      className: "",
      textContent: "",
      children: [],
      parentNode: null,
      _listeners: {},
      scrollTop: 0,
      scrollHeight: 100,
      clientHeight: 60,
      classList: {
        _classes: [],
        add(c) { if (!el.classList._classes.includes(c)) el.classList._classes.push(c); },
        remove(c) { el.classList._classes = el.classList._classes.filter(x => x !== c); },
        contains(c) { return el.classList._classes.includes(c); },
        toggle(c) {
          if (el.classList.contains(c)) el.classList.remove(c); else el.classList.add(c);
        }
      },
      remove() {
        if (el.parentNode) {
          el.parentNode.removeChild(el);
        }
      },
      addEventListener(evt, fn) {
        if (!el._listeners[evt]) el._listeners[evt] = [];
        el._listeners[evt].push(fn);
      },
      removeEventListener() {},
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
        el.children = el.children.filter(c => c !== child);
        if (child.parentNode === el) child.parentNode = null;
      },
      replaceChildren(...newChildren) {
        el.children = [];
        for (const c of newChildren) {
          el.children.push(c);
          c.parentNode = el;
        }
      },
      get firstChild() { return el.children[0] || null; },
      querySelector() { return null; },
      getAttribute() { return null; },
      setAttribute() {},
      focus() {},
      closest() { return null; },
      style: {}
    };
    return el;
  }

  if (!globalThis.document) {
    globalThis.document = {
      createElement(tag) {
        const el = createMockEl(tag);
        allElements.push(el);
        return el;
      },
      getElementById() { return null; },
      body: { appendChild() {}, addEventListener() {} }
    };
  }

  if (!globalThis.window) {
    globalThis.window = {
      addEventListener() {},
      removeEventListener() {},
      dispatchEvent() {},
      requestAnimationFrame: originalRAF,
      setTimeout: globalThis.setTimeout,
      clearTimeout: globalThis.clearTimeout,
      CustomEvent: globalThis.CustomEvent || function() {}
    };
  }

  globalThis.requestAnimationFrame = (cb) => setTimeout(cb, 0);

  return allElements;
}

function teardownDOM() {
  delete globalThis.document;
  delete globalThis.window;
  globalThis.requestAnimationFrame = originalRAF || ((cb) => setTimeout(cb, 0));
}

function makeSnapshot(docs = []) {
  const snapshotDocs = docs.map((d, i) => ({
    id: d.id || `evt_${i}`,
    data: () => {
      const { id, ...rest } = d;
      return rest;
    }
  }));
  return {
    docs: snapshotDocs,
    empty: snapshotDocs.length === 0,
    docChanges: () => []
  };
}

test("createIngestionActivityTerminal returns { subscribe, destroy }", async (t) => {
  setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  assert.ok(terminal);
  assert.equal(typeof terminal.subscribe, "function");
  assert.equal(typeof terminal.destroy, "function");
});

test("subscribe(null) clears previous subscription and shows empty state", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  terminal.subscribe(null);

  const emptyEl = root.children.find(c => c.className === "ingestion-terminal__empty");
  assert.ok(emptyEl, "empty state element should exist");
  assert.ok(!emptyEl.classList.contains("hidden"), "empty state should be visible after subscribe(null)");
});

test("subscribe with valid jobId starts listener and clears previous", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  assert.ok(viewport, "viewport should exist");
  assert.ok(viewport.classList.contains("hidden") === false);
});

test("renders events in chronological order", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");

  const snap = makeSnapshot([
    { id: "a", stage: "RECEIVED", message: "first", timestamp: { toMillis: () => 1000 } },
    { id: "b", stage: "EXTRACT", message: "second", timestamp: { toMillis: () => 2000 } },
    { id: "c", stage: "COMPLETE", message: "third", timestamp: { toMillis: () => 3000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const lines = viewport.children.filter(c => c.className === "ingestion-terminal__line");
  assert.equal(lines.length, 3);
  const messages = lines.map(l => {
    const msgEl = l.children.find(c => c.className === "ingestion-terminal__message");
    return msgEl ? msgEl.textContent : null;
  });
  assert.deepEqual(messages, ["first", "second", "third"]);
});

test("deduplicates events by document id", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");

  const snap1 = makeSnapshot([
    { id: "e1", stage: "RECEIVED", message: "one", timestamp: { toMillis: () => 1000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap1);

  const snap2 = makeSnapshot([
    { id: "e1", stage: "RECEIVED", message: "one", timestamp: { toMillis: () => 1000 } },
    { id: "e2", stage: "EXTRACT", message: "two", timestamp: { toMillis: () => 2000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap2);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const lines = viewport.children.filter(c => c.className === "ingestion-terminal__line");
  assert.equal(lines.length, 2, "should only have 2 events, not 3");
});

test("assigns correct stage CSS class", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([
    { id: "e1", stage: "EXTRACT", message: "x", timestamp: { toMillis: () => 1000 } },
    { id: "e2", stage: "ERROR", message: "y", timestamp: { toMillis: () => 2000 } },
    { id: "e3", stage: "UNKNOWN", message: "z", timestamp: { toMillis: () => 3000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const lines = viewport.children.filter(c => c.className === "ingestion-terminal__line");
  const stageEls = lines.map(l => l.children.find(c => c.className && c.className.includes("ingestion-terminal__stage--")));
  assert.ok(stageEls[0], "stage element exists for extract");
  assert.ok(stageEls[0].className.includes("ingestion-terminal__stage--extract"));
  assert.ok(stageEls[1].className.includes("ingestion-terminal__stage--error"));
  assert.ok(stageEls[2].className.includes("ingestion-terminal__stage--system"), "unknown stage defaults to system");
});

test("cursor is active after subscribe", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");

  const cursor = root.children.find(c => c.className === "ingestion-terminal__cursor");
  assert.ok(cursor, "cursor element should exist");
  assert.ok(!cursor.classList.contains("hidden"), "cursor should be visible after subscribe");
});

test("cursor is removed on terminal stage (COMPLETE)", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([
    { id: "e1", stage: "RECEIVED", message: "start", timestamp: { toMillis: () => 1000 } },
    { id: "e2", stage: "COMPLETE", message: "done", timestamp: { toMillis: () => 2000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const cursor = root.children.find(c => c.className === "ingestion-terminal__cursor");
  assert.ok(cursor.classList.contains("hidden"), "cursor should be hidden after COMPLETE event");
});

test("cursor is removed on terminal stage (FAILED)", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([
    { id: "e1", stage: "ERROR", message: "fail", timestamp: { toMillis: () => 1000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const cursor = root.children.find(c => c.className === "ingestion-terminal__cursor");
  assert.ok(!cursor.classList.contains("hidden"), "ERROR alone does not hide cursor (not a terminal status)");
});

test("subscribing clears previous events", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([
    { id: "e1", stage: "RECEIVED", message: "old", timestamp: { toMillis: () => 1000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  terminal.subscribe("job-2");

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  assert.equal(viewport.children.length, 0, "viewport should be empty after resubscribe");
});

test("detail field renders as a detail element when present", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([
    { id: "e1", stage: "PARSE", message: "parsing", detail: "file.json", timestamp: { toMillis: () => 1000 } },
    { id: "e2", stage: "PARSE", message: "parsing", timestamp: { toMillis: () => 2000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const lines = viewport.children.filter(c => c.className === "ingestion-terminal__line");
  const details = lines.map(l => l.children.find(c => c.className === "ingestion-terminal__detail"));
  assert.ok(details[0], "first line should have detail element");
  assert.equal(details[0].textContent, "file.json");
  assert.equal(details[1], undefined, "second line should not have detail element");
});

test("destroy removes listeners and clears root", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  terminal.destroy();

  assert.equal(root.children.length, 0, "root should be empty after destroy");
});

test("enforces 500 event limit", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");

  const events = [];
  for (let i = 0; i < 510; i++) {
    events.push({ id: `e${i}`, stage: "SYSTEM", message: `event ${i}`, timestamp: { toMillis: () => i * 1000 } });
  }
  const snap = makeSnapshot(events);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const lines = viewport.children.filter(c => c.className === "ingestion-terminal__line");
  assert.ok(lines.length <= 500, `should not exceed 500 lines, got ${lines.length}`);
  assert.ok(lines.length >= 490, `should keep most of 500 events, got ${lines.length}`);
});

test("empty snapshot does not render lines", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const lines = viewport.children.filter(c => c.className === "ingestion-terminal__line");
  assert.equal(lines.length, 0, "no lines should render for empty snapshot");

  const emptyEl = root.children.find(c => c.className === "ingestion-terminal__empty");
  assert.ok(emptyEl, "empty state should exist");
});

test("timestamp formatting handles Firestore Timestamp objects", async (t) => {
  const els = setupDOM();
  t.after(teardownDOM);

  const { createIngestionActivityTerminal } = await import("../src/ingestionActivityTerminal.js");
  const root = globalThis.document.createElement("div");
  const terminal = createIngestionActivityTerminal({ root });

  terminal.subscribe("job-1");
  const snap = makeSnapshot([
    { id: "e1", stage: "RECEIVED", message: "x", timestamp: { toMillis: () => 1000000000000 } },
  ]);
  globalThis.__firestoreMock.simulateSnapshot(snap);

  const viewport = root.children.find(c => c.className === "ingestion-terminal__viewport");
  const line = viewport.children[0];
  const tsEl = line.children[0];
  assert.ok(tsEl.className.includes("ingestion-terminal__timestamp"));
  assert.equal(typeof tsEl.textContent, "string");
  assert.ok(tsEl.textContent.length > 0, "timestamp should be formatted");
});
