import { collection, query, orderBy, onSnapshot } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { db } from "./firebaseClient.js";

const MAX_LIVE_LINES = 500;
const STAGE_CLASSES = {
  SYSTEM: "system", RECEIVED: "received", STORAGE: "storage",
  VERIFY: "verify", INGEST: "ingest", EXTRACT: "extract",
  DETECT: "detect", PARSE: "parse", CANONICAL: "canonical",
  DEDUP: "dedup", INDEX: "index", TEMPORAL: "temporal",
  RELATE: "relate", GRAPH: "graph", AI: "ai",
  SYNTHESIS: "synthesis", STORE: "store", COMPLETE: "complete",
  SUMMARY: "summary", STATUS: "status",
  WARNING: "warning", ERROR: "error", RETRY: "retry"
};

const TERMINAL_STATUSES = new Set([
  "complete", "complete_with_warnings", "failed", "timed_out", "cancelled"
]);

function fmtTimestamp(ts) {
  if (!ts) return "";
  const d = typeof ts.toMillis === "function" ? new Date(ts.toMillis()) : new Date(ts);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

function el(tag, className, text) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (text != null) e.textContent = text;
  return e;
}

function applyRecoveryStyles({ line, transformation, source, outputRow, arrow, output, badge, renamed }) {
  line.style.alignItems = "flex-start";
  line.style.paddingBlock = "0.28rem";
  transformation.style.display = "grid";
  transformation.style.gap = "0.12rem";
  transformation.style.minWidth = "0";
  if (source && renamed) {
    source.style.opacity = "0.38";
    source.style.textDecoration = "line-through";
    source.style.textDecorationThickness = "1px";
    source.style.overflow = "hidden";
    source.style.textOverflow = "ellipsis";
    source.style.whiteSpace = "nowrap";
  }
  outputRow.style.display = "flex";
  outputRow.style.alignItems = "baseline";
  outputRow.style.gap = "0.42rem";
  outputRow.style.minWidth = "0";
  arrow.style.color = "var(--watson)";
  output.style.color = "var(--sherlock-primary)";
  output.style.fontWeight = "600";
  output.style.overflow = "hidden";
  output.style.textOverflow = "ellipsis";
  output.style.whiteSpace = "nowrap";
  badge.style.color = "var(--smith)";
  badge.style.fontSize = "0.52rem";
  badge.style.letterSpacing = "0.08em";
  badge.style.whiteSpace = "nowrap";
}

function buildRecoveryLine(evt) {
  const line = el("div", "ingestion-terminal__line ingestion-terminal__line--recovery");
  const ts = el("span", "ingestion-terminal__timestamp", fmtTimestamp(evt.timestamp));
  const stageClass = STAGE_CLASSES[evt.stage] || "store";
  const stageEl = el("span", `ingestion-terminal__stage ingestion-terminal__stage--${stageClass}`, evt.stage || "STORE");
  const transformation = el("span", "ingestion-terminal__transformation");
  const sourceLabel = evt.metadata?.sourceLabel || evt.originalFileName || "Recovered object";
  const outputFileName = evt.metadata?.outputFileName || evt.fileName || evt.detail || "Recovered file";
  const renamed = evt.metadata?.renamed === true && sourceLabel !== outputFileName;
  const source = renamed ? el("span", "ingestion-terminal__source-name", sourceLabel) : null;
  const outputRow = el("span", "ingestion-terminal__output-row");
  const arrow = el("span", "ingestion-terminal__recovery-arrow", renamed ? "↳" : "✓");
  const output = el("span", "ingestion-terminal__output-name", outputFileName);
  const badge = el("span", "ingestion-terminal__recovery-badge", renamed ? "RENAMED + RECOVERED" : "RECOVERED");
  outputRow.append(arrow, output, badge);
  if (source) transformation.append(source);
  transformation.append(outputRow);
  line.append(ts, stageEl, transformation);
  applyRecoveryStyles({ line, transformation, source, outputRow, arrow, output, badge, renamed });
  return line;
}

function buildLine(evt) {
  if (evt.metadata?.eventKind === "recovered_file") return buildRecoveryLine(evt);
  const line = el("div", "ingestion-terminal__line");
  const ts = el("span", "ingestion-terminal__timestamp", fmtTimestamp(evt.timestamp));
  const stageClass = STAGE_CLASSES[evt.stage] || "system";
  const stageEl = el("span", `ingestion-terminal__stage ingestion-terminal__stage--${stageClass}`, evt.stage);
  const msg = el("span", "ingestion-terminal__message", evt.message);
  line.append(ts, stageEl, msg);
  if (evt.detail) {
    const detailEl = el("span", "ingestion-terminal__detail", evt.detail);
    line.append(detailEl);
  }
  return line;
}

export function createIngestionActivityTerminal({ root }) {
  let unsubscribe = null;
  let jobId = null;
  let isAtBottom = true;
  let hasNewActivity = false;
  let isActive = false;
  let eventCount = 0;
  let liveLineCount = 0;
  let historyGroup = null;
  let seenIds = new Set();

  const viewport = el("div", "ingestion-terminal__viewport");
  const emptyState = el("div", "ingestion-terminal__empty", "Waiting for ingestion activity…");
  const cursor = el("span", "ingestion-terminal__cursor", "█");
  const newActivityBtn = el("button", "ingestion-terminal__new-activity hidden", "NEW ACTIVITY ↓");

  root.append(emptyState, viewport, newActivityBtn, cursor);
  updateCursor();

  function clearEvents() {
    viewport.replaceChildren();
    eventCount = 0;
    liveLineCount = 0;
    historyGroup = null;
    seenIds.clear();
  }

  function appendLine(evt) {
    if (liveLineCount >= MAX_LIVE_LINES) {
      const firstLive = historyGroup ? viewport.children[1] : viewport.firstChild;
      if (firstLive) {
        if (!historyGroup) {
          historyGroup = el("div", "ingestion-terminal__history");
          firstLive.remove();
          historyGroup.append(firstLive);
          viewport.replaceChildren(historyGroup, ...Array.from(viewport.children));
        } else {
          firstLive.remove();
          historyGroup.append(firstLive);
        }
        liveLineCount--;
      }
    }
    const line = buildLine(evt);
    viewport.append(line);
    eventCount++;
    liveLineCount++;
    if (isAtBottom) {
      requestAnimationFrame(() => { viewport.scrollTop = viewport.scrollHeight; });
    } else if (!hasNewActivity) {
      hasNewActivity = true;
      newActivityBtn.classList.remove("hidden");
    }
  }

  function renderEvents(snapshot) {
    const docs = snapshot.docs;
    if (docs.length === 0) return;

    const toRender = [];
    for (const docSnap of docs) {
      const id = docSnap.id;
      if (seenIds.has(id)) continue;
      seenIds.add(id);
      const data = docSnap.data();
      toRender.push({ id, ...data });
    }

    if (toRender.length === 0) return;

    toRender.sort((a, b) => {
      const ta = a.timestamp?.toMillis ? a.timestamp.toMillis() : 0;
      const tb = b.timestamp?.toMillis ? b.timestamp.toMillis() : 0;
      const sa = Number.isFinite(a.sequence) ? a.sequence : Number.MAX_SAFE_INTEGER;
      const sb = Number.isFinite(b.sequence) ? b.sequence : Number.MAX_SAFE_INTEGER;
      return ta - tb || sa - sb || String(a.id).localeCompare(String(b.id));
    });

    for (const evt of toRender) appendLine(evt);

    emptyState.classList.add("hidden");

    // Check terminal state from last event
    const last = toRender[toRender.length - 1];
    if (last && TERMINAL_STATUSES.has(last.stage?.toLowerCase())) {
      setCursorActive(false);
    }
  }

  function setCursorActive(active) {
    isActive = active;
    cursor.classList.toggle("hidden", !active);
  }

  function updateCursor() {
    cursor.classList.toggle("hidden", !isActive);
  }

  function handleScroll() {
    const threshold = 40;
    isAtBottom = (viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight) < threshold;
    if (isAtBottom) {
      newActivityBtn.classList.add("hidden");
      hasNewActivity = false;
    } else if (hasNewActivity) {
      newActivityBtn.classList.remove("hidden");
    }
  }

  function subscribe(newJobId) {
    if (jobId === newJobId && (unsubscribe || !newJobId)) return;
    if (unsubscribe) { unsubscribe(); unsubscribe = null; }
    jobId = newJobId;
    clearEvents();
    isAtBottom = true;
    hasNewActivity = false;
    setCursorActive(true);

    if (!jobId) {
      setCursorActive(false);
      emptyState.classList.remove("hidden");
      return;
    }

    const eventsRef = collection(db, "jobs", jobId, "events");
    const eventsQuery = query(eventsRef, orderBy("timestamp"));
    unsubscribe = onSnapshot(eventsQuery, (snapshot) => {
      if (snapshot.empty) {
        emptyState.classList.remove("hidden");
        return;
      }
      renderEvents(snapshot);
    }, () => {
      setCursorActive(false);
    });
  }

  function push(evt = {}) {
    emptyState.classList.add("hidden");
    setCursorActive(true);
    appendLine({
      timestamp: evt.timestamp || Date.now(),
      stage: evt.stage || "STATUS",
      message: evt.message || "",
      detail: evt.detail || ""
    });
  }

  function destroy() {
    if (unsubscribe) { unsubscribe(); unsubscribe = null; }
    root.replaceChildren();
  }

  viewport.addEventListener("scroll", handleScroll);
  newActivityBtn.addEventListener("click", () => {
    isAtBottom = true;
    hasNewActivity = false;
    newActivityBtn.classList.add("hidden");
    viewport.scrollTop = viewport.scrollHeight;
  });

  return { subscribe, push, destroy };
}
